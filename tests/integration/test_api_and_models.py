"""Integration tests for FastAPI endpoints, RBAC, upload validation, and real ML inference."""
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from backend.app.core.config import Settings
from backend.app.main import create_app

REPO_ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture()
def client(tmp_path):
    cfg = Settings(
        db_path=tmp_path / "integration.db",
        cache_dir=REPO_ROOT.parent / "silentguard_cache",
        models_dir=REPO_ROOT / "models",
        demo_data_dir=REPO_ROOT / "demo_data",
        evidence_dir=REPO_ROOT / "evidence",
        frontend_dir=REPO_ROOT / "frontend",
        response_timeout_sec=20,
        alert_cooldown_sec=0,
    )
    app = create_app(cfg)
    with TestClient(app) as tc:
        yield tc


def test_auth_rejects_blank_and_enforces_rbac(client):
    # Blank / missing tokens rejected
    assert client.get("/api/events").status_code == 401
    assert client.get("/api/events", headers={"Authorization": "Bearer   "}).status_code == 401
    assert client.get("/api/events", headers={"Authorization": "Bearer wrong-token"}).status_code == 401

    # WebSocket rejects invalid token
    with pytest.raises(Exception):
        with client.websocket_connect("/ws?token="):
            pass

    # User vs Caregiver RBAC
    user_hdr = {"Authorization": "Bearer sg-user-demo-token"}
    cg_hdr = {"Authorization": "Bearer sg-caregiver-demo-token"}

    r = client.post("/api/audio/analyze-demo", json={"clip_name": "demo_fire_bell_cc0.wav", "trigger_workflow": True}, headers=user_hdr)
    assert r.status_code == 200
    ev_id = r.json()["event"]["id"]

    # Caregiver cannot ack user alert
    assert client.post(f"/api/events/{ev_id}/ack", headers=cg_hdr).status_code == 403
    # User cannot confirm caregiver receipt
    assert client.post(f"/api/events/{ev_id}/caregiver-receipt", headers=user_hdr).status_code == 403


def test_invalid_uploads_rejected(client):
    user_hdr = {"Authorization": "Bearer sg-user-demo-token"}
    # HTML masquerading as WAV
    r = client.post(
        "/api/audio/analyze",
        files={"file": ("fake.wav", b"<html><body>Not audio</body></html>", "audio/wav")},
        headers=user_hdr,
    )
    assert r.status_code == 400
    assert "masquerading" in r.json()["detail"].lower()

    # Path traversal in demo clip name
    r2 = client.post("/api/audio/analyze-demo", json={"clip_name": "../secret.wav"}, headers=user_hdr)
    assert r2.status_code == 400

    # Demo audio stream endpoint serves WAV and blocks traversal
    r3 = client.get("/api/demo/audio/demo_fire_bell_cc0.wav")
    assert r3.status_code == 200
    assert r3.headers["content-type"].startswith("audio/wav")
    assert len(r3.content) > 1000
    assert client.get("/api/demo/audio/not_real.wav").status_code == 404


