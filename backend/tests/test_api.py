import cv2
import numpy as np
import pytest
from fastapi.testclient import TestClient

import calibration
import connectivity
import incident
import main
import warning
from validation.performance import evaluate_holdout


@pytest.fixture(autouse=True)
def _reset_session(tmp_path, monkeypatch):
    db = tmp_path / "test.sqlite3"
    monkeypatch.setattr(main, "DB_PATH", db)
    monkeypatch.setattr(calibration, "DB_PATH", db)
    monkeypatch.setattr(warning, "DB_PATH", db)
    monkeypatch.setattr(incident, "DB_PATH", db)
    monkeypatch.setattr(connectivity, "DB_PATH", db)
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


def test_runtime_reports_lab_contract_and_alerts_on_missing_evaluation_fixture(monkeypatch, tmp_path):
    import main

    with TestClient(main.app) as client:
        result = client.get("/runtime")
        assert result.status_code == 200
        assert result.json()["api_contract"] == 1
        assert result.json()["modules"]["safety_lab"]["available"] is True
        monkeypatch.setattr(main, "PERFORMANCE_FIXTURE", tmp_path / "missing.csv")
        assert client.get("/runtime").json()["modules"]["insights"]["available"] is False
        report = client.get("/performance-lab/report")
        assert report.status_code == 503
        assert "holdout" in report.json()["detail"].lower()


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


def test_scenario_replays_persisted_frames_and_recalculates_without_delivering():
    with TestClient(main.app) as client:
        response = client.post("/scenario-lab/record", json={"scenario_id": "V02"})
        assert response.status_code == 201
        event_id = response.json()["event_id"]
        baseline = client.post("/scenario-lab/evaluate", json={"event_id": event_id}).json()
        changed = client.post("/scenario-lab/evaluate", json={
            "event_id": event_id, "track_id": 1, "speed_factor": 0.2, "warning_delay_s": 0.5,
        }).json()
        delayed = client.post("/scenario-lab/evaluate", json={
            "event_id": event_id, "warning_delay_s": 0.5,
        }).json()
        assert baseline["synthetic"] is True
        assert baseline["frames"][0]["decision"]["state"] == "conflict"
        assert changed["frames"][0]["decision"]["state"] == "monitor"
        assert delayed["warning_lead_s"] == pytest.approx(baseline["warning_lead_s"] - 0.5)
        assert client.get("/scenario-lab/events").json()[0]["event_id"] == event_id
        assert warning.current_warning() is None


def test_stored_event_without_track_evidence_returns_explanation():
    with TestClient(main.app) as client:
        event = client.post("/events", json={"event_type": "note", "payload": {"message": "No footage"}}).json()
        response = client.post("/scenario-lab/evaluate", json={"event_id": event["event_id"]})
        assert response.status_code == 422
        assert "no replayable" in response.json()["detail"].lower()


def test_performance_report_accounts_for_holdout_and_exports_reproducible_evidence():
    with TestClient(main.app) as client:
        response = client.get("/performance-lab/report?include_evidence=true")
        assert response.status_code == 200
        report = response.json()
        controlled = report["controlled"]
        assert controlled["case_counts"] == {
            "dangerous": 10, "normal_safe": 10, "visibility_failure": 5, "connectivity_failure": 5,
        }
        assert len(controlled["cases"]) == len({row["case_id"] for row in controlled["cases"]}) == 30
        assert controlled["models"]["A"]["false_warnings"] == {"count": 10, "total": 10}
        for model in controlled["models"].values():
            assert model["recall"]["total"] == 10
            assert model["abstention"]["count"] > 0
            assert model["delivery_success"]["count"] < model["delivery_success"]["total"]
            assert model["expiry_count"] > 0
        for case in controlled["cases"]:
            frame = case["frames"][0]
            assert "truth" in frame and "observations" in frame and "epoch" in frame
            assert set(frame["predictions"]) == {"A", "B", "C"}
        evaluate_holdout.cache_clear()
        assert client.get("/performance-lab/report?include_evidence=true").json() == report
        assert report["recorded_transport"]["samples"] == []
        assert warning.current_warning() is None


