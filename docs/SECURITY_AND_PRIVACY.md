# SilentGuard — Security & Privacy Engineering

## 1. Authentication, Authorization & Rate Limiting
- **Constant-Time Token Comparison:** `backend/app/security/auth.py` uses `hmac.compare_digest` for `user`, `caregiver`, and `research` tokens. Blank/missing tokens return `401 Unauthorized` (REST) or `1008` close (WebSocket).
- **Least-Privilege RBAC:** Caregivers cannot trigger `ack`/`help`/`safe` (`403`); users cannot confirm caregiver/family receipts (`403`).
- **Sliding-Window Rate Limiting:** `/api/auth/session` enforces per-IP sliding-window limits (`429 Too Many Requests`).

## 2. Input Validation & SSRF Protection
- **Audio Uploads:** Max 10 MB, rejects HTML/JSON/XML masquerading as audio (`400`), decodes in-memory via `soundfile`, never uses client filenames on disk (no path traversal).
- **Webhook SSRF Guard (`backend/app/notifications/webhook.py`):** `is_valid_webhook_url` enforces `https://` only and rejects `localhost`, `127.0.0.1`, `::1`, and private/link-local/reserved IP ranges.

## 3. Privacy & Data Minimization
- **No Raw Audio Storage:** Microphone captures are analyzed in-memory and discarded immediately.
- **Opt-In Hearing Feed:** Sharing detected sound labels (`hearing_logs`) with Family is **off by default** (`share_with_family=False`), with `DELETE /api/center/hearing-logs`.
- **Consent-Gated GPS:** Browser geolocation is optional and never blocks alerts.
- **Limitation:** Static demo tokens in `.env.example` are for local demonstration only; no security certification or regulatory compliance is claimed.
