"""Unit tests for the transparent conflict predictor (V01, V02, V03)."""

import time

from prediction import TrackSnapshot, TransparentPredictor

# T-junction test geometry in metres (conflict zone and turning zone).
CONFLICT_ZONE = [(9, 9), (11, 9), (11, 11), (9, 11)]
TURNING_ZONE = [(8, 7), (12, 7), (12, 9), (8, 9)]

JUNCTION = {
    "junction_id": "TEST",
    "camera_id": "CAM",
    "conflict_zone": {"name": "cz", "polygon_metres": CONFLICT_ZONE},
    "turning_zone": {"name": "tz", "polygon_metres": TURNING_ZONE},
}


def _track(tid, cls, x, y, vx, vy):
    return TrackSnapshot(
        track_id=tid,
        cls=cls,
        position_metres=(x, y),
        velocity_metres_s=(vx, vy),
        observed_at=time.time(),
        confidence=0.9,
    )


# V01: Normal traffic — both straight, no conflict.
# Motorcycle in the through-lane (y=10) approaching the conflict zone.
# Vehicle in the opposite lane (y=15), moving away — no path crossing.
def test_v01_no_conflict():
    predictor = TransparentPredictor()
    moto = _track(1, "motorcycle", 0, 10, 5, 0)  # straight along y=10
    veh = _track(2, "car", 20, 15, -5, 0)  # straight along y=15, away from zone
    decision = predictor.predict([moto, veh], JUNCTION, frame_fresh=True)
    assert decision.state == "monitor"
    assert "No conflict predicted" in decision.reasons[0]


# V02: Dangerous turn — paths cross at conflict zone.
def test_v02_conflict():
    predictor = TransparentPredictor()
    # Motorcycle heading straight toward conflict zone at y=10, arriving ~2s.
    moto = _track(1, "motorcycle", 0, 10, 5, 0)
    # Vehicle heading toward conflict zone from the side, arriving ~2s.
    veh = _track(2, "car", 10, 0, 0, 5)
    decision = predictor.predict([moto, veh], JUNCTION, frame_fresh=True)
    assert decision.state == "conflict"
    assert any("arrival overlap" in r for r in decision.reasons)
    assert "time_to_conflict_s" in decision.inputs


# V03: Safe turn — car waits (stationary), no unnecessary warning.
def test_v03_no_unnecessary_warning():
    predictor = TransparentPredictor()
    moto = _track(1, "motorcycle", 0, 10, 5, 0)  # approaching conflict zone
    veh = _track(2, "car", 10, 5, 0, 0)  # stationary, not approaching
    decision = predictor.predict([moto, veh], JUNCTION, frame_fresh=True)
    assert decision.state == "monitor"
    assert "No conflict predicted" in decision.reasons[0]


# V03 extension: car in turning zone but stationary (waiting) → caution, not conflict.
def test_v03_caution_when_vehicle_waiting_in_turning_zone():
    predictor = TransparentPredictor()
    moto = _track(1, "motorcycle", 0, 10, 5, 0)  # approaching
    veh = _track(2, "car", 10, 8, 0, 0)  # stationary in turning zone
    decision = predictor.predict([moto, veh], JUNCTION, frame_fresh=True)
    assert decision.state == "caution"
    assert any("turning zone" in r for r in decision.reasons)


def test_unavailable_on_stale_frame():
    predictor = TransparentPredictor()
    moto = _track(1, "motorcycle", 0, 10, 5, 0)
    veh = _track(2, "car", 10, 0, 0, 5)
    decision = predictor.predict([moto, veh], JUNCTION, frame_fresh=False)
    assert decision.state == "unavailable"
    assert "Frame is stale" in decision.reasons


def test_unavailable_on_no_junction():
    predictor = TransparentPredictor()
    moto = _track(1, "motorcycle", 0, 10, 5, 0)
    veh = _track(2, "car", 10, 0, 0, 5)
    decision = predictor.predict([moto, veh], None, frame_fresh=True)
    assert decision.state == "unavailable"


def test_monitor_when_no_motorcycle():
    predictor = TransparentPredictor()
    veh = _track(2, "car", 10, 0, 0, 5)
    decision = predictor.predict([veh], JUNCTION, frame_fresh=True)
    assert decision.state == "monitor"
    assert "No motorcycle" in decision.reasons[0]


def test_decision_has_logged_inputs():
    predictor = TransparentPredictor()
    moto = _track(1, "motorcycle", 0, 10, 5, 0)
    veh = _track(2, "car", 10, 0, 0, 5)
    decision = predictor.predict([moto, veh], JUNCTION, frame_fresh=True)
    assert "motorcycle" in decision.inputs
    assert "vehicle" in decision.inputs
    assert decision.inputs["motorcycle"]["speed"] == 5.0
