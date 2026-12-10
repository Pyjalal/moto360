"""M02 Conflict prediction engine.

From calibrated tracks, decides ``monitor`` / ``caution`` / ``conflict`` /
``unavailable`` for the approach-turn conflict pattern (a vehicle turning
right across the path of a straight-travelling motorcycle, Malaysian
left-hand traffic).

The MVP predictor is transparent and road-aware, not ML. It forecasts
paths in metres, checks spatial and temporal overlap at the conflict zone
with uncertainty, and logs every decision's reasons and inputs.

Decision states (shared contract):
    monitor     – no conflict detected
    caution     – early caution: motorcycle approaching + occupied turning
                  zone, intent uncertain
    conflict    – plausible paths and arrival intervals overlap
    unavailable – stale frames, low visibility, lost tracks

Product rules:
    - One caution. Never permission to turn.
    - An absence of conflicts must not be inferred from missing data.
    - Never output anything that means "safe to turn".
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

from calibration import point_in_polygon_metres

STALE_THRESHOLD = 2.0
UNCERTAINTY_MARGIN = 0.5  # metres
TIME_HORIZON = 5.0  # seconds to forecast ahead
CONFLICT_TIME_WINDOW = 1.5  # seconds — arrival intervals within this overlap
MIN_MOVING_SPEED = 1.0  # m/s — below this a track is treated as stationary (velocity noise, not motion)


@dataclass(frozen=True)
class TrackSnapshot:
    """A single track's state at a point in time, in metre coordinates."""

    track_id: int
    cls: str
    position_metres: tuple[float, float]
    velocity_metres_s: tuple[float, float]
    observed_at: float  # epoch seconds
    confidence: float

    @property
    def speed(self) -> float:
        return (self.velocity_metres_s[0] ** 2 + self.velocity_metres_s[1] ** 2) ** 0.5

    @property
    def is_motorcycle(self) -> bool:
        return self.cls == "motorcycle"

    @property
    def is_vehicle(self) -> bool:
        return self.cls in ("car", "bus", "truck")


@dataclass
class Decision:
    """A prediction decision with reasons and inputs."""

    state: str  # monitor | caution | conflict | unavailable
    reasons: list[str] = field(default_factory=list)
    inputs: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "state": self.state,
            "reasons": self.reasons,
            "inputs": self.inputs,
        }


class Predictor(ABC):
    """Abstract predictor interface so baselines A/B (#13) can swap in."""

    @abstractmethod
    def predict(
        self,
        tracks: list[TrackSnapshot],
        junction: dict[str, Any] | None,
        frame_fresh: bool,
    ) -> Decision:
        ...


def _forecast_position(track: TrackSnapshot, t: float) -> tuple[float, float]:
    """Forecast track position t seconds ahead in metres."""
    x, y = track.position_metres
    vx, vy = track.velocity_metres_s
    return (x + vx * t, y + vy * t)


def _arrival_time_to_zone(
    track: TrackSnapshot,
    zone_polygon: list[tuple[float, float]],
) -> float | None:
    """Estimate when a track enters the zone, in seconds from now.

    Returns None if the track is not approaching the zone.
    """
    if track.speed < MIN_MOVING_SPEED:
        return None
    # Sample the forecast path at fine resolution until we enter the zone.
    dt = 0.05
    t = 0.0
    while t < TIME_HORIZON:
        pos = _forecast_position(track, t)
        if point_in_polygon_metres(pos, zone_polygon):
            return t
        t += dt
    return None


def _vehicle_arrival_via_turn(
    track: TrackSnapshot,
    turning_zone: list[tuple[float, float]],
    conflict_zone: list[tuple[float, float]],
) -> float | None:
    """Arrival time of a turning vehicle at the conflict zone.

    Road-aware: the forecast only counts if the vehicle is in the turning zone
    now, or its path passes through the turning zone before the conflict zone.
    A vehicle driving straight on in another lane cannot produce a conflict
    just because a noisy velocity estimate points its forecast at the zone.
    """
    arrival = _arrival_time_to_zone(track, conflict_zone)
    if arrival is None:
        return None
    if point_in_polygon_metres(track.position_metres, turning_zone):
        return arrival
    via = _arrival_time_to_zone(track, turning_zone)
    if via is not None and via <= arrival:
        return arrival
    return None


