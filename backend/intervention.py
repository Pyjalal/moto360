from bisect import bisect_right
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from itertools import pairwise
from math import dist
from typing import Literal

from pydantic import BaseModel, Field

from calibration import point_in_polygon_metres
from prediction import TrackSnapshot, TransparentPredictor
from scenario_lab import Point, Scene, SceneFrame, SceneSelection, evaluate_scene

LIMITATION = "Simulated outcomes do not prove real crashes were avoided or establish real-world safety."
RESTART_ACCEL_MPS2 = 2.0
CLEARANCE_BUFFER_S = 0.5


class InterventionInput(BaseModel):
    scenario_id: Literal["V01", "V02", "V03"] | None = None
    event_id: str | None = Field(default=None, min_length=1, max_length=100)
    intervention: Literal["caution", "layout", "protected_phase"]
    track_id: int | None = None
    response: Literal["responds", "delays", "ignores"] = "responds"
    reaction_delay_s: float = Field(default=0.5, ge=0, le=10)
    hesitation_s: float = Field(default=1.0, ge=0, le=10)
    braking_mps2: float = Field(default=4.0, ge=0.5, le=10)
    setback_m: float = Field(default=2.0, ge=0.5, le=20)
    phase_clearance_s: float = Field(default=2.0, ge=0.5, le=10)
    feasible: bool = False
    signalised: bool = False


@dataclass
class VehiclePath:
    times: list[float]
    points: list[Point]
    distances: list[float]

    @classmethod
    def from_tracks(cls, times: list[float], tracks: list[TrackSnapshot]):
        points = [track.position_metres for track in tracks]
        distances = [0.0]
        for a, b in pairwise(points):
            distances.append(distances[-1] + dist(a, b))
        return cls(times, points, distances)

    def motion_at(self, t: float) -> tuple[float, float]:
        i = min(len(self.times) - 2, max(0, bisect_right(self.times, t) - 1))
        speed = (self.distances[i + 1] - self.distances[i]) / (self.times[i + 1] - self.times[i])
        return self.distances[i] + speed * (t - self.times[i]), speed

    def time_at_distance(self, distance: float) -> float:
        if distance <= 0:
            return self.times[0]
        i = min(len(self.distances) - 2, bisect_right(self.distances, distance) - 1)
        span = self.distances[i + 1] - self.distances[i]
        if span <= 0:
            return self.times[i]
        fraction = (distance - self.distances[i]) / span
        return self.times[i] + (self.times[i + 1] - self.times[i]) * fraction

    def sample(self, distance: float, speed: float) -> tuple[Point, Point]:
        if distance >= self.distances[-1]:
            return self.points[-1], (0, 0)
        i = bisect_right(self.distances, distance) - 1
        span = self.distances[i + 1] - self.distances[i]
        x, y = self.points[i]
        dx = (self.points[i + 1][0] - x) / span
        dy = (self.points[i + 1][1] - y) / span
        offset = distance - self.distances[i]
        return (x + dx * offset, y + dy * offset), (dx * speed, dy * speed)


def _occupancy(scene: Scene, vehicle_id: int, motorcycle_id: int) -> dict:
    origin = scene.frames[0].epoch
    intervals = []
    was_conflict = False
    vehicle_entry = None
    moto_samples = []
    moto_clear_at = None
    for frame in scene.frames:
        t = round(frame.epoch - origin, 4)
        inside = {
            track.track_id for track in frame.tracks
            if point_in_polygon_metres(track.position_metres, scene.conflict_zone)
        }
        car_inside = vehicle_id in inside
        moto_inside = motorcycle_id in inside
        if car_inside and vehicle_entry is None:
            vehicle_entry = t
        if moto_inside:
            moto_samples.append(t)
            moto_clear_at = None
        elif moto_samples and moto_clear_at is None:
            moto_clear_at = t
        conflict = car_inside and moto_inside
        if conflict and not was_conflict:
            intervals.append(t)
        was_conflict = conflict
    return {
        "conflict_episodes": len(intervals), "conflict_starts_s": intervals,
        "vehicle_entry_s": vehicle_entry, "motorcycle_last_in_zone_s": moto_samples[-1] if moto_samples else None,
        "motorcycle_clear_at_s": moto_clear_at,
    }


