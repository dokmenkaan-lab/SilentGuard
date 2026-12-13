"""Unit tests for SilentGuard closed-loop state machine and SQLite persistence."""
from datetime import datetime, timedelta, timezone
import pytest

from backend.app.decision.state_machine import EventEngine, InvalidTransitionError
from backend.app.storage.db import Database


def _sample_audio_result(final_class="building_fire_alarm", status="possible_alarm"):
    return {
        "baseline": {"scores": {"building_fire_alarm": 0.7, "emergency_siren": 0.05, "generic_alarm_beep": 0.1, "environmental_other": 0.15}},
        "custom_head": {"probabilities": {"building_fire_alarm": 0.85}},
        "decision": {
            "final_class": final_class,
            "status": status,
            "should_trigger_alert": True,
            "alert_severity": "high",
            "rationale": "Test acoustic alarm.",
        },
    }


def test_closed_loop_ack_help_receipt_safe_and_idempotency(tmp_path):
    db = Database(tmp_path / "unit.db")
    engine = EventEngine(db, default_timeout_sec=20, cooldown_sec=10)

    ev, dedup = engine.create_or_dedup_event(_sample_audio_result())
    assert not dedup
    assert ev["state"] == "awaiting_response"

    # Deduplication within cooldown
    ev2, dedup2 = engine.create_or_dedup_event(_sample_audio_result())
    assert dedup2
    assert ev2["id"] == ev["id"]

    # Ack + idempotent ack
    ev_ack = engine.acknowledge(ev["id"], actor_role="user")
    assert ev_ack["state"] == "acknowledged"
    assert engine.acknowledge(ev["id"], actor_role="user")["state"] == "acknowledged"

    # Help -> supporter_notified
    ev_help = engine.request_help(ev["id"], actor_role="user")
    assert ev_help["state"] == "supporter_notified"
    assert ev_help["supporter_notified_at"] is not None

    # Caregiver receipt (receipt is NOT user safety!)
    ev_rcpt = engine.confirm_supporter_receipt(ev["id"], actor_role="caregiver")
    assert ev_rcpt["state"] == "supporter_receipt_confirmed"
    assert ev_rcpt["user_safe_at"] is None

    # Explicit user safety self-report
    ev_safe = engine.report_safe(ev["id"], actor_role="user")
    assert ev_safe["state"] == "user_reported_safe"
    assert ev_safe["user_safe_at"] is not None

    # Cannot ack after safe
    with pytest.raises(InvalidTransitionError):
        engine.acknowledge(ev["id"], actor_role="user")


def test_timeout_escalation_and_restart_persistence(tmp_path):
    db_file = tmp_path / "persist.db"
    db1 = Database(db_file)
    engine1 = EventEngine(db1, default_timeout_sec=1, cooldown_sec=0)
    ev, _ = engine1.create_or_dedup_event(_sample_audio_result())

    # Force deadline into the past to test deterministic escalation
    past = (datetime.now(timezone.utc) - timedelta(seconds=5)).isoformat()
    with db1._connect() as conn:
        conn.execute("UPDATE events SET deadline_at = ? WHERE id = ?", (past, ev["id"]))

    # Simulate backend restart with new Database + EventEngine instance
    db2 = Database(db_file)
    engine2 = EventEngine(db2, default_timeout_sec=20, cooldown_sec=10)
    escalated = engine2.check_overdue_events()
    assert len(escalated) == 1
    assert escalated[0]["id"] == ev["id"]
    assert escalated[0]["state"] == "supporter_notified"
    states = [t["to_state"] for t in escalated[0]["transitions"]]
    assert "response_overdue" in states
    assert "supporter_notified" in states


def test_multiple_supporters_and_supporter_non_response(tmp_path):
    db = Database(tmp_path / "multi.db")
    engine = EventEngine(db, default_timeout_sec=20, cooldown_sec=0)
    ev, _ = engine.create_or_dedup_event(_sample_audio_result())
    ev = engine.request_help(ev["id"], actor_role="user")
    assert ev["state"] == "supporter_notified"
    # Supporter non-response never auto-marks safe
    assert ev["user_safe_at"] is None

    # Multiple supporters confirm receipt concurrently/sequentially
    ev1 = engine.confirm_supporter_receipt(ev["id"], actor_role="caregiver", supporter_name="Mother")
    ev2 = engine.confirm_supporter_receipt(ev["id"], actor_role="caregiver", supporter_name="Father")
    assert len(ev2["supporter_receipts"]) == 2
    assert [r["supporter_name"] for r in ev2["supporter_receipts"]] == ["Mother", "Father"]
    assert ev2["user_safe_at"] is None


def test_notification_ledger_and_ssrf_protection(tmp_path):
    from backend.app.notifications.webhook import is_valid_webhook_url

    assert is_valid_webhook_url("https://ntfy.sh/test-topic") is True
    assert is_valid_webhook_url("http://ntfy.sh/test-topic") is False
    assert is_valid_webhook_url("https://127.0.0.1/hook") is False
    assert is_valid_webhook_url("https://localhost/hook") is False
    assert is_valid_webhook_url("https://192.168.1.10/hook") is False

    db = Database(tmp_path / "notif.db")
    n = db.create_notification("ntf_1", "evt_1", "in_app_ws", "Supporter", status="queued")
    assert n["status"] == "queued"
    n2 = db.update_notification_status("ntf_1", status="failed", attempts=1, last_error="Offline")
    assert n2["status"] == "failed"
    assert n2["attempts"] == 1
    db.acknowledge_notifications_for_event("evt_1")
    # Failed notification stays failed until re-sent; delivered/sent becomes acknowledged
    db.create_notification("ntf_2", "evt_1", "in_app_ws", "Supporter", status="delivered")
    db.acknowledge_notifications_for_event("evt_1")
    all_n = {x["id"]: x for x in db.list_notifications()}
    assert all_n["ntf_2"]["status"] == "acknowledged"
    assert all_n["ntf_1"]["status"] == "failed"


def test_database_error_propagates_cleanly(tmp_path):
    import sqlite3
    db = Database(tmp_path / "err.db")
    # Corrupt / missing table simulation
    with db._connect() as conn:
        conn.execute("DROP TABLE events")
    with pytest.raises(sqlite3.OperationalError):
        db.list_events()


def test_ascii_safe_cache_dir_for_turkish_paths(tmp_path):
    from backend.app.audio.yamnet_engine import resolve_ascii_safe_cache_dir
    turkish_dir = tmp_path / "Masaüstü_Türkçe_Öğe" / "tfhub"
    resolved = resolve_ascii_safe_cache_dir(str(turkish_dir))
    assert str(resolved).isascii()
    assert resolved.exists()
