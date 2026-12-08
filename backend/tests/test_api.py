from fastapi.testclient import TestClient

import main


def test_health_and_websocket(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "events.sqlite3")
    with TestClient(main.app) as client:
        assert client.get("/health").json() == {"status": "ok"}
        with client.websocket_connect("/ws") as ws:
            assert ws.receive_json()["state"] == "unavailable"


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
