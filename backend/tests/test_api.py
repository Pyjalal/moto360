import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

import calibration
import main


@pytest.fixture(autouse=True)
def _reset_session(tmp_path, monkeypatch):
    db = tmp_path / "test.sqlite3"
    monkeypatch.setattr(main, "DB_PATH", db)
    monkeypatch.setattr(calibration, "DB_PATH", db)
    main.session.stop()
    yield
    main.session.stop()


def _make_test_video(path: str, frames: int = 5, width: int = 320, height: int = 240) -> str:
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    out = cv2.VideoWriter(path, fourcc, 10, (width, height))
    for _ in range(frames):
        out.write(np.zeros((height, width, 3), dtype=np.uint8))
    out.release()
    return path


def test_health_and_websocket():
    with TestClient(main.app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        with client.websocket_connect("/ws") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "vision"
            assert msg["status"]["state"] == "unavailable"


def test_events_persist_and_paginate():
    with TestClient(main.app) as client:
        first = client.post("/events", json={"event_type": "observation", "payload": {"value": 1}})
        second = client.post("/events", json={"event_type": "observation", "payload": {"value": 2}})
        assert first.status_code == second.status_code == 201
        assert second.json()["sequence"] > first.json()["sequence"]
        assert client.get("/events", params={"after": first.json()["sequence"]}).json() == [second.json()]
        assert len(client.get("/events", params={"limit": 1}).json()) == 1
        assert client.post("/events", json={"event_type": "", "payload": {}}).status_code == 422
        assert client.get("/events", params={"limit": 0}).status_code == 422
    with TestClient(main.app) as client:
        assert len(client.get("/events").json()) == 2


def test_vision_status_when_idle():
    with TestClient(main.app) as client:
        resp = client.get("/vision/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["state"] == "unavailable"
        assert data["running"] is False


def test_vision_stream_returns_503_when_idle():
    with TestClient(main.app) as client:
        resp = client.get("/vision/stream")
        assert resp.status_code == 503


def test_vision_start_stop_with_synthetic_video(tmp_path):
    video_path = str(tmp_path / "test.mp4")
    _make_test_video(video_path, frames=3)
    with TestClient(main.app) as client:
        start = client.post("/vision/start", json={"source": video_path, "camera_id": "cam-test"})
        assert start.status_code == 200
        assert start.json()["running"] is True
        assert start.json()["camera_id"] == "cam-test"

        # Double-start should return 409 Conflict.
        assert client.post("/vision/start", json={"source": video_path}).status_code == 409

        stop = client.post("/vision/stop")
        assert stop.status_code == 200
        assert stop.json()["running"] is False


def test_vision_tracks_when_idle():
    with TestClient(main.app) as client:
        resp = client.get("/vision/tracks")
        assert resp.status_code == 200
        assert resp.json() == []


def test_vision_start_rejects_empty_source():
    with TestClient(main.app) as client:
        assert client.post("/vision/start", json={"source": ""}).status_code == 422


def test_calibrate_returns_homography_and_error():
    with TestClient(main.app) as client:
        resp = client.post("/junction/calibrate", json={
            "points": [
                {"pixel_u": 0, "pixel_v": 0, "metre_x": 0, "metre_y": 0},
                {"pixel_u": 100, "pixel_v": 0, "metre_x": 10, "metre_y": 0},
                {"pixel_u": 100, "pixel_v": 100, "metre_x": 10, "metre_y": 10},
                {"pixel_u": 0, "pixel_v": 100, "metre_x": 0, "metre_y": 10},
            ]
        })
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["homography"]) == 9
        assert data["reprojection_error"] < 0.01


def test_calibrate_rejects_fewer_than_four_points():
    with TestClient(main.app) as client:
        resp = client.post("/junction/calibrate", json={
            "points": [
                {"pixel_u": 0, "pixel_v": 0, "metre_x": 0, "metre_y": 0},
                {"pixel_u": 100, "pixel_v": 0, "metre_x": 10, "metre_y": 0},
            ]
        })
        assert resp.status_code == 422


def test_junction_preset():
    with TestClient(main.app) as client:
        resp = client.get("/junction/preset")
        assert resp.status_code == 200
        data = resp.json()
        assert data["junction_id"] == "MY-001"
        assert data["camera_id"] == "CAM 01"
        assert data["traffic_rule"] == "left-hand"
        assert len(data["lanes"]) == 3
        assert data["conflict_zone"] is not None


def test_junction_save_and_load():
    config = {
        "junction_id": "TEST-001",
        "camera_id": "CAM-T",
        "traffic_rule": "left-hand",
        "calibration": {
            "points": [
                {"pixel_u": 0, "pixel_v": 0, "metre_x": 0, "metre_y": 0},
                {"pixel_u": 200, "pixel_v": 0, "metre_x": 20, "metre_y": 0},
                {"pixel_u": 200, "pixel_v": 200, "metre_x": 20, "metre_y": 20},
                {"pixel_u": 0, "pixel_v": 200, "metre_x": 0, "metre_y": 20},
            ]
        },
        "lanes": [{"name": "lane-1", "polygon_px": [[10, 10], [100, 10], [100, 50], [10, 50]]}],
        "approach_paths": [],
        "turning_zone": {"name": "tz", "polygon_px": [[80, 80], [120, 80], [120, 120], [80, 120]]},
        "conflict_zone": {"name": "cz", "polygon_px": [[90, 90], [110, 90], [110, 110], [90, 110]]},
    }
    with TestClient(main.app) as client:
        save = client.post("/junction/save", json=config)
        assert save.status_code == 200
        saved = save.json()
        assert saved["junction_id"] == "TEST-001"
        assert saved["calibration"] is not None
        assert len(saved["lanes"][0]["polygon_metres"]) == 4

        load = client.get("/junction/TEST-001/CAM-T")
        assert load.status_code == 200
        assert load.json()["junction_id"] == "TEST-001"

        not_found = client.get("/junction/NOPE/NOCAM")
        assert not_found.status_code == 404


def test_junction_list():
    with TestClient(main.app) as client:
        client.post("/junction/save", json={
            "junction_id": "L-001", "camera_id": "C-1",
            "lanes": [], "approach_paths": [],
        })
        client.post("/junction/save", json={
            "junction_id": "L-002", "camera_id": "C-2",
            "lanes": [], "approach_paths": [],
        })
        resp = client.get("/junctions")
        assert resp.status_code == 200
        items = resp.json()
        ids = {(i["junction_id"], i["camera_id"]) for i in items}
        assert ("L-001", "C-1") in ids
        assert ("L-002", "C-2") in ids
