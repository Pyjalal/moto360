"""Tests for the physics simulation module (V01, V02, V03)."""

import pytest

from simulation import (
    DURATION_S,
    FPS,
    SimTrack,
    list_scenarios,
    run_scenario,
)


def test_list_scenarios():
    scenarios = list_scenarios()
    assert len(scenarios) == 3
    ids = {s["scenario_id"] for s in scenarios}
    assert ids == {"V01", "V02", "V03"}
    for s in scenarios:
        assert s["synthetic"] is True
        assert s["duration_s"] == DURATION_S
        assert s["fps"] == FPS
        assert s["expected_decision"] in ("monitor", "conflict", "caution")


def test_run_v01_normal_traffic():
    result = run_scenario("V01")
    assert result.scenario_id == "V01"
    assert result.synthetic is True
    assert len(result.frames) == int(DURATION_S * FPS)
    assert len(result.ground_truth) == int(DURATION_S * FPS)

    # V01: motorcycle travels straight along y=10, vehicle along y=15.
    # Check that motorcycle is at y=10 throughout, vehicle at y=15.
    first_frame_gt = result.ground_truth[0]["tracks"]
    moto = next(t for t in first_frame_gt if t["class"] == "motorcycle")
    veh = next(t for t in first_frame_gt if t["class"] == "car")
    assert abs(moto["position_metres"][1] - 10.0) < 0.01
    assert abs(veh["position_metres"][1] - 15.0) < 0.01

    # Motorcycle speed should be ~5 m/s (50m in 10s).
    assert abs(moto["speed_metres_s"] - 5.0) < 0.1

    # Vehicle should be moving in opposite direction (negative vx).
    assert veh["velocity_metres_s"][0] < 0


def test_run_v02_dangerous_turn():
    result = run_scenario("V02")
    assert result.scenario_id == "V02"

    # V02: motorcycle straight at y=10, vehicle turning upward through conflict zone.
    # At t=2s, vehicle should be entering the conflict zone (y ~10).
    frame_20 = result.ground_truth[20]["tracks"]  # t=2.0s
    veh = next(t for t in frame_20 if t["class"] == "car")
    assert abs(veh["position_metres"][1] - 10.0) < 1.0  # near conflict zone center

    # Motorcycle should be approaching conflict zone.
    moto = next(t for t in frame_20 if t["class"] == "motorcycle")
    assert moto["position_metres"][0] > 0  # has moved from start


def test_run_v03_safe_turn():
    result = run_scenario("V03")
    assert result.scenario_id == "V03"

    # V03: car is stationary (speed ~0) in turning zone.
    first_frame_gt = result.ground_truth[0]["tracks"]
    veh = next(t for t in first_frame_gt if t["class"] == "car")
    assert abs(veh["speed_metres_s"]) < 0.1  # stationary
    assert abs(veh["position_metres"][1] - 8.0) < 0.01  # in turning zone (y=8)

    # Motorcycle is moving.
    moto = next(t for t in first_frame_gt if t["class"] == "motorcycle")
    assert moto["speed_metres_s"] > 1.0


def test_simulation_output_observations_schema():
    """Each frame's observations follow the shared track schema."""
    result = run_scenario("V01")
    first_frame = result.frames[0]
    assert "frame_idx" in first_frame
    assert "t_seconds" in first_frame
    assert "observed_at" in first_frame
    assert "observations" in first_frame

    obs = first_frame["observations"][0]
    assert "camera_id" in obs
    assert "observed_at" in obs
    assert "track_id" in obs
    assert "class" in obs
    assert "confidence" in obs
    assert "bbox_px" in obs
    assert obs["confidence"] == 1.0  # simulation has perfect detection
    assert obs["camera_id"] == "SIM-CAM"


def test_ground_truth_has_exact_positions():
    """Ground truth contains exact metre positions and velocities."""
    result = run_scenario("V02")
    first_gt = result.ground_truth[0]
    assert "tracks" in first_gt
    for t in first_gt["tracks"]:
        assert "position_metres" in t
        assert "velocity_metres_s" in t
        assert "speed_metres_s" in t
        assert len(t["position_metres"]) == 2
        assert len(t["velocity_metres_s"]) == 2


def test_run_invalid_scenario():
    with pytest.raises(ValueError, match="Unknown scenario"):
        run_scenario("V99")


def test_simtrack_position_interpolation():
    track = SimTrack(
        track_id=1,
        cls="motorcycle",
        waypoints=((0.0, 0, 0), (2.0, 10, 0), (4.0, 20, 0)),
    )
    # At t=1.0, should be at x=5, y=0 (midpoint of first segment).
    pos = track.position_at(1.0)
    assert abs(pos[0] - 5.0) < 0.01
    assert abs(pos[1] - 0.0) < 0.01

    # At t=3.0, should be at x=15, y=0 (midpoint of second segment).
    pos = track.position_at(3.0)
    assert abs(pos[0] - 15.0) < 0.01

    # Before start.
    pos = track.position_at(-1.0)
    assert pos == (0.0, 0.0)

    # After end.
    pos = track.position_at(10.0)
    assert pos == (20.0, 0.0)
