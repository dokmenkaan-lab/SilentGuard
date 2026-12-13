# SilentGuard — Final Engineering Report

**Date:** 2026-12-13  
**Repository:** `https://github.com/dokmenkaan-lab/SilentGuard`

---

## 1. What Was Inspected
Full codebase audit of `backend/`, `frontend/`, `models/`, `demo_data/`, `scripts/`, `tests/`, and `docs/`, documented in `docs/ENGINEERING_AUDIT.md`.

## 2. Files Created & Modified
- **Created:**
  - `docs/ENGINEERING_AUDIT.md`, `docs/AI_RELIABILITY.md`, `docs/RELIABILITY_AND_FAILURE_MODES.md`, `docs/ACCESSIBILITY_AUDIT.md`, `docs/SECURITY_AND_PRIVACY.md`, `docs/DEMO_SCENARIOS.md`, `docs/FINAL_ENGINEERING_REPORT.md`
  - `scripts/evaluate/evaluate_audio_reliability.py`, `evidence/audio_reliability_report.json`
  - `backend/app/notifications/webhook.py` (with SSRF guard & bounded 3-attempt retry)
- **Modified:**
  - `backend/app/storage/db.py` (added `notifications` ledger, `supporter_receipts`, `family_packets`, `hearing_logs`, `center_messages`)
  - `backend/app/decision/state_machine.py` (multi-supporter receipt tracking + notification acknowledgment)
  - `backend/app/security/auth.py` (`hmac.compare_digest` constant-time auth + sliding-window rate limiter)
  - `backend/app/api/routes.py` & `backend/app/main.py` (notification ledger dispatch, `/api/notifications`, timeout webhook dispatch)
  - `backend/app/audio/classifier.py` (tightened siren/bell rules + quiet-mic normalization `0.008 < peak < 0.15`)
  - `frontend/index.html`, `frontend/css/styles.css`, `frontend/js/app.js` (unified `Family` portal, `Center` hub, High Contrast mode, offline banner, exponential-backoff WS reconnect, pending action queue, notification ledger view)
  - `tests/unit/test_state_machine.py`, `tests/integration/test_api_and_models.py`, `tests/e2e/test_browser_e2e.py`

## 3. Bugs Fixed & Hardening Applied
1. **False Positives on Sirens & Church Bells:** Reduced held-out test false positives from `19` to `11` (`FAPH: 230.29 -> 133.33`) by fixing siren-vs-fire dominance rules (`siren_base > generic_base`).
2. **Webhook SSRF & Silent Errors:** Blocked `localhost`, `127.0.0.1`, `::1`, and RFC1918/link-local IPs in `webhook.py`; added bounded 3-attempt retries and `notifications` SQLite ledger.
3. **Offline & Reconnect Gaps:** Added browser `offline`/`online` detection, exponential-backoff WS reconnect, and idempotent client-side action queue.

## 4. Tests Executed & Results
- **Command:** `.\.venv\Scripts\python.exe -m pytest -v tests/unit tests/integration tests/e2e`
- **Result:** **9 passed, 0 failed** (`48.27s`, exit code `0`) — see `docs/TEST_RESULTS.md`.
- **AI Reliability Evaluation:** `scripts/evaluate/evaluate_audio_reliability.py` executed (`0` duplicates, `0` group overlap, Brier `0.0831`, ECE `0.0924`, `p50=26.09 ms`, `p95=29.70 ms`).

## 5. Remaining Limitations & Recommended Next Steps
- **AI Data Scarcity:** Only `n=3` independent original building fire/bell/buzzer recordings; SNR `+6 dB` and `0 dB` fire alarms were missed in sweep. **Next step:** Acquire diverse licensed residential smoke-detector recordings and retrain.
- **Wearable & Production Auth:** WESAD is recorded replay only (`0.8679` LOSO balanced acc); static `.env` tokens are for local demo only. **Next step:** Replace static tokens with per-user OAuth/JWT and integrate native push/SMS gateways.
- **Accessibility:** Formal third-party WCAG 2.2 AA & screen-reader (NVDA/VoiceOver) audit still needed.
