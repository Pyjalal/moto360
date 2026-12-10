from dataclasses import asdict, replace
from datetime import datetime
from math import hypot, isfinite
from typing import Any, Literal

from pydantic import BaseModel, Field

from prediction import TIME_HORIZON, TrackSnapshot, TransparentPredictor
from simulation import CONFLICT_ZONE, TURNING_ZONE, run_scenario

Point = tuple[float, float]
VehicleClass = Literal["motorcycle", "car", "bus", "truck"]


class SceneFrame(BaseModel):
    epoch: float = Field(ge=0, le=253402300799)
    tracks: list[TrackSnapshot] = Field(max_length=100)
    frame_fresh: bool


class Scene(BaseModel):
    title: str
    synthetic: bool
    conflict_zone: list[Point] = Field(min_length=3, max_length=100)
    turning_zone: list[Point] = Field(min_length=3, max_length=100)
    lanes: list[list[Point]] = Field(default_factory=list)
    frames: list[SceneFrame] = Field(min_length=1, max_length=600)


class SceneSelection(BaseModel):
    scenario_id: Literal["V01", "V02", "V03"] | None = None
    event_id: str | None = Field(default=None, min_length=1, max_length=100)
    track_id: int | None = None
    speed_factor: float = Field(default=1, ge=0, le=3)
    distance_offset_m: float = Field(default=0, ge=-50, le=50)
    vehicle_class: VehicleClass | None = None
    warning_delay_s: float = Field(default=0, ge=0, le=10)


class SceneRecordInput(BaseModel):
    scenario_id: Literal["V01", "V02", "V03"] | None = None
    junction_id: str | None = Field(default=None, min_length=1, max_length=50)
    camera_id: str | None = Field(default=None, min_length=1, max_length=50)


def simulated_scene(scenario_id: str) -> Scene:
    sim = run_scenario(scenario_id)
    frames = []
    for frame in sim.ground_truth:
        epoch = sim.start_epoch + frame["t_seconds"]
        tracks = [
            TrackSnapshot(t["track_id"], t["class"], tuple(t["position_metres"]),
                          tuple(t["velocity_metres_s"]), epoch, 1.0)
            for t in frame["tracks"]
        ]
        frames.append(SceneFrame(epoch=epoch, tracks=tracks, frame_fresh=True))
    return Scene(
        title=f"{scenario_id} · {sim.description}", synthetic=True, frames=frames,
        conflict_zone=CONFLICT_ZONE, turning_zone=TURNING_ZONE,
        lanes=[[(-2, 8), (52, 8), (52, 17), (-2, 17)], [(8, -2), (12, -2), (12, 8), (8, 8)]],
    )


def recorded_scene(config: dict, histories: list[dict], snapshots, frame_fresh: bool) -> Scene:
    samples: dict[str, list[dict]] = {}
    for track in histories:
        for obs in track["observations"]:
            if obs["camera_id"] == config["camera_id"]:
                samples.setdefault(obs["observed_at"], []).append(obs)
    history: dict[int, list[dict]] = {}
    frames = []
    for timestamp, observations in sorted(samples.items())[-600:]:
        for obs in observations:
            recent = history.setdefault(obs["track_id"], [])
            recent.append(obs)
            del recent[:-8]
        current_samples = [sample for obs in observations for sample in history[obs["track_id"]]]
        epoch = datetime.fromisoformat(timestamp).timestamp()
        frames.append(SceneFrame(epoch=epoch, tracks=snapshots(current_samples), frame_fresh=frame_fresh))
    return Scene(
        title=f'{config["junction_id"]} · {config["camera_id"]}', synthetic=False, frames=frames,
        conflict_zone=(config.get("conflict_zone") or {}).get("polygon_metres", []),
        turning_zone=(config.get("turning_zone") or {}).get("polygon_metres", []),
        lanes=[z["polygon_metres"] for z in config.get("lanes", []) if z["polygon_metres"]],
    )


def evaluate_scene(scene: Scene, options: SceneSelection, predictor: TransparentPredictor) -> dict[str, Any]:
    first_tracks: dict[int, TrackSnapshot] = {}
    headings: dict[int, Point] = {}
    for frame in scene.frames:
        for track in frame.tracks:
            first_tracks.setdefault(track.track_id, track)
            vx, vy = track.velocity_metres_s
            if track.track_id not in headings and (speed := hypot(vx, vy)) > 0.01:
                headings[track.track_id] = (vx / speed, vy / speed)
    if options.track_id is not None and options.track_id not in first_tracks:
        raise ValueError("Selected track does not exist in this recording.")
    if options.distance_offset_m and options.track_id not in headings:
        raise ValueError("The selected track needs recorded motion to adjust its distance.")

    junction = {
        "conflict_zone": {"polygon_metres": scene.conflict_zone},
        "turning_zone": {"polygon_metres": scene.turning_zone},
    }
    geometry = [scene.conflict_zone, scene.turning_zone, *scene.lanes]
    if any(not isfinite(n) for polygon in geometry for point in polygon for n in point):
        raise ValueError("Recording has invalid junction coordinates.")
    first_epoch = scene.frames[0].epoch
    warning_at = None
    conflict_at = None
    frames = []
    last_epoch = -1.0
    for frame in scene.frames:
        if frame.epoch <= last_epoch:
            raise ValueError("Recording timestamps must increase.")
        last_epoch = frame.epoch
        tracks = []
        for track in frame.tracks:
            if not all(isfinite(n) for n in (*track.position_metres, *track.velocity_metres_s,
                                              track.observed_at, track.confidence)):
                raise ValueError("Recording has invalid track coordinates.")
            if track.track_id == options.track_id:
                origin = first_tracks[track.track_id].position_metres
                heading = headings.get(track.track_id, (0, 0))
                position = tuple(
                    start + (value - start) * options.speed_factor - direction * options.distance_offset_m
                    for start, value, direction in zip(origin, track.position_metres, heading)
                )
                vx, vy = track.velocity_metres_s
                track = replace(
                    track, cls=options.vehicle_class or track.cls, position_metres=position,
                    velocity_metres_s=(vx * options.speed_factor, vy * options.speed_factor),
                )
            tracks.append(track)
        decision = predictor.predict(tracks, junction, frame.frame_fresh, now=frame.epoch)
        t = round(frame.epoch - first_epoch, 4)
        ttc = decision.inputs.get("time_to_conflict_s") if decision.state == "conflict" else None
        if decision.state in ("caution", "conflict") and warning_at is None:
            warning_at = t + options.warning_delay_s
        if ttc is not None and conflict_at is None:
            conflict_at = t + ttc
        frames.append({
            "t_s": t, "tracks": [asdict(track) for track in tracks],
            "decision": decision.to_dict(), "time_to_conflict_s": ttc,
        })
    return {
        "title": scene.title, "synthetic": scene.synthetic, "junction": junction, "lanes": scene.lanes,
        "frames": frames, "forecast_horizon_s": TIME_HORIZON,
        "warning_at_s": warning_at,
        "warning_lead_s": round(conflict_at - warning_at, 3)
        if conflict_at is not None and warning_at is not None else None,
        "tracks": [{"track_id": t.track_id, "class": t.cls} for t in first_tracks.values()],
    }
