"""Closed-loop emergency state machine with timeout, deduplication, and idempotency."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from backend.app.storage.db import Database, utc_now_iso

VALID_STATES = {
    "possible_alarm",
    "uncertain_warning",
    "awaiting_response",
    "acknowledged",
    "help_requested",
    "response_overdue",
    "supporter_notified",
    "supporter_receipt_confirmed",
    "user_reported_safe",
    "resolved",
}

ACTIVE_NON_RESOLVED = VALID_STATES - {"user_reported_safe", "resolved"}


class InvalidTransitionError(ValueError):
    """Raised when an event transition violates the closed-loop state machine."""


class EventEngine:
    """Manages closed-loop emergency events, escalation deadlines, and idempotent actions."""

    def __init__(self, db: Database, default_timeout_sec: int = 20, cooldown_sec: int = 10) -> None:
        self.db = db
        self.default_timeout_sec = default_timeout_sec
        self.cooldown_sec = cooldown_sec

    def create_or_dedup_event(
        self,
        audio_result: dict,
        actor_role: str = "system",
        location: dict | None = None,
    ) -> tuple[dict, bool]:
        """Create a new emergency event or deduplicate against a recent active event."""
        now_dt = datetime.now(timezone.utc)
        active = self.db.get_active_events()
        for ev in active:
            created_dt = datetime.fromisoformat(ev["created_at"])
            if (now_dt - created_dt).total_seconds() < self.cooldown_sec:
                return ev, True  # Deduplicated!

        prefs = self.db.get_preferences()
        timeout_sec = int(prefs.get("response_timeout_sec") or self.default_timeout_sec)
        deadline_dt = now_dt + timedelta(seconds=timeout_sec)

        decision = audio_result["decision"]
        loc = location or {}
        ev_id = f"evt_{uuid.uuid4().hex[:10]}"

        event_payload = {
            "id": ev_id,
            "created_at": now_dt.isoformat(),
            "updated_at": now_dt.isoformat(),
            "deadline_at": deadline_dt.isoformat(),
            "state": "awaiting_response",
            "severity": decision["alert_severity"],
            "audio_class": decision["final_class"],
            "audio_rationale": decision["rationale"],
            "audio_scores": {
                "baseline": audio_result["baseline"]["scores"],
                "custom_head": audio_result["custom_head"]["probabilities"],
            },
            "location_source": loc.get("source", "unavailable"),
            "location_lat": loc.get("lat"),
            "location_lon": loc.get("lon"),
            "location_accuracy_m": loc.get("accuracy_m"),
            "location_timestamp": loc.get("timestamp"),
        }
        created = self.db.insert_event(
            event_payload,
            initial_note=f"Detected {decision['final_class']} ({decision['status']}); awaiting user response ({timeout_sec}s timeout).",
            actor_role=actor_role,
        )
        return created, False

    def acknowledge(self, event_id: str, actor_role: str = "user") -> dict:
        ev = self._must_get(event_id)
        if ev["state"] == "acknowledged":
            return ev  # Idempotent
        if ev["state"] in ("user_reported_safe", "resolved"):
            raise InvalidTransitionError(f"Cannot acknowledge event in state '{ev['state']}'.")
        return self.db.update_event_state(
            event_id,
            from_state=ev["state"],
            to_state="acknowledged",
            actor_role=actor_role,
            note="User acknowledged accessible alert.",
        )

    def request_help(self, event_id: str, actor_role: str = "user") -> dict:
        ev = self._must_get(event_id)
        if ev["state"] in ("help_requested", "supporter_notified", "supporter_receipt_confirmed"):
            return ev  # Idempotent
        if ev["state"] in ("user_reported_safe", "resolved"):
            raise InvalidTransitionError(f"Cannot request help in state '{ev['state']}'.")
        ev_help = self.db.update_event_state(
            event_id,
            from_state=ev["state"],
            to_state="help_requested",
            actor_role=actor_role,
            note="User explicitly requested supporter help.",
        )
        return self.db.update_event_state(
            event_id,
            from_state="help_requested",
            to_state="supporter_notified",
            actor_role="system",
            note="Supporter notified immediately due to help request.",
            extra_fields={"supporter_notified_at": utc_now_iso()},
        )

    def confirm_supporter_receipt(self, event_id: str, actor_role: str = "caregiver", supporter_name: str = "Trusted Supporter") -> dict:
        ev = self._must_get(event_id)
        if ev["state"] in ("user_reported_safe", "resolved"):
            raise InvalidTransitionError(f"Event already '{ev['state']}'.")
        if ev["state"] not in ("supporter_notified", "response_overdue", "help_requested", "supporter_receipt_confirmed"):
            raise InvalidTransitionError(f"Supporter cannot confirm receipt from state '{ev['state']}'.")
        self.db.add_supporter_receipt(event_id, supporter_name=supporter_name, actor_role=actor_role)
        self.db.acknowledge_notifications_for_event(event_id)
        if ev["state"] == "supporter_receipt_confirmed":
            # Concurrent/multiple supporter response: record receipt & return updated event
            updated = self.db.get_event(event_id)
            updated["supporter_receipts"] = self.db.list_supporter_receipts(event_id)
            return updated
        updated = self.db.update_event_state(
            event_id,
            from_state=ev["state"],
            to_state="supporter_receipt_confirmed",
            actor_role=actor_role,
            note=f"Trusted supporter ({supporter_name}) confirmed receipt of alert (receipt is NOT user safety).",
            extra_fields={"supporter_receipt_at": utc_now_iso()},
        )
        updated["supporter_receipts"] = self.db.list_supporter_receipts(event_id)
        return updated

    def report_safe(self, event_id: str, actor_role: str = "user") -> dict:
        ev = self._must_get(event_id)
        if ev["state"] == "user_reported_safe":
            return ev  # Idempotent
        if ev["state"] == "resolved":
            raise InvalidTransitionError("Event is already resolved.")
        now = utc_now_iso()
        return self.db.update_event_state(
            event_id,
            from_state=ev["state"],
            to_state="user_reported_safe",
            actor_role=actor_role,
            note="User explicitly reported they are safe.",
            extra_fields={"user_safe_at": now},
        )

    def resolve_event(self, event_id: str, actor_role: str) -> dict:
        ev = self._must_get(event_id)
        if ev["state"] == "resolved":
            return ev
        return self.db.update_event_state(
            event_id,
            from_state=ev["state"],
            to_state="resolved",
            actor_role=actor_role,
            note="Event archived/resolved.",
            extra_fields={"resolved_at": utc_now_iso()},
        )

    def check_overdue_events(self) -> list[dict]:
        """Escalate any awaiting_response events whose deadline has passed."""
        now_dt = datetime.now(timezone.utc)
        escalated = []
        for ev in self.db.get_active_events():
            if ev["state"] != "awaiting_response" or not ev.get("deadline_at"):
                continue
            deadline_dt = datetime.fromisoformat(ev["deadline_at"])
            if now_dt >= deadline_dt:
                ev_od = self.db.update_event_state(
                    ev["id"],
                    from_state="awaiting_response",
                    to_state="response_overdue",
                    actor_role="system",
                    note="User response timeout expired; escalating to supporter.",
                )
                ev_notified = self.db.update_event_state(
                    ev["id"],
                    from_state="response_overdue",
                    to_state="supporter_notified",
                    actor_role="system",
                    note="Supporter notified after response overdue.",
                    extra_fields={"supporter_notified_at": utc_now_iso()},
                )
                escalated.append(ev_notified)
        return escalated

    def _must_get(self, event_id: str) -> dict:
        ev = self.db.get_event(event_id)
        if not ev:
            raise KeyError(f"Event '{event_id}' not found.")
        return ev