class TransparentPredictor(Predictor):
    """Road-aware, transparent MVP predictor.

    Logic:
    1. If frames are stale or required tracks are missing → unavailable.
    2. Find motorcycle (straight) and vehicle (potentially turning).
    3. If vehicle is in the turning zone and motorcycle is approaching
       the conflict zone → caution (early caution, intent uncertain).
    4. If both are forecast to arrive at the conflict zone within
       CONFLICT_TIME_WINDOW of each other → conflict.
    5. Otherwise → monitor.
    """

    def __init__(self, stale_threshold: float = STALE_THRESHOLD) -> None:
        self.stale_threshold = stale_threshold

    def predict(
        self,
        tracks: list[TrackSnapshot],
        junction: dict[str, Any] | None,
        frame_fresh: bool,
        *,
        now: float | None = None,
    ) -> Decision:
        now = time.time() if now is None else now
        reasons: list[str] = []
        inputs: dict[str, Any] = {}

        # Unavailable: stale frames.
        if not frame_fresh:
            reasons.append("Frame is stale")
        # Unavailable: lost tracks (observed too long ago).
        stale_tracks = [t for t in tracks if (now - t.observed_at) > self.stale_threshold]
        if stale_tracks:
            reasons.append(f"{len(stale_tracks)} track(s) stale")

        if reasons:
            return Decision(state="unavailable", reasons=reasons, inputs=inputs)

        motorcycles = [t for t in tracks if t.is_motorcycle]
        vehicles = [t for t in tracks if t.is_vehicle]

        if not motorcycles:
            inputs["note"] = "No motorcycle detected"
            return Decision(state="monitor", reasons=["No motorcycle detected"], inputs=inputs)

        if not vehicles:
            inputs["note"] = "No vehicle detected"
            return Decision(state="monitor", reasons=["No vehicle detected"], inputs=inputs)

        moto = motorcycles[0]
        veh = vehicles[0]
        inputs["motorcycle"] = {"track_id": moto.track_id, "speed": round(moto.speed, 2), "position": list(moto.position_metres)}
        inputs["vehicle"] = {"track_id": veh.track_id, "speed": round(veh.speed, 2), "position": list(veh.position_metres)}

        if junction is None:
            return Decision(state="unavailable", reasons=["No junction configuration loaded"], inputs=inputs)

        conflict_zone = _extract_zone_metres(junction, "conflict_zone")
        turning_zone = _extract_zone_metres(junction, "turning_zone")

        if conflict_zone is None or turning_zone is None:
            return Decision(state="unavailable", reasons=["Junction config missing conflict or turning zone"], inputs=inputs)

        # Check if vehicle is in the turning zone.
        veh_in_turning = point_in_polygon_metres(veh.position_metres, turning_zone)
        # Estimate arrival times at the conflict zone.
        moto_arrival = _arrival_time_to_zone(moto, conflict_zone)
        veh_arrival = _vehicle_arrival_via_turn(veh, turning_zone, conflict_zone)

        inputs["vehicle_in_turning_zone"] = veh_in_turning
        inputs["motorcycle_arrival_conflict_s"] = round(moto_arrival, 2) if moto_arrival is not None else None
        inputs["vehicle_arrival_conflict_s"] = round(veh_arrival, 2) if veh_arrival is not None else None

        # Conflict: both arrive within the time window.
        if moto_arrival is not None and veh_arrival is not None:
            time_to_conflict = min(moto_arrival, veh_arrival)
            overlap = abs(moto_arrival - veh_arrival)
            inputs["time_to_conflict_s"] = round(time_to_conflict, 2)
            inputs["arrival_overlap_s"] = round(overlap, 2)
            if overlap <= CONFLICT_TIME_WINDOW + UNCERTAINTY_MARGIN:
                reasons = [
                    f"Predicted arrival overlap: motorcycle {moto_arrival:.2f}s, vehicle {veh_arrival:.2f}s",
                    f"Time to conflict: {time_to_conflict:.2f}s",
                    f"Motorcycle speed: {moto.speed:.2f} m/s",
                    f"Vehicle speed: {veh.speed:.2f} m/s",
                ]
                return Decision(state="conflict", reasons=reasons, inputs=inputs)

        # Early caution: motorcycle approaching + vehicle in turning zone.
        if moto_arrival is not None and veh_in_turning:
            reasons = [
                "Motorcycle approaching conflict zone",
                "Vehicle occupying turning zone, intent uncertain",
                f"Motorcycle arrival: {moto_arrival:.2f}s",
                f"Motorcycle speed: {moto.speed:.2f} m/s",
            ]
            return Decision(state="caution", reasons=reasons, inputs=inputs)

        # Monitor.
        reasons = [
            "No conflict predicted",
            f"Motorcycle speed: {moto.speed:.2f} m/s" if motorcycles else "No motorcycle",
        ]
        return Decision(state="monitor", reasons=reasons, inputs=inputs)


def _extract_zone_metres(junction: dict[str, Any], key: str) -> list[tuple[float, float]] | None:
    zone = junction.get(key)
    if zone is None:
        return None
    polygon = zone.get("polygon_metres", [])
    if len(polygon) < 3:
        return None
    return [(float(p[0]), float(p[1])) for p in polygon]
