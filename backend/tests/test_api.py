import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

import main


@pytest.fixture(autouse=True)
def _reset_session():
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


def test_health_and_websocket(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "events.sqlite3")
    with TestClient(main.app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        with client.websocket_connect("/ws") as ws:
            msg = ws.receive_json()
            assert msg["type"] == "vision"
            assert msg["status"]["state"] == "unavailable"


def test_events_persist_and_paginate(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "events.sqlite3")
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
