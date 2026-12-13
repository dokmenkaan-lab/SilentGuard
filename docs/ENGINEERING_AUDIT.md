# SilentGuard — Comprehensive Engineering Audit

**Audit Date:** 2026-12-13  
**Repository:** `https://github.com/dokmenkaan-lab/SilentGuard`  
**Scope:** Full inspection of `backend/`, `frontend/`, `models/`, `demo_data/`, `scripts/`, `tests/`, and `docs/`.

---

## 1. Current Architecture & Existing Functionality
- **Backend (`backend/app/`)**: FastAPI application (`main.py`, `api/routes.py`) with SQLite persistence (`storage/db.py`), closed-loop state machine (`decision/state_machine.py`), authenticated WebSocket hub (`notifications/ws_hub.py`), optional HTTPS webhook dispatcher (`notifications/webhook.py`), token-based RBAC (`security/auth.py`), YAMNet + LogisticRegression audio analyzer (`audio/`), and WESAD Random Forest + replay adapter (`biometrics/`, `wearable/`).
- **Frontend (`frontend/`)**: Zero-build HTML5/CSS3/ES6 SPA with 7 active views (`Overview`, `Center`, `User Console`, `Family`, `Audio Lab`, `Wearable Lab`, `Research`, `History & Settings`), Web Audio 3s mic capture, Canvas charts, and WhatsApp/Telegram/Desktop Notification/JSON export.
- **Tests (`tests/`)**: 2 unit tests (`test_state_machine.py`), 3 integration tests (`test_api_and_models.py`), and 1 two-session Playwright E2E test (`test_browser_e2e.py`).

## 2. Critical Weaknesses Identified

### 2.1 AI Model Reliability (High Risk)
- **Scarcity of Genuine Positives:** Training/evaluation has only `n=3` independent original building fire/bell/buzzer recordings (`NFPA_Fire_Alarm.ogg`, `ALRMBell`, `ALRMBuzr`).
- **Unseen Temporal-3 Miss:** Custom Logistic Regression (`yamnet_emb2048_logreg_v1`) scored `0.6596` Macro F1 overall but missed all `5/5` held-out `NFPA_Fire_Alarm.ogg` segments because training positives were mechanical bells.
- **Missing Reliability Metrics:** No automated duplicate/near-duplicate audio audit, no probability calibration (Brier score / ECE), no false-alarms-per-hour stream test, no SNR/noise degradation sweep, and no CPU/RAM profiling in `evidence/audio_evaluation.json`.

### 2.2 Fail-Safe Emergency Handling & Notification Reliability (High Risk)
- **No Notification Delivery Ledger:** Webhook calls in `routes.py` and `main.py` are fire-and-forget; `main.py` swallows exceptions (`except Exception: pass`) with no `notifications` table, no `queued/sent/delivered/acknowledged/failed` states, and no bounded retry policy.
- **Single Supporter Receipt Only:** `events.supporter_receipt_at` tracks only one receipt; concurrent/multiple supporter acknowledgments are not individually logged.
- **Missing Edge-Case Tests:** No tests for supporter non-response, concurrent multi-supporter receipt, DB failure handling, or expired/revoked session handling.

### 2.3 Offline & Connectivity Resilience (Medium-High Risk)
- **No WebSocket Reconnect:** If the server restarts or network drops, `frontend/js/app.js` sets the dot offline and never reconnects automatically.
- **No Offline Banner or Action Queue:** Browser `offline`/`online` events are unhandled; failed user actions (`Acknowledge`, `Help`, `Safe`) are lost instead of queued safely with idempotency.

### 2.4 Accessibility Gaps (Medium Risk)
- **No High-Contrast Mode Toggle:** `large-text` and `reduced-motion` exist, but there is no dedicated high-contrast AAA-oriented theme toggle.
- **Limited Automated Accessibility Verification:** E2E test only checks mobile horizontal overflow (`scrollWidth <= innerWidth`), not semantic landmarks, focus visibility, keyboard `Tab` navigation, or `aria-live` presence.

### 2.5 Security & Privacy Hardening (Medium-High Risk)
- **SSRF Risk in Webhook Validation:** `is_valid_webhook_url` checks `https://` scheme but does not block loopback/private/link-local IP addresses.
- **Non-Constant-Time Token Comparison & No Rate Limiting:** `auth.py` uses `==` instead of `hmac.compare_digest`, and `/api/auth/session` / `/api/audio/analyze` lack rate limiting.
- **Silent Exception Swallowing:** Background timeout watcher catches `Exception` without structured privacy-conscious logging.

## 3. Mismatches Between Docs & Implementation
- `docs/SUBMISSION.md` and `docs/TEST_RESULTS.md` lag behind the latest `Center ↔ Family` and `webhook.py` additions; they will be synchronized in Phase 11–12.

## 4. Recommended Improvements (Execution Plan)
1. **Phase 2:** Run comprehensive audio reliability audit (dedup check, Brier/ECE calibration, SNR noise sweep, false-alarms/hour on continuous negative stream, latency & RAM measurement) and publish `docs/AI_RELIABILITY.md`.
2. **Phase 3–5:** Add `notifications` ledger table (`queued/sent/delivered/acknowledged/failed`), bounded retry (max 3), multi-supporter receipt tracking, offline/reconnect + WebSocket exponential backoff in frontend, and `docs/RELIABILITY_AND_FAILURE_MODES.md`.
3. **Phase 6–7:** Add High Contrast mode, Playwright accessibility assertions (`docs/ACCESSIBILITY_AUDIT.md`), SSRF private-IP blocking, `hmac.compare_digest`, rate limiting, and `docs/SECURITY_AND_PRIVACY.md`.
4. **Phase 8–12:** Add biometric isolation tests, full E2E timeout+offline+DB-error tests, `docs/DEMO_SCENARIOS.md`, updated `README.md`, and `docs/FINAL_ENGINEERING_REPORT.md`.