def test_performance_recorded_delivery_keeps_late_ack_out_of_success():
    for event_id, ack in [("on-time", "2026-01-01T00:00:01+00:00"), ("late", "2026-01-01T00:00:05+00:00")]:
        connectivity.measure_delivery(
            event_id, "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00.250+00:00",
            "2026-01-01T00:00:04+00:00", ack,
        )
    with TestClient(main.app) as client:
        transport = client.get("/performance-lab/report").json()["recorded_transport"]["modes"]["local"]
    assert transport["success"] == {"count": 1, "total": 2}
    assert transport["expiry_count"] == 1
    assert transport["delivery_delay_ms"] == {"mean": 250, "samples": 2}
    assert transport["trigger_to_ack_ms"] == {"mean": 1000, "samples": 1}


def test_vision_status_when_idle():
    with TestClient(main.app) as client:
        resp = client.get("/vision/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["state"] == "unavailable"
        assert data["running"] is False


def test_display_state_fails_visible_with_an_unexpired_warning_after_camera_stops(monkeypatch):
    with TestClient(main.app) as client:
        event = warning.deliver_warning("MY-001", "CAM 01", "caution", ["Controlled warning test"])
        set_status = {"running": True, "frame_fresh": True, "camera_id": "CAM 01", "state": "monitor"}
        monkeypatch.setattr(main.session, "status", lambda: set_status)
        display = client.get("/warning/display-state").json()
        assert display["state"] == "warning"
        assert display["warning"]["event_id"] == event["event_id"]
        set_status.update(running=False, frame_fresh=False, state="unavailable")
        assert client.get("/warning/display-state").json() == {"state": "unavailable", "warning": None}
        assert client.get("/warning/current").json()["event_id"] == event["event_id"]
        set_status.update(running=True, frame_fresh=True, state="monitor", started_at="2100-01-01T00:00:00+00:00")
        assert client.get("/warning/display-state").json() == {"state": "blank", "warning": None}


def test_readiness_requires_camera_evidence_and_estimates_lead_from_budget(monkeypatch):
    with TestClient(main.app) as client:
        config = {
            "junction_id": "J-readiness",
            "camera_id": "C-readiness",
            "calibration": {"points": [
                {"pixel_u": x, "pixel_v": y, "metre_x": x / 2, "metre_y": y / 2}
                for x, y in [(0, 0), (200, 0), (200, 200), (0, 200)]
            ]},
            "conflict_zone": {"name": "conflict", "polygon_px": [[139, 20], [160, 20], [160, 50], [139, 50]]},
        }
        assert client.post("/junction/save", json=config).status_code == 200
        request = {
            "junction_id": "J-readiness",
            "camera_id": "C-readiness",
            "entry_px": [10, 35],
            "conflict_px": [140, 35],
            "speed_kmh": 60,
            "visibility": "clear",
            "delivery_budget_ms": 250,
        }
        result = client.post("/junction/readiness", json=request)
        assert result.status_code == 200
        report = result.json()
        assert report["observable_distance_m"] == pytest.approx(65)
        assert report["observable_time_s"] == pytest.approx(3.9)
        assert report["classification"] == "insufficient evidence"
        assert report["track_continuity"] is None
        assert report["achievable_warning_lead_s"] is None

        # Provide a controlled capture snapshot without claiming it is field evidence.
        monkeypatch.setattr(main.session, "readiness_evidence", lambda camera_id: {
            "frame_fresh": True, "frame_age_ms": 50, "frame_size": (200, 200),
            "active_tracks": 3, "lost_tracks": 0, "processing_latency_ms": 50,
        } if camera_id == "C-readiness" else {})
        report = client.post("/junction/readiness", json=request).json()
        assert report["classification"] == "candidate"
        assert report["achievable_warning_lead_s"] == pytest.approx(3.6)
        assert client.post("/junction/readiness", json={**request, "visibility": "limited"}).json()[
            "classification"
        ] == "review placement"
        assert client.post("/junction/readiness", json={**request, "entry_px": [210, 35]}).json()[
            "classification"
        ] == "insufficient evidence"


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


# Warning endpoint tests (M08 Smart Roadside Display)


def test_warning_deliver_and_current():
    with TestClient(main.app) as client:
        resp = client.post("/warning/deliver", json={
            "junction_id": "MY-001",
            "camera_id": "CAM 01",
            "state": "caution",
            "reasons": ["Motorcycle approaching turning zone"],
            "ttl_seconds": 10,
        })
        assert resp.status_code == 201
        warning = resp.json()
        assert warning["event_id"]
        assert warning["sequence"] > 0
        assert warning["state"] == "caution"
        assert warning["junction_id"] == "MY-001"
        assert "Motorcycle" in warning["reasons"][0]
        assert warning["expires_at"] > warning["created_at"]

        # GET /warning/current returns the non-expired warning.
        current = client.get("/warning/current")
        assert current.status_code == 200
        assert current.json()["event_id"] == warning["event_id"]


def test_warning_current_returns_null_when_empty():
    with TestClient(main.app) as client:
        resp = client.get("/warning/current")
        assert resp.status_code == 200
        assert resp.json() is None


def test_warning_deliver_rejects_invalid_state():
    with TestClient(main.app) as client:
        resp = client.post("/warning/deliver", json={
            "junction_id": "MY-001",
            "camera_id": "CAM 01",
            "state": "monitor",
            "reasons": ["test"],
        })
        assert resp.status_code == 422


def test_warning_deliver_rejects_empty_reasons():
    with TestClient(main.app) as client:
        resp = client.post("/warning/deliver", json={
            "junction_id": "MY-001",
            "camera_id": "CAM 01",
            "state": "caution",
            "reasons": [],
        })
        assert resp.status_code == 422


def test_warning_same_amber_for_caution_and_conflict():
    """Both caution and conflict states are valid warnings (same amber display)."""
    with TestClient(main.app) as client:
        c = client.post("/warning/deliver", json={
            "junction_id": "MY-001", "camera_id": "CAM 01",
            "state": "caution", "reasons": ["approaching"],
        })
        assert c.status_code == 201
        assert c.json()["state"] == "caution"

        f = client.post("/warning/deliver", json={
            "junction_id": "MY-001", "camera_id": "CAM 01",
            "state": "conflict", "reasons": ["overlap"],
        })
        assert f.status_code == 201
        assert f.json()["state"] == "conflict"

        # Current warning is the latest one (conflict).
        current = client.get("/warning/current").json()
        assert current["state"] == "conflict"


def test_warning_ack():
    with TestClient(main.app) as client:
        deliver = client.post("/warning/deliver", json={
            "junction_id": "MY-001", "camera_id": "CAM 01",
            "state": "conflict", "reasons": ["path overlap"],
        })
        event_id = deliver.json()["event_id"]

        ack = client.post("/warning/ack", json={
            "event_id": event_id,
            "rendered_at": deliver.json()["created_at"],
        })
        assert ack.status_code == 201
        assert ack.json()["event_id"] == event_id
        assert ack.json()["rendered_at"] == deliver.json()["created_at"]

        acks = client.get("/warning/acks", params={"event_id": event_id})
        assert acks.status_code == 200
        assert len(acks.json()) == 1
        assert acks.json()[0]["event_id"] == event_id


def test_warning_expiry():
    """Expired warnings are not returned by /warning/current."""
    with TestClient(main.app) as client:
        deliver = client.post("/warning/deliver", json={
            "junction_id": "MY-001", "camera_id": "CAM 01",
            "state": "caution", "reasons": ["test"],
            "ttl_seconds": 0.1,
        })
        assert deliver.status_code == 201
        assert client.get("/warning/current").json() is not None

        import time as _time
        _time.sleep(0.2)
        assert client.get("/warning/current").json() is None


def test_warning_in_websocket():
    """WebSocket messages include the warning field."""
    with TestClient(main.app) as client:
        client.post("/warning/deliver", json={
            "junction_id": "MY-001", "camera_id": "CAM 01",
            "state": "caution", "reasons": ["approaching"],
        })
        with client.websocket_connect("/ws") as ws:
            msg = ws.receive_json()
            assert "warning" in msg
            assert msg["warning"] is not None
            assert msg["warning"]["state"] == "caution"


# Incident management tests (M01 Operator workflow)


def _create_test_incident(client, risk_level="conflict"):
    resp = client.post("/incidents", json={
        "junction_id": "MY-001",
        "camera_id": "CAM 01",
        "risk_level": risk_level,
        "snapshot": {"tracks": [], "reasons": ["path overlap"]},
    })
    assert resp.status_code == 201
    return resp.json()


def test_incident_create_and_list():
    with TestClient(main.app) as client:
        inc = _create_test_incident(client)
        assert inc["incident_id"]
        assert inc["state"] == "open"
        assert inc["risk_level"] == "conflict"
        assert inc["junction_id"] == "MY-001"
        assert inc["ack_status"] == "pending"
        assert inc["snapshot"]["reasons"] == ["path overlap"]

        inc2 = _create_test_incident(client, risk_level="caution")
        assert inc2["risk_level"] == "caution"

        # List all incidents.
        all_inc = client.get("/incidents")
        assert all_inc.status_code == 200
        assert len(all_inc.json()) == 2

        # List only open incidents.
        open_inc = client.get("/incidents", params={"state": "open"})
        assert len(open_inc.json()) == 2


def test_incident_detail_includes_audit_trail():
    with TestClient(main.app) as client:
        inc = _create_test_incident(client)
        detail = client.get(f"/incidents/{inc['incident_id']}")
        assert detail.status_code == 200
        data = detail.json()
        assert data["incident_id"] == inc["incident_id"]
        assert len(data["audit_trail"]) >= 1
        assert data["audit_trail"][0]["event_type"] == "created"


def test_incident_classify():
    with TestClient(main.app) as client:
        inc = _create_test_incident(client)
        resp = client.post(f"/incidents/{inc['incident_id']}/classify", json={
            "classification": "near-miss",
            "actor": "operator-1",
        })
        assert resp.status_code == 200
        assert resp.json()["classification"] == "near-miss"

        # Verify audit trail.
        detail = client.get(f"/incidents/{inc['incident_id']}").json()
        events = [e for e in detail["audit_trail"] if e["event_type"] == "classified"]
        assert len(events) == 1
        assert events[0]["detail"] == "near-miss"
        assert events[0]["actor"] == "operator-1"


def test_incident_classify_rejects_invalid():
    with TestClient(main.app) as client:
        inc = _create_test_incident(client)
        resp = client.post(f"/incidents/{inc['incident_id']}/classify", json={
            "classification": "definitely-bad",
        })
        assert resp.status_code == 422


def test_incident_assign():
    with TestClient(main.app) as client:
        inc = _create_test_incident(client)
        resp = client.post(f"/incidents/{inc['incident_id']}/assign", json={
            "owner": "responder-1",
            "actor": "dispatcher",
        })
        assert resp.status_code == 200
        assert resp.json()["owner"] == "responder-1"


def test_incident_action():
    with TestClient(main.app) as client:
        inc = _create_test_incident(client)
        resp = client.post(f"/incidents/{inc['incident_id']}/action", json={
            "action": "Reviewed footage, motorcycle braked safely.",
            "actor": "operator-1",
        })
        assert resp.status_code == 200
        detail = client.get(f"/incidents/{inc['incident_id']}").json()
        actions = [e for e in detail["audit_trail"] if e["event_type"] == "action"]
        assert len(actions) == 1
        assert "braked" in actions[0]["detail"]


def test_incident_close():
    with TestClient(main.app) as client:
        inc = _create_test_incident(client)
        # Full workflow: classify → assign → action → close
        client.post(f"/incidents/{inc['incident_id']}/classify", json={"classification": "near-miss"})
        client.post(f"/incidents/{inc['incident_id']}/assign", json={"owner": "resp-1"})
        client.post(f"/incidents/{inc['incident_id']}/action", json={"action": "No intervention needed."})
        close = client.post(f"/incidents/{inc['incident_id']}/close", json={
            "outcome": "Near miss resolved. No injuries.",
            "actor": "operator-1",
        })
        assert close.status_code == 200
        assert close.json()["state"] == "closed"
        assert "Near miss" in close.json()["outcome"]

        # Closed incidents appear in state filter.
        closed_list = client.get("/incidents", params={"state": "closed"}).json()
        assert len(closed_list) == 1
        open_list = client.get("/incidents", params={"state": "open"}).json()
        assert len(open_list) == 0


def test_incident_404():
    with TestClient(main.app) as client:
        assert client.get("/incidents/no-such-id").status_code == 404
        assert client.post("/incidents/no-such-id/classify", json={"classification": "near-miss"}).status_code == 404
        assert client.post("/incidents/no-such-id/assign", json={"owner": "x"}).status_code == 404
        assert client.post("/incidents/no-such-id/close", json={"outcome": "x"}).status_code == 404


def test_incident_create_rejects_invalid_risk():
    with TestClient(main.app) as client:
        resp = client.post("/incidents", json={
            "junction_id": "MY-001",
            "camera_id": "CAM 01",
            "risk_level": "monitor",
        })
        assert resp.status_code == 422


# Simulation endpoint tests (V01-V03)


def test_simulation_scenarios():
    with TestClient(main.app) as client:
        resp = client.get("/simulation/scenarios")
        assert resp.status_code == 200
        scenarios = resp.json()
        assert len(scenarios) == 3
        ids = {s["scenario_id"] for s in scenarios}
        assert ids == {"V01", "V02", "V03"}
        for s in scenarios:
            assert s["synthetic"] is True


def test_simulation_run_v01():
    with TestClient(main.app) as client:
        resp = client.post("/simulation/run", json={"scenario_id": "V01"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["scenario_id"] == "V01"
        assert data["synthetic"] is True
        assert len(data["frames"]) == 100  # 10s * 10fps
        assert len(data["ground_truth"]) == 100


def test_simulation_run_invalid():
    with TestClient(main.app) as client:
        resp = client.post("/simulation/run", json={"scenario_id": "V99"})
        assert resp.status_code == 422


# Connectivity and latency measurement tests (M07 5G Control Centre)


def test_connectivity_status_when_empty():
    with TestClient(main.app) as client:
        resp = client.get("/connectivity/status")
        assert resp.status_code == 200
        data = resp.json()
        assert data["online"] is False
        assert data["recent_count"] == 0
        assert data["delivery_success_rate"] == 0.0


def test_connectivity_measure_success():
    with TestClient(main.app) as client:
        now = "2026-01-01T00:00:00+00:00"
        ack = "2026-01-01T00:00:00.150+00:00"
        resp = client.post("/connectivity/measure", json={
            "event_id": "evt-1",
            "trigger_at": now,
            "delivery_at": now,
            "render_ack_at": ack,
            "mode": "local",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["failed"] is False
        assert data["rtt_ms"] is not None
        assert data["rtt_ms"] > 0
        assert data["mode"] == "local"

        # Status now shows online.
        status = client.get("/connectivity/status").json()
        assert status["online"] is True
        assert status["recent_count"] == 1
        assert status["delivery_success_rate"] == 1.0


def test_connectivity_measure_failed():
    with TestClient(main.app) as client:
        resp = client.post("/connectivity/measure", json={
            "event_id": "evt-2",
            "trigger_at": "2026-01-01T00:00:00+00:00",
            "delivery_at": "2026-01-01T00:00:01+00:00",
            "mode": "relay",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["failed"] is True
        assert data["failure_reason"] == "No render ACK received"


def test_connectivity_measure_expired_delivery():
    with TestClient(main.app) as client:
        resp = client.post("/connectivity/measure", json={
            "event_id": "evt-3",
            "trigger_at": "2026-01-01T00:00:00+00:00",
            "delivery_at": "2026-01-01T00:00:12+00:00",
            "expires_at": "2026-01-01T00:00:10+00:00",
            "render_ack_at": "2026-01-01T00:00:12+00:00",
            "mode": "local",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["failure_reason"] == "Delivered after expiry"


def test_connectivity_measurements_list():
    with TestClient(main.app) as client:
        for i in range(3):
            client.post("/connectivity/measure", json={
                "event_id": f"evt-{i}",
                "trigger_at": "2026-01-01T00:00:00+00:00",
                "delivery_at": "2026-01-01T00:00:01+00:00",
                "render_ack_at": "2026-01-01T00:00:01.100+00:00",
            })
        resp = client.get("/connectivity/measurements")
        assert resp.status_code == 200
        assert len(resp.json()) == 3


def test_connectivity_measure_rejects_invalid_mode():
    with TestClient(main.app) as client:
        resp = client.post("/connectivity/measure", json={
            "event_id": "evt-x",
            "trigger_at": "2026-01-01T00:00:00+00:00",
            "delivery_at": "2026-01-01T00:00:01+00:00",
            "mode": "cellular",
        })
        assert resp.status_code == 422
