"""Footage and simulation for V01-V03 scenarios.

Produces deterministic physics-simulated trajectories with known positions,
speeds and timestamps for the three MVP scenarios:

    V01 — Normal traffic: both vehicles travel straight in separate lanes.
          No path crossing → no conflict.
    V02 — Dangerous turn: sedan turns right across the motorcycle's path.
          Arrivals at the conflict zone overlap → conflict.
    V03 — Safe turn: sedan waits (stationary) while the motorcycle passes.
          No unnecessary warning.

Simulation output is usable both as engine input (observations in the shared
track schema) and as ground truth (exact positions, speeds, timestamps).

Every synthetic output is labelled as synthetic in its metadata.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

# T-junction geometry (matches test_prediction.py and calibration preset).
CONFLICT_ZONE = [(9, 9), (11, 9), (11, 11), (9, 11)]
TURNING_ZONE = [(8, 7), (12, 7), (12, 9), (8, 9)]

FPS = 10
DURATION_S = 10.0
START_EPOCH = 1_000_000.0  # fixed epoch for determinism


@dataclass(frozen=True)
class SimTrack:
    """A simulated vehicle with a trajectory."""

    track_id: int
    cls: str  # "motorcycle" or "car"
    # waypoints: list of (t_seconds, x_metres, y_metres) defining the path.
    waypoints: tuple[tuple[float, float, float], ...]

    def position_at(self, t: float) -> tuple[float, float]:
        """Interpolate position at time t (linear between waypoints)."""
        if t <= self.waypoints[0][0]:
            return (self.waypoints[0][1], self.waypoints[0][2])
        if t >= self.waypoints[-1][0]:
            return (self.waypoints[-1][1], self.waypoints[-1][2])
        for i in range(len(self.waypoints) - 1):
            t0, x0, y0 = self.waypoints[i]
            t1, x1, y1 = self.waypoints[i + 1]
            if t0 <= t <= t1:
                frac = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
                return (x0 + (x1 - x0) * frac, y0 + (y1 - y0) * frac)
        return (self.waypoints[-1][1], self.waypoints[-1][2])

    def velocity_at(self, t: float) -> tuple[float, float]:
        """Estimate velocity at time t via finite difference."""
        dt = 0.05
        t_back = max(t - dt / 2, 0.0)
        t_fwd = t_back + dt
        p0 = self.position_at(t_back)
        p1 = self.position_at(t_fwd)
        return ((p1[0] - p0[0]) / dt, (p1[1] - p0[1]) / dt)


@dataclass
class SimResult:
    """Result of a simulation run."""

    scenario_id: str
    description: str
    synthetic: bool  # always True
    fps: int
    duration_s: float
    start_epoch: float
    frames: list[dict[str, Any]] = field(default_factory=list)  # per-frame observations
    ground_truth: list[dict[str, Any]] = field(default_factory=list)  # per-frame exact positions

    def to_dict(self) -> dict[str, Any]:
        return {
            "scenario_id": self.scenario_id,
            "description": self.description,
            "synthetic": self.synthetic,
            "fps": self.fps,
            "duration_s": self.duration_s,
            "start_epoch": self.start_epoch,
            "frames": self.frames,
            "ground_truth": self.ground_truth,
        }


# --- Scenario definitions ---

SCENARIOS: dict[str, dict[str, Any]] = {
    "V01": {
        "description": "Normal traffic — both straight in separate lanes, no conflict",
        "tracks": [
            SimTrack(
                track_id=1,
                cls="motorcycle",
                waypoints=(
                    (0.0, 0, 10), (10.0, 50, 10),  # straight along y=10
                ),
            ),
            SimTrack(
                track_id=2,
                cls="car",
                waypoints=(
                    (0.0, 50, 15), (10.0, 0, 15),  # straight along y=15, opposite direction
                ),
            ),
        ],
        "expected_decision": "monitor",
    },
    "V02": {
        "description": "Dangerous turn — sedan turns across motorcycle's path, conflict",
        "tracks": [
            SimTrack(
                track_id=1,
                cls="motorcycle",
                waypoints=(
                    (0.0, 0, 10), (4.0, 20, 10),  # straight toward conflict zone
                ),
            ),
            SimTrack(
                track_id=2,
                cls="car",
                waypoints=(
                    (0.0, 10, 0), (2.0, 10, 10), (4.0, 10, 20),  # turning upward through conflict zone
                ),
            ),
        ],
        "expected_decision": "conflict",
    },
    "V03": {
        "description": "Safe turn — car waits (stationary) while motorcycle passes",
        "tracks": [
            SimTrack(
                track_id=1,
                cls="motorcycle",
                waypoints=(
                    (0.0, 0, 10), (4.0, 20, 10),  # straight toward and past conflict zone
                ),
            ),
            SimTrack(
                track_id=2,
                cls="car",
                waypoints=(
                    (0.0, 10, 8), (10.0, 10, 8),  # stationary in turning zone
                ),
            ),
        ],
        "expected_decision": "caution",  # vehicle in turning zone → early caution
    },
}


def list_scenarios() -> list[dict[str, Any]]:
    """Return scenario metadata without running the simulation."""
    return [
        {
            "scenario_id": sid,
            "description": info["description"],
            "expected_decision": info["expected_decision"],
            "duration_s": DURATION_S,
            "fps": FPS,
            "synthetic": True,
        }
        for sid, info in SCENARIOS.items()
    ]


def run_scenario(scenario_id: str) -> SimResult:
    """Run a simulation scenario and return per-frame observations + ground truth."""
    if scenario_id not in SCENARIOS:
        raise ValueError(f"Unknown scenario: {scenario_id}. Available: {list(SCENARIOS)}")
    info = SCENARIOS[scenario_id]
    tracks: list[SimTrack] = info["tracks"]

    result = SimResult(
        scenario_id=scenario_id,
        description=info["description"],
        synthetic=True,
        fps=FPS,
        duration_s=DURATION_S,
        start_epoch=START_EPOCH,
    )

    n_frames = int(DURATION_S * FPS)
    for frame_idx in range(n_frames):
        t = frame_idx / FPS
        observed_at = START_EPOCH + t
        observed_at_iso = datetime.fromtimestamp(observed_at, tz=UTC).isoformat()

        frame_observations: list[dict[str, Any]] = []
        ground_truth_positions: list[dict[str, Any]] = []

        for track in tracks:
            pos = track.position_at(t)
            vel = track.velocity_at(t)
            speed = (vel[0] ** 2 + vel[1] ** 2) ** 0.5

            # Observation (engine input) — in the shared track schema.
            # bbox_px is a placeholder since simulation is in metre space;
            # a real calibration would map back to pixels.
            frame_observations.append({
                "camera_id": "SIM-CAM",
                "observed_at": observed_at_iso,
                "track_id": track.track_id,
                "class": track.cls,
                "confidence": 1.0,  # simulation has perfect detection
                "bbox_px": [pos[0] - 1, pos[1] - 1, pos[0] + 1, pos[1] + 1],
            })

            # Ground truth — exact position, speed, velocity vector.
            ground_truth_positions.append({
                "track_id": track.track_id,
                "class": track.cls,
                "position_metres": [round(pos[0], 4), round(pos[1], 4)],
                "velocity_metres_s": [round(vel[0], 4), round(vel[1], 4)],
                "speed_metres_s": round(speed, 4),
                "t_seconds": round(t, 4),
            })

        result.frames.append({
            "frame_idx": frame_idx,
            "t_seconds": round(t, 4),
            "observed_at": observed_at_iso,
            "observations": frame_observations,
        })
        result.ground_truth.append({
            "frame_idx": frame_idx,
            "t_seconds": round(t, 4),
            "tracks": ground_truth_positions,
        })

    return result