def _alternative(scene: Scene, request: InterventionInput, vehicle: list[TrackSnapshot],
                 times: list[float], warning_at: float | None, occupation: dict) -> tuple[Scene, dict]:
    if request.intervention == "caution":
        if request.response == "ignores" or warning_at is None:
            return scene, {"applied": False, "reason": "Driver ignores the caution or no caution was generated."}
        delay = request.reaction_delay_s + (request.hesitation_s if request.response == "delays" else 0)
        brake_t = warning_at + delay
        if brake_t >= times[-1]:
            return scene, {"applied": False, "reason": "Configured reaction occurs after the recording ends."}
        hold_line = None
    else:
        if not request.feasible:
            raise ValueError("Confirm an engineer has identified a feasible layout or phase for this scenario.")
        if request.intervention == "protected_phase" and not request.signalised:
            raise ValueError("Protected phases require a feasible signalised junction design.")
        if occupation["vehicle_entry_s"] is None or occupation["motorcycle_clear_at_s"] is None:
            raise ValueError("This recording needs both a turning path and a motorcycle passage through the conflict zone.")

    path = VehiclePath.from_tracks(times, vehicle)
    braking = request.braking_mps2
    if request.intervention != "caution":
        entry_distance, _ = path.motion_at(occupation["vehicle_entry_s"])
        hold_line = entry_distance - request.setback_m
        if hold_line <= 0 or point_in_polygon_metres(path.sample(hold_line, 0)[0], scene.conflict_zone):
            raise ValueError("The proposed hold line must be upstream of the conflict zone on the recorded approach.")
        observed_max = max(
            (b - a) / (t2 - t1)
            for a, b, t1, t2 in zip(path.distances, path.distances[1:], times, times[1:])
        )
        brake_distance = hold_line - observed_max**2 / (2 * braking)
        if brake_distance <= 0:
            raise ValueError("There is insufficient observed approach to brake before the proposed hold line.")
        brake_t = path.time_at_distance(brake_distance)

    start_distance, speed = path.motion_at(brake_t)
    if speed <= 0:
        if request.intervention == "caution":
            return scene, {"applied": False, "reason": "The turning vehicle is already stationary at the response time."}
        raise ValueError("The recording does not show a moving approach before the proposed hold line.")
    stop_t = brake_t + speed / braking
    stop_distance = start_distance + speed**2 / (2 * braking)
    if hold_line is not None and stop_distance > hold_line + 1e-7:
        raise ValueError("The vehicle cannot stop at the proposed hold line under these assumptions.")
    release_buffer = request.phase_clearance_s if request.intervention == "protected_phase" else CLEARANCE_BUFFER_S
    motorcycle_clear = occupation["motorcycle_clear_at_s"]
    if motorcycle_clear is None and occupation["motorcycle_last_in_zone_s"] is not None:
        motorcycle_clear = times[-1]
    release_t = max(stop_t + CLEARANCE_BUFFER_S, (motorcycle_clear or 0) + release_buffer)

    def adjusted(t: float, track: TrackSnapshot) -> TrackSnapshot:
        if t <= brake_t:
            return track
        if t < stop_t:
            elapsed = t - brake_t
            distance = start_distance + speed * elapsed - braking * elapsed**2 / 2
            current_speed = speed - braking * elapsed
        else:
            elapsed = max(0, t - release_t)
            acceleration_time = min(elapsed, speed / RESTART_ACCEL_MPS2)
            current_speed = RESTART_ACCEL_MPS2 * acceleration_time
            distance = stop_distance + RESTART_ACCEL_MPS2 * acceleration_time**2 / 2
            distance += speed * (elapsed - acceleration_time)
        point, velocity = path.sample(distance, current_speed)
        return replace(track, position_metres=point, velocity_metres_s=velocity)

    frames = [
        SceneFrame(epoch=frame.epoch, frame_fresh=frame.frame_fresh, tracks=[
            adjusted(t, track) if track.track_id == vehicle[0].track_id else track for track in frame.tracks
        ])
        for t, frame in zip(times, scene.frames)
    ]
    modified = scene.model_copy(update={"synthetic": True, "title": "Simulated alternative", "frames": frames})
    return modified, {
        "applied": True, "braking_starts_s": brake_t, "stop_s": stop_t,
        "release_s": release_t if release_t < times[-1] else None,
        "hold_line_distance_m": hold_line, "restart_acceleration_mps2": RESTART_ACCEL_MPS2,
        "clearance_buffer_s": release_buffer,
    }


