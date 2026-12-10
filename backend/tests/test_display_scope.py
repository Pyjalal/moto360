import time

from fastapi.testclient import TestClient

import calibration
import connectivity
import main
import warning
from simulation import CONFLICT_ZONE, START_EPOCH, TURNING_ZONE


def test_prediction_creates_a_scoped_warning_and_seek_invalidates_it(monkeypatch, tmp_path):
    db = tmp_path / "camera.sqlite3"
    for module in (warning, calibration, connectivity):
        monkeypatch.setattr(module, "DB_PATH", db)
    status = {"camera_id": "test", "session_id": "clip", "segment_id": 1, "started_at": None,
              "demonstration": True, "kind": "file", "running": True, "frame_fresh": True, "state": "monitor"}
    monkeypatch.setattr(main.session, "status", lambda: status)
    junction = {
        "junction_id": "test-junction",
        "calibration": {"homography": [1, 0, 0, 0, 1, 0, 0, 0, 1], "reprojection_error": 0},
        "conflict_zone": {"polygon_metres": CONFLICT_ZONE}, "turning_zone": {"polygon_metres": TURNING_ZONE},
    }
    monkeypatch.setattr(main, "list_junctions", lambda: [{"junction_id": "test-junction", "camera_id": "test"}])
    monkeypatch.setattr(main, "load_junction", lambda *_: junction)
    import datetime as dt
    histories = []
    for tid, kind in [(1, "motorcycle"), (2, "car")]:
        observations = []
        for index in (0, 1):
            x, y = (1 + index, 10) if tid == 1 else (10, 1 + index)
            observations.append({
                "track_id": tid, "class": kind, "bbox_px": [x - 1, y - 1, x + 1, y + 1], "confidence": 1,
                "observed_at": dt.datetime.fromtimestamp(time.time() + index / 10, dt.UTC).isoformat(),
                "media_s": START_EPOCH + index / 5,
            })
        histories.append({"track_id": tid, "status": "active", "observations": observations})
    decision = main._analyze_camera("test", status, histories)
    assert decision["state"] == "conflict"
    main._publish_camera_warning(status, decision)
    monkeypatch.setattr(main.session, "prediction", decision)
    with TestClient(main.app, client=("127.0.0.1", 50000)) as client:
        assert client.get("/warning/current").json() is None
        assert client.get("/warning/display-state").json()["state"] != "warning"
        pair = client.post("/warning/demo/pair", json={"source": "recorded", "label": "Browser fixture"}).json()
        headers = {"Authorization": f'Bearer {pair["token"]}'}
        result = client.get("/warning/demo/state", headers=headers).json()
        assert result["state"] == "warning"
        event = result["warning"]
        assert event["session_id"] == "clip" and event["segment_id"] == 1
        assert client.get("/warning/demo/state", headers={"Authorization": "Bearer unknown"}).status_code == 403
        payload = {"event_id": event["event_id"], "rendered_at": dt.datetime.now(dt.UTC).isoformat()}
        one = client.post("/warning/demo/ack", json=payload, headers=headers).json()
        two = client.post("/warning/demo/ack", json=payload, headers=headers).json()
        assert one["id"] == two["id"]
        assert len(warning.list_acks(event["event_id"])) == 1
        status["segment_id"] = 2
        status["frame_fresh"] = False
        assert client.get("/warning/demo/state", headers=headers).json()["state"] == "unavailable"
        assert client.post("/warning/demo/ack", json=payload, headers=headers).status_code == 409


def test_guarded_lan_allows_display_routes_but_rejects_operator_access(monkeypatch):
    monkeypatch.setenv("MOTO360_DEMO_LAN", "1")
    with TestClient(main.app, client=("192.168.42.12", 50000)) as client:
        assert client.get("/runtime").status_code == 403
        assert client.post("/warning/demo/pair", json={"source": "recorded", "label": "Untrusted"}).status_code == 403
        assert client.get("/warning/current").status_code == 403
        assert client.get("/warning/demo/state").status_code == 403
        assert client.post("/vision/stop").status_code == 403
