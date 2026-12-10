from fastapi.testclient import TestClient

import main
import warning


def test_caution_uses_matched_frames_and_respects_driver_response(monkeypatch, tmp_path):
    monkeypatch.setattr(warning, "DB_PATH", tmp_path / "warnings.sqlite3")
    with TestClient(main.app) as client:
        request = {"scenario_id": "V02", "intervention": "caution", "reaction_delay_s": 0.3}
        response = client.post("/intervention-lab/compare", json=request)
        assert response.status_code == 200
        result = response.json()
        assert result["original"]["frames"][0]["tracks"] == result["alternative"]["frames"][0]["tracks"]
        assert result["outcomes"]["original"]["conflict_episodes"] == 1
        assert result["outcomes"]["alternative"]["conflict_episodes"] == 0
        assert result["outcomes"]["turning_vehicle_delay_s"] > 0
        assert result["outcomes"]["original"]["warning_lead_s"] > 0
        assert result["outcomes"]["alternative"]["warning_lead_s"] is None
        ignored = client.post("/intervention-lab/compare", json={**request, "response": "ignores"}).json()
        assert ignored["outcomes"]["alternative"]["conflict_episodes"] == 1
        assert ignored["outcomes"]["turning_vehicle_delay_s"] == 0
        delayed = client.post("/intervention-lab/compare", json={
            **request, "response": "delays", "hesitation_s": 2,
        }).json()
        assert delayed["outcomes"]["alternative"]["conflict_episodes"] == 1
        assert delayed["assumptions"]["model_action"]["braking_starts_s"] == 2.3
        assert warning.current_warning() is None
        assert warning.list_acks() == []


def test_physical_controls_need_feasibility_and_hold_outside_conflict():
    with TestClient(main.app) as client:
        request = {"scenario_id": "V02", "intervention": "protected_phase"}
        assert client.post("/intervention-lab/compare", json=request).status_code == 422
        assert client.post("/intervention-lab/compare", json={**request, "feasible": True}).status_code == 422
        delays = {}
        for intervention in ("protected_phase", "layout"):
            response = client.post("/intervention-lab/compare", json={
                **request, "intervention": intervention, "signalised": True, "feasible": True,
            })
            assert response.status_code == 200
            result = response.json()
            assert result["outcomes"]["alternative"]["conflict_episodes"] == 0
            assert result["outcomes"]["turning_vehicle_delay_s"] > 0
            delays[intervention] = result["outcomes"]["turning_vehicle_delay_s"]
        assert delays["protected_phase"] > delays["layout"]
