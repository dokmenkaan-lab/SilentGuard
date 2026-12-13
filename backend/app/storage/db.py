"""SQLite persistence for emergency events, state transitions, and user preferences."""
from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from pathlib import Path


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class Database:
    """Thread-safe SQLite wrapper for SilentGuard."""

    def __init__(self, db_path: Path) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    deadline_at TEXT,
                    state TEXT NOT NULL,
                    severity TEXT NOT NULL,
                    audio_class TEXT NOT NULL,
                    audio_rationale TEXT NOT NULL,
                    audio_scores_json TEXT NOT NULL,
                    location_source TEXT NOT NULL DEFAULT 'unavailable',
                    location_lat REAL,
                    location_lon REAL,
                    location_accuracy_m REAL,
                    location_timestamp TEXT,
                    supporter_notified_at TEXT,
                    supporter_receipt_at TEXT,
                    user_safe_at TEXT,
                    resolved_at TEXT
                );

                CREATE TABLE IF NOT EXISTS event_transitions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL,
                    from_state TEXT,
                    to_state TEXT NOT NULL,
                    actor_role TEXT NOT NULL,
                    note TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    FOREIGN KEY(event_id) REFERENCES events(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS preferences (
                    id INTEGER PRIMARY KEY CHECK (id = 1),
                    visual_alert INTEGER NOT NULL DEFAULT 1,
                    vibration_alert INTEGER NOT NULL DEFAULT 1,
                    audio_chime INTEGER NOT NULL DEFAULT 0,
                    large_text INTEGER NOT NULL DEFAULT 1,
                    reduced_motion INTEGER NOT NULL DEFAULT 1,
                    response_timeout_sec INTEGER NOT NULL DEFAULT 20,
                    supporter_name TEXT NOT NULL DEFAULT 'Trusted Supporter',
                    support_plan TEXT NOT NULL DEFAULT 'Check visual prompt; if no response in 20s, notify supporter and verify safety.',
                    gps_consent INTEGER NOT NULL DEFAULT 0,
                    family_webhook_url TEXT NOT NULL DEFAULT '',
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS family_packets (
                    id TEXT PRIMARY KEY,
                    created_at TEXT NOT NULL,
                    sender_role TEXT NOT NULL,
                    recipient_label TEXT NOT NULL,
                    note TEXT NOT NULL DEFAULT '',
                    packet_json TEXT NOT NULL,
                    delivery_channel TEXT NOT NULL,
                    delivery_status TEXT NOT NULL,
                    receipt_at TEXT,
                    receipt_role TEXT
                );

                CREATE TABLE IF NOT EXISTS hearing_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    source_mode TEXT NOT NULL,
                    final_class TEXT NOT NULL,
                    status TEXT NOT NULL,
                    top_sounds_json TEXT NOT NULL,
                    rms REAL NOT NULL,
                    should_trigger_alert INTEGER NOT NULL DEFAULT 0
                );

                CREATE TABLE IF NOT EXISTS center_messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    created_at TEXT NOT NULL,
                    sender_role TEXT NOT NULL,
                    message TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS notifications (
                    id TEXT PRIMARY KEY,
                    event_id TEXT,
                    channel TEXT NOT NULL,
                    recipient TEXT NOT NULL,
                    status TEXT NOT NULL,
                    attempts INTEGER NOT NULL DEFAULT 0,
                    last_error TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS supporter_receipts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event_id TEXT NOT NULL,
                    supporter_name TEXT NOT NULL,
                    actor_role TEXT NOT NULL,
                    confirmed_at TEXT NOT NULL,
                    FOREIGN KEY(event_id) REFERENCES events(id) ON DELETE CASCADE
                );
                """
            )
            cur = conn.execute("SELECT COUNT(*) FROM preferences WHERE id = 1")
            if cur.fetchone()[0] == 0:
                conn.execute(
                    "INSERT INTO preferences (id, updated_at) VALUES (1, ?)",
                    (utc_now_iso(),),
                )
            cols = {r[1] for r in conn.execute("PRAGMA table_info(preferences)").fetchall()}
            if "family_webhook_url" not in cols:
                conn.execute("ALTER TABLE preferences ADD COLUMN family_webhook_url TEXT NOT NULL DEFAULT ''")

    def get_preferences(self) -> dict:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM preferences WHERE id = 1").fetchone()
            d = dict(row)
            for k in ("visual_alert", "vibration_alert", "audio_chime", "large_text", "reduced_motion", "gps_consent"):
                d[k] = bool(d[k])
            return d

    def update_preferences(self, updates: dict) -> dict:
        allowed = {
            "visual_alert",
            "vibration_alert",
            "audio_chime",
            "large_text",
            "reduced_motion",
            "response_timeout_sec",
            "supporter_name",
            "support_plan",
            "gps_consent",
            "family_webhook_url",
        }
        filtered = {k: v for k, v in updates.items() if k in allowed}
        if not filtered:
            return self.get_preferences()
        for k in ("visual_alert", "vibration_alert", "audio_chime", "large_text", "reduced_motion", "gps_consent"):
            if k in filtered:
                filtered[k] = 1 if filtered[k] else 0
        filtered["updated_at"] = utc_now_iso()
        cols = ", ".join(f"{k} = ?" for k in filtered)
        vals = list(filtered.values())
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE preferences SET {cols} WHERE id = 1", vals)
        return self.get_preferences()

    def insert_event(self, event: dict, initial_note: str, actor_role: str) -> dict:
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO events (
                    id, created_at, updated_at, deadline_at, state, severity,
                    audio_class, audio_rationale, audio_scores_json,
                    location_source, location_lat, location_lon, location_accuracy_m, location_timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event["id"],
                    event["created_at"],
                    event["updated_at"],
                    event.get("deadline_at"),
                    event["state"],
                    event["severity"],
                    event["audio_class"],
                    event["audio_rationale"],
                    json.dumps(event["audio_scores"]),
                    event.get("location_source", "unavailable"),
                    event.get("location_lat"),
                    event.get("location_lon"),
                    event.get("location_accuracy_m"),
                    event.get("location_timestamp"),
                ),
            )
            conn.execute(
                """
                INSERT INTO event_transitions (event_id, from_state, to_state, actor_role, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (event["id"], None, event["state"], actor_role, initial_note, event["created_at"]),
            )
        return self.get_event(event["id"])

    def update_event_state(
        self,
        event_id: str,
        from_state: str,
        to_state: str,
        actor_role: str,
        note: str,
        extra_fields: dict | None = None,
    ) -> dict:
        now = utc_now_iso()
        fields = {"state": to_state, "updated_at": now}
        if extra_fields:
            fields.update(extra_fields)
        cols = ", ".join(f"{k} = ?" for k in fields)
        vals = list(fields.values()) + [event_id]
        with self._lock, self._connect() as conn:
            conn.execute(f"UPDATE events SET {cols} WHERE id = ?", vals)
            conn.execute(
                """
                INSERT INTO event_transitions (event_id, from_state, to_state, actor_role, note, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (event_id, from_state, to_state, actor_role, note, now),
            )
        return self.get_event(event_id)

    def _hydrate(self, row: sqlite3.Row, transitions: list[sqlite3.Row]) -> dict:
        d = dict(row)
        d["audio_scores"] = json.loads(d.pop("audio_scores_json"))
        d["transitions"] = [dict(t) for t in transitions]
        return d

    def get_event(self, event_id: str) -> dict | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
            if not row:
                return None
            tr = conn.execute(
                "SELECT * FROM event_transitions WHERE event_id = ? ORDER BY id ASC",
                (event_id,),
            ).fetchall()
            return self._hydrate(row, tr)

    def list_events(self, limit: int = 50) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            out = []
            for r in rows:
                tr = conn.execute(
                    "SELECT * FROM event_transitions WHERE event_id = ? ORDER BY id ASC",
                    (r["id"],),
                ).fetchall()
                out.append(self._hydrate(r, tr))
            return out

    def get_active_events(self) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM events WHERE state NOT IN ('resolved', 'user_reported_safe') ORDER BY created_at DESC"
            ).fetchall()
            out = []
            for r in rows:
                tr = conn.execute(
                    "SELECT * FROM event_transitions WHERE event_id = ? ORDER BY id ASC",
                    (r["id"],),
                ).fetchall()
                out.append(self._hydrate(r, tr))
            return out

    def clear_events(self) -> int:
        with self._lock, self._connect() as conn:
            cur = conn.execute("SELECT COUNT(*) FROM events")
            count = int(cur.fetchone()[0])
            conn.execute("DELETE FROM event_transitions")
            conn.execute("DELETE FROM events")
            conn.execute("DELETE FROM family_packets")
            return count

    def insert_family_packet(
        self,
        packet_id: str,
        sender_role: str,
        recipient_label: str,
        note: str,
        packet_data: dict,
        delivery_channel: str,
        delivery_status: str,
    ) -> dict:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO family_packets (
                    id, created_at, sender_role, recipient_label, note,
                    packet_json, delivery_channel, delivery_status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    packet_id,
                    now,
                    sender_role,
                    recipient_label,
                    note,
                    json.dumps(packet_data),
                    delivery_channel,
                    delivery_status,
                ),
            )
        return self.get_family_packet(packet_id)

    def get_family_packet(self, packet_id: str) -> dict | None:
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM family_packets WHERE id = ?", (packet_id,)).fetchone()
            if not row:
                return None
            d = dict(row)
            d["packet"] = json.loads(d.pop("packet_json"))
            return d

    def list_family_packets(self, limit: int = 30) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM family_packets ORDER BY created_at DESC LIMIT ?",
                (limit,),
            ).fetchall()
            out = []
            for row in rows:
                d = dict(row)
                d["packet"] = json.loads(d.pop("packet_json"))
                out.append(d)
            return out

    def confirm_family_packet_receipt(self, packet_id: str, actor_role: str) -> dict | None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            row = conn.execute("SELECT * FROM family_packets WHERE id = ?", (packet_id,)).fetchone()
            if not row:
                return None
            if row["receipt_at"]:
                return self.get_family_packet(packet_id)
            conn.execute(
                "UPDATE family_packets SET delivery_status = ?, receipt_at = ?, receipt_role = ? WHERE id = ?",
                ("receipt_confirmed", now, actor_role, packet_id),
            )
        return self.get_family_packet(packet_id)

    def insert_hearing_log(
        self,
        source_mode: str,
        final_class: str,
        status: str,
        top_sounds: list[dict],
        rms: float,
        should_trigger_alert: bool,
    ) -> dict:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO hearing_logs (
                    created_at, source_mode, final_class, status, top_sounds_json, rms, should_trigger_alert
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (now, source_mode, final_class, status, json.dumps(top_sounds), rms, 1 if should_trigger_alert else 0),
            )
            row = conn.execute("SELECT * FROM hearing_logs WHERE id = ?", (cur.lastrowid,)).fetchone()
        d = dict(row)
        d["top_sounds"] = json.loads(d.pop("top_sounds_json"))
        d["should_trigger_alert"] = bool(d["should_trigger_alert"])
        return d

    def list_hearing_logs(self, limit: int = 20) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM hearing_logs ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for row in rows:
            d = dict(row)
            d["top_sounds"] = json.loads(d.pop("top_sounds_json"))
            d["should_trigger_alert"] = bool(d["should_trigger_alert"])
            out.append(d)
        return out

    def insert_center_message(self, sender_role: str, message: str) -> dict:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                "INSERT INTO center_messages (created_at, sender_role, message) VALUES (?, ?, ?)",
                (now, sender_role, message),
            )
            row = conn.execute("SELECT * FROM center_messages WHERE id = ?", (cur.lastrowid,)).fetchone()
        return dict(row)

    def list_center_messages(self, limit: int = 20) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM center_messages ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def clear_hearing_logs(self) -> int:
        with self._lock, self._connect() as conn:
            cnt = int(conn.execute("SELECT COUNT(*) FROM hearing_logs").fetchone()[0])
            conn.execute("DELETE FROM hearing_logs")
            return cnt

    def create_notification(self, notif_id: str, event_id: str | None, channel: str, recipient: str, status: str = "queued") -> dict:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO notifications (id, event_id, channel, recipient, status, attempts, last_error, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, 0, '', ?, ?)
                """,
                (notif_id, event_id, channel, recipient, status, now, now),
            )
            row = conn.execute("SELECT * FROM notifications WHERE id = ?", (notif_id,)).fetchone()
        return dict(row)

    def update_notification_status(self, notif_id: str, status: str, attempts: int | None = None, last_error: str = "") -> dict | None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            if attempts is not None:
                conn.execute(
                    "UPDATE notifications SET status = ?, attempts = ?, last_error = ?, updated_at = ? WHERE id = ?",
                    (status, attempts, last_error[:300], now, notif_id),
                )
            else:
                conn.execute(
                    "UPDATE notifications SET status = ?, last_error = ?, updated_at = ? WHERE id = ?",
                    (status, last_error[:300], now, notif_id),
                )
            row = conn.execute("SELECT * FROM notifications WHERE id = ?", (notif_id,)).fetchone()
        return dict(row) if row else None

    def list_notifications(self, limit: int = 40) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute("SELECT * FROM notifications ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]

    def acknowledge_notifications_for_event(self, event_id: str) -> None:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE notifications SET status = 'acknowledged', updated_at = ? WHERE event_id = ? AND status IN ('queued', 'sent', 'delivered')",
                (now, event_id),
            )

    def add_supporter_receipt(self, event_id: str, supporter_name: str, actor_role: str) -> list[dict]:
        now = utc_now_iso()
        with self._lock, self._connect() as conn:
            conn.execute(
                "INSERT INTO supporter_receipts (event_id, supporter_name, actor_role, confirmed_at) VALUES (?, ?, ?, ?)",
                (event_id, supporter_name[:100], actor_role, now),
            )
            rows = conn.execute(
                "SELECT * FROM supporter_receipts WHERE event_id = ? ORDER BY id ASC",
                (event_id,),
            ).fetchall()
        return [dict(r) for r in rows]

    def list_supporter_receipts(self, event_id: str) -> list[dict]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM supporter_receipts WHERE event_id = ? ORDER BY id ASC",
                (event_id,),
            ).fetchall()
        return [dict(r) for r in rows]