def test_real_audio_and_wesad_inference_and_health(client):
    user_hdr = {"Authorization": "Bearer sg-user-demo-token"}

    h0 = client.get("/health").json()
    assert h0["audio"]["custom_model_loaded"] is True
    assert h0["biometrics"]["loaded"] is True
    before_audio_cnt = h0["audio"]["inference_executed_count"]
    before_bio_cnt = h0["biometrics"]["inference_executed_count"]

    # Negative cases: silence, siren, clock alarm must NOT trigger building fire alert
    for clip in ("demo_silence.wav", "demo_siren_cc0.wav", "demo_clock_alarm_cc0.wav"):
        res = client.post("/api/audio/analyze-demo", json={"clip_name": clip, "trigger_workflow": True}, headers=user_hdr)
        assert res.status_code == 200
        data = res.json()
        assert data["analysis"]["decision"]["should_trigger_alert"] is False
        assert data["event"] is None

    # Positive cases: fire bell & NFPA Temporal-3 fire alarm MUST trigger
    for clip in ("demo_fire_bell_cc0.wav", "demo_fire_alarm_nfpa.wav"):
        res = client.post("/api/audio/analyze-demo", json={"clip_name": clip, "trigger_workflow": True}, headers=user_hdr)
        assert res.status_code == 200
        data = res.json()
        assert data["analysis"]["decision"]["should_trigger_alert"] is True
        assert data["event"] is not None

    # WESAD replay inference
    w_res = client.get("/api/wearable/replay/S2/0", headers=user_hdr)
    assert w_res.status_code == 200
    w_data = w_res.json()
    assert w_data["prediction"]["model_loaded"] is True
    assert w_data["prediction"]["model_id"] == "wesad_rf_19feat_v1"
    assert 0.0 <= w_data["prediction"]["stress_probability"] <= 1.0

    # Verify /health reflects executed inferences
    h1 = client.get("/health").json()
    assert h1["audio"]["inference_executed_count"] >= before_audio_cnt + 5
    assert h1["biometrics"]["inference_executed_count"] >= before_bio_cnt + 1

    # Family packet send + caregiver receipt + RBAC check
    cg_hdr = {"Authorization": "Bearer sg-caregiver-demo-token"}
    pkt_res = client.post(
        "/api/family/send-packet",
        json={"recipient_label": "Mother", "note": "In room 204", "wearable_snapshot": w_data},
        headers=user_hdr,
    )
    assert pkt_res.status_code == 200
    pkt_id = pkt_res.json()["packet"]["id"]
    assert pkt_res.json()["packet"]["packet"]["wearable_replay_context"]["subject_id"] == "S2"

    # User cannot confirm family packet receipt
    assert client.post(f"/api/family/packets/{pkt_id}/receipt", headers=user_hdr).status_code == 403
    # Caregiver confirms receipt
    rcpt_res = client.post(f"/api/family/packets/{pkt_id}/receipt", headers=cg_hdr)
    assert rcpt_res.status_code == 200
    assert rcpt_res.json()["packet"]["delivery_status"] == "receipt_confirmed"

    # Continuous listening upload with auto_notify_family=true and consent GPS location
    fire_wav = (REPO_ROOT / "demo_data" / "audio" / "demo_fire_bell_cc0.wav").read_bytes()
    loc_payload = '{"source":"browser_gps","lat":41.0082,"lon":28.9784,"accuracy_m":12,"timestamp":"2026-12-13T13:40:00Z"}'
    auto_res = client.post(
        "/api/audio/analyze",
        files={"file": ("mic_capture.wav", fire_wav, "audio/wav")},
        data={"trigger_workflow": "true", "auto_notify_family": "true", "source_mode": "live_microphone", "location_json": loc_payload},
        headers=user_hdr,
    )
    assert auto_res.status_code == 200
    assert auto_res.json()["family_notified"] is True
    assert auto_res.json()["event"]["location_lat"] == 41.0082
    pkts = client.get("/api/family/packets", headers=cg_hdr).json()["packets"]
    auto_pkts = [p for p in pkts if "AUTO-ALERT" in p["note"]]
    assert auto_pkts and auto_pkts[0]["packet"]["location"]["lon"] == 28.9784

    # Notification ledger honestly records failed in_app_ws when no caregiver WS is connected
    ev_id2 = auto_res.json()["event"]["id"]
    client.post(f"/api/events/{ev_id2}/help", headers=user_hdr)
    notifs = client.get("/api/notifications", headers=user_hdr).json()["notifications"]
    assert any(n["event_id"] == ev_id2 and n["status"] == "failed" for n in notifs)

    # Biometric WESAD replay never creates an emergency event on its own
    before_events = len(client.get("/api/events", headers=user_hdr).json()["events"])
    for idx in range(5):
        client.get(f"/api/wearable/replay/S2/{idx}", headers=user_hdr)
    after_events = len(client.get("/api/events", headers=user_hdr).json()["events"])
    assert after_events == before_events
