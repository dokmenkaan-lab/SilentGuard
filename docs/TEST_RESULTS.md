# SilentGuard — Test & Verification Results

## Automated Test Suite (`pytest`)
- **Command**: `.\.venv\Scripts\python.exe -m pytest -v tests/unit tests/integration tests/e2e`
- **Timestamp**: `2026-12-13T14:12:29+03:00`
- **Exit Code**: `0`
- **Result**: **6 passed, 0 failed** in `23.28s`

| Suite | Test | Status | Verified Coverage |
| --- | --- | --- | --- |
| Unit | `test_closed_loop_ack_help_receipt_safe_and_idempotency` | PASSED | State transitions, deduplication, idempotent ack/receipt, caregiver receipt != safety |
| Unit | `test_timeout_escalation_and_restart_persistence` | PASSED | Overdue deadline escalation (`response_overdue` -> `supporter_notified`), SQLite restart persistence |
| Integration | `test_auth_rejects_blank_and_enforces_rbac` | PASSED | Blank/invalid tokens rejected (`401`), WS rejected, RBAC (`403`) |
| Integration | `test_invalid_uploads_rejected` | PASSED | HTML masquerading as WAV rejected (`400`), path traversal rejected (`400`) |
| Integration | `test_real_audio_and_wesad_inference_and_health` | PASSED | Real YAMNet + custom head on silence/siren/clock/fire-bell/NFPA, WESAD RF replay, `/health` counters |
| E2E (Playwright) | `test_two_session_closed_loop_and_accessibility` | PASSED | Two independent browser sessions, WebSocket live sync, Audio/Wearable/Research tabs, mobile (`390x844`) zero overflow |

## Captured Screenshots (`evidence/screenshots/`)
- `landing_desktop.png`
- `caregiver_dashboard.png`
- `audio_lab.png`
- `wearable_lab.png`
- `research_metrics.png`
- `user_alert_mobile.png`
