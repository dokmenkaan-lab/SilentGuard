# SilentGuard — Test & Verification Results

## Automated Test Suite (`pytest`)
- **Command**: `.\.venv\Scripts\python.exe -m pytest -v tests/unit tests/integration tests/e2e`
- **Timestamp**: `2026-12-13T16:28:12+03:00`
- **Exit Code**: `0`
- **Result**: **9 passed, 0 failed** in `48.27s`

| Suite | Test | Status | Verified Coverage |
| --- | --- | --- | --- |
| Unit | `test_closed_loop_ack_help_receipt_safe_and_idempotency` | PASSED | State transitions, deduplication, idempotent ack/receipt, caregiver receipt != safety |
| Unit | `test_timeout_escalation_and_restart_persistence` | PASSED | Overdue deadline escalation, SQLite restart persistence |
| Unit | `test_multiple_supporters_and_supporter_non_response` | PASSED | Multi-supporter receipts (`supporter_receipts`), non-response never marks safe |
| Unit | `test_notification_ledger_and_ssrf_protection` | PASSED | `notifications` lifecycle (`queued/delivered/failed/acknowledged`), SSRF private-IP blocking |
| Unit | `test_database_error_propagates_cleanly` | PASSED | SQLite error propagation without silent false success |
| Integration | `test_auth_rejects_blank_and_enforces_rbac` | PASSED | Constant-time auth, blank tokens (`401`), WS close (`1008`), RBAC (`403`) |
| Integration | `test_invalid_uploads_rejected` | PASSED | HTML masquerading as WAV rejected (`400`), path traversal rejected (`400`) |
| Integration | `test_real_audio_and_wesad_inference_and_health` | PASSED | Real YAMNet + custom head, WESAD RF isolation, `auto_notify_family`, offline WS `failed` ledger |
| E2E (Playwright) | `test_two_session_closed_loop_and_accessibility` | PASSED | Two-session WS loop, Center ↔ Family live feed, High Contrast, Offline banner, mobile (`390x844`) |