def compare_intervention(scene: Scene, request: InterventionInput) -> dict:
    predictor = TransparentPredictor()
    original = evaluate_scene(scene, SceneSelection(), predictor)
    first_tracks = scene.frames[0].tracks
    vehicle = next((t for t in first_tracks if t.is_vehicle and (request.track_id is None or t.track_id == request.track_id)), None)
    motorcycle = next((t for t in first_tracks if t.is_motorcycle), None)
    if not vehicle or not motorcycle or len(scene.frames) < 2:
        raise ValueError("The recording must start with a motorcycle and the selected turning vehicle.")
    vehicle_track = []
    for frame in scene.frames:
        tracks = {track.track_id: track for track in frame.tracks}
        if vehicle.track_id not in tracks or motorcycle.track_id not in tracks:
            raise ValueError("Continuous observations of both selected participants are needed for a matched comparison.")
        vehicle_track.append(tracks[vehicle.track_id])
    times = [round(frame.epoch - scene.frames[0].epoch, 4) for frame in scene.frames]
    if any(b <= a for a, b in pairwise(times)):
        raise ValueError("The recording has overlapping frame times at the simulation resolution.")
    original_occupancy = _occupancy(scene, vehicle.track_id, motorcycle.track_id)
    alternative_scene, action = _alternative(
        scene, request, vehicle_track, times, original["warning_at_s"], original_occupancy,
    )
    alternative = evaluate_scene(alternative_scene, SceneSelection(), predictor)
    alternative.update(synthetic=True, title="Simulated alternative")
    alternative_occupancy = _occupancy(alternative_scene, vehicle.track_id, motorcycle.track_id)

    for replay, occupancy in ((original, original_occupancy), (alternative, alternative_occupancy)):
        warning_at = replay["warning_at_s"]
        starts = occupancy["conflict_starts_s"]
        occupancy["first_warning_s"] = warning_at
        occupancy["warning_lead_s"] = round(starts[0] - warning_at, 3) if starts and warning_at is not None else None
    before = original_occupancy["vehicle_entry_s"]
    after = alternative_occupancy["vehicle_entry_s"]
    return {
        "created_at": datetime.now(UTC).isoformat(), "original": original, "alternative": alternative,
        "assumptions": {**request.model_dump(), "vehicle_track_id": vehicle.track_id,
                        "motorcycle_track_id": motorcycle.track_id, "model_action": action},
        "outcomes": {
            "original": original_occupancy, "alternative": alternative_occupancy,
            "turning_vehicle_delay_s": round(after - before, 3) if before is not None and after is not None else None,
        },
        "approval": "Engineer review required",
        "limitations": [
            LIMITATION,
            "The turning vehicle follows the recorded path with modeled braking, holding and restart. Other tracks stay fixed.",
            "Conflicts count simultaneous conflict-zone occupancy in the sampled frames. Lead uses the first predicted caution and first sampled overlap.",
            "Delay compares zone entry times. A missing entry or conflict is reported as unavailable.",
            "Layout and protected-phase results assume the driver obeys the proposed hold point. No warning is delivered.",
        ],
    }
