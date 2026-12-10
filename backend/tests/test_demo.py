"""The live scenario runner drives the real predictor and warning store."""

import time

from fastapi.testclient import TestClient

import main


def _run(client, scenario_id, seconds=4.5):
    resp = client.post("/demo/start", json={"scenario_id": scenario_id, "moto_kmh": 110, "loop": False})
    assert resp.status_code == 200
    states, warned = set(), False
    deadline = time.time() + seconds
    while time.time() < deadline:
        state = client.get("/demo/state").json()
        if state["running"]:
            assert state["synthetic"] is True
            states.add(state["decision"]["state"])
        if client.get("/demo/warning").json() is not None:
            warned = True
        time.sleep(0.1)
    client.post("/demo/stop")
    return states, warned


def test_dangerous_turn_reaches_conflict_and_delivers_a_warning(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "t.sqlite3", raising=False)
    with TestClient(main.app) as client:
        states, warned = _run(client, "V02")
        assert "conflict" in states
        assert warned
        incidents = client.get("/incidents").json()
        assert any(i["junction_id"] == "SIM-T1" for i in incidents)


def test_normal_traffic_never_shows_amber():
    with TestClient(main.app) as client:
        states, _ = _run(client, "V01", seconds=3.5)
        assert states <= {"monitor"}


def test_unknown_scenario_and_out_of_range_speed_are_rejected():
    with TestClient(main.app) as client:
        assert client.post("/demo/start", json={"scenario_id": "V99"}).status_code == 422
        assert client.post("/demo/start", json={"scenario_id": "V02", "moto_kmh": 500}).status_code == 422


def test_demo_start_requires_confirmation_for_the_current_mp4(monkeypatch):
    camera = main.VisionSession()
    camera.kind = "file"
    camera.playback = "paused"
    camera.session_id = "paused-clip"
    monkeypatch.setattr(main, "session", camera)
    body = {"scenario_id": "V02"}
    with TestClient(main.app) as client:
        blocked = client.post("/demo/start", json=body)
        assert blocked.status_code == 409
        assert blocked.json()["detail"]["camera_session_id"] == "paused-clip"
        assert client.post("/demo/start", json={**body, "stop_camera_session_id": "old-clip"}).status_code == 409
        assert client.post("/demo/start", json={
            "scenario_id": "V99", "stop_camera_session_id": "paused-clip",
        }).status_code == 422
        assert camera.playback == "paused"
        try:
            started = client.post("/demo/start", json={**body, "stop_camera_session_id": "paused-clip"})
            assert started.status_code == 200
            assert camera.playback == "stopped"
            assert main.demo_runner.active
            assert client.post("/vision/start", json={"source": "rtsp://camera/stream"}).status_code == 409
            assert client.post("/vision/playback", json={"action": "restart"}).status_code == 409
        finally:
            client.post("/demo/stop")


def test_demo_confirmation_cannot_stop_live_camera(monkeypatch):
    camera = main.VisionSession()
    camera.kind = "live"
    camera.playback = "playing"
    camera.session_id = "rtsp-session"
    monkeypatch.setattr(main, "session", camera)
    with TestClient(main.app) as client:
        result = client.post("/demo/start", json={"scenario_id": "V02", "stop_camera_session_id": "rtsp-session"})
        assert result.status_code == 409
        assert "Stop it in Live Intelligence" in result.json()["detail"]
        assert camera.playback == "playing"


def test_idle_state_is_unavailable_not_safe():
    with TestClient(main.app) as client:
        client.post("/demo/stop")
        state = client.get("/demo/state").json()
        assert state["running"] is False
        assert state["decision"]["state"] == "unavailable"


def test_render_ack_logs_a_delivery_measurement():
    with TestClient(main.app) as client:
        w = client.post("/warning/deliver", json={"junction_id": "J", "camera_id": "C", "state": "caution", "reasons": ["r"]}).json()
        client.post("/warning/ack", json={"event_id": w["event_id"], "rendered_at": w["created_at"]})
        rows = client.get("/connectivity/measurements").json()
        assert any(r["event_id"] == w["event_id"] and r["rtt_ms"] is not None for r in rows)


def test_roadside_display_state_follows_the_running_demo():
    with TestClient(main.app, client=("127.0.0.1", 50000)) as client:
        client.post("/demo/stop")
        assert client.get("/warning/display-state").json()["state"] == "unavailable"
        pair = client.post("/warning/demo/pair", json={"source": "synthetic", "label": "Synthetic fixture"}).json()
        headers = {"Authorization": f'Bearer {pair["token"]}'}
        client.post("/demo/start", json={"scenario_id": "V02", "moto_kmh": 110, "loop": False})
        seen = set()
        deadline = time.time() + 4
        while time.time() < deadline:
            seen.add(client.get("/warning/demo/state", headers=headers).json()["state"])
            time.sleep(0.1)
        client.post("/demo/stop")
        assert "warning" in seen
        assert client.get("/warning/demo/state", headers=headers).json()["state"] == "unavailable"


def test_amber_decision_does_not_flicker_and_events_are_reported(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "DB_PATH", tmp_path / "t.sqlite3", raising=False)
    with TestClient(main.app) as client:
        client.post("/demo/start", json={"scenario_id": "V02", "moto_kmh": 60, "loop": False})
        seen, events = [], []
        deadline = time.time() + 6
        while time.time() < deadline:
            state = client.get("/demo/state").json()
            if not state["running"]:
                break
            if not state["passed"]:
                seen.append(state["decision"]["state"])
            events = state["events"] or events
            time.sleep(0.05)
        client.post("/demo/stop")
        amber = [s in ("caution", "conflict") for s in seen]
        assert any(amber)
        first = amber.index(True)
        assert all(amber[first:]), "decision dropped back to monitoring before the rider passed"
        assert any(e["kind"] == "warning" for e in events)
