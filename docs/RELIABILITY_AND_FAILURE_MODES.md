# SilentGuard — Reliability, Offline Resilience & Failure Modes

## 1. Closed-Loop State Semantics
Every state is strictly separated:
- `awaiting_response` → `acknowledged` / `help_requested` / `response_overdue` → `supporter_notified` → `supporter_receipt_confirmed` → `user_reported_safe` → `resolved`.
- **Notification sent (`sent`)** means an external HTTP webhook accepted the payload (`2xx`); it does NOT mean a human read it.
- **Notification delivered (`delivered`)** is recorded ONLY when an active authenticated Caregiver WebSocket connection is online to receive the broadcast.
- **Notification acknowledged (`acknowledged`)** is recorded ONLY when a supporter explicitly clicks **Confirm Supporter Receipt**.
- **Supporter receipt is NOT user safety.** Silence or expired timeouts NEVER auto-mark a user safe.

## 2. Offline & Connectivity Resilience
- **Frontend Detection:** Listens to browser `offline`/`online` events and WebSocket `onclose`. Displays an explicit `#connectivity-banner` warning that emergency notifications cannot be delivered while offline.
- **Bounded Reconnect:** WebSocket reconnects with exponential backoff (`1s`, `2s`, `4s`, `8s`, capped at `15s`); stops on manual disconnect.
- **Pending Action Queue:** User actions (`Acknowledge`, `Help`, `Safe`) triggered while offline are queued in-memory and flushed idempotently upon reconnection.
- **Webhook Retries:** `send_webhook_notification` retries transient `5xx`/network errors up to `max_attempts=3` with linear backoff; `4xx` errors fail immediately without infinite loops.

## 3. Platform Background Execution Limitations
- Web browsers throttle or suspend `ScriptProcessorNode` / `AudioContext` when a tab is backgrounded or on mobile lock screens. Continuous microphone monitoring requires the browser tab to remain active with granted microphone permission.
- Server-side timeout escalation (`_timeout_watcher`) runs inside the FastAPI `lifespan` task and restores pending SQLite deadlines across restarts.
