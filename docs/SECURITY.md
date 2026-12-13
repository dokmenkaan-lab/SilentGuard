# SilentGuard — Security, Privacy & Threat Model

## 1. Local-First Deployment Model
- Default server binding is `127.0.0.1:8000` (`SILENTGUARD_HOST=127.0.0.1`).
- SilentGuard is a **local hackathon prototype**. It is NOT hardened for unauthenticated public internet exposure without TLS, production secret management, and proper identity provider integration.

## 2. Authentication & Role-Based Access Control (RBAC)
- Roles: `user`, `caregiver`, `research`.
- Protected REST endpoints and WebSocket connections (`/ws`) require a valid non-empty bearer token or query/header token matching configured environment tokens (`SILENTGUARD_USER_TOKEN`, `SILENTGUARD_CAREGIVER_TOKEN`, `SILENTGUARD_RESEARCH_TOKEN`).
- Blank or missing tokens are explicitly rejected with `401 Unauthorized` (REST) or `1008` policy violation close (WebSocket).
- Event ownership & role boundaries:
  - Only `user` (or `research` in lab mode) can submit user acknowledgement, help request, or safety self-report.
  - Only `caregiver` can confirm caregiver receipt.
  - `user` and `caregiver` cannot invoke administrative/research-only training/evaluation triggers if restricted.

## 3. Input Validation & Upload Safety
- Audio uploads (`/api/audio/analyze`) enforce:
  - Maximum file size limit (10 MB).
  - Extension and magic-byte/header validation (WAV/FLAC/OGG/MP3 decoded safely; rejects HTML/executables/malformed files).
  - Path traversal prevention (never writes user-supplied filenames directly to disk paths).
- Raw microphone audio is processed in-memory by default and is **not** persisted to disk or streamed to other users.
- Live microphone listening and sharing detected sound labels (`hearing_logs`) with Family are **strictly optional and off by default (opt-in)** under privacy-by-default principles, with an explicit `DELETE /api/center/hearing-logs` deletion control.

## 4. Privacy, Consent & Data Minimization
- **Geolocation**: Optional and strictly consent-gated in the browser. Never required to receive alerts or request help. UI and backend distinguish `browser_gps` (with timestamp & accuracy), `demo_synthetic`, and `unavailable`.
- **Biometrics**: Replay-only in prototype; never stored with personal identifiers.
- **Retention & Deletion**: History/Settings screen provides explicit user-triggered deletion of stored event history (`DELETE /api/events`).

## 5. Threat Model Summary
| Threat | Mitigation in Prototype | Known Limitation |
| --- | --- | --- |
| Unauthenticated API/WS access | Token-based RBAC on REST & WS; blank tokens rejected | Static demo tokens in `.env` for local demo; not suitable for public multi-tenant deployment |
| Malicious file upload / path traversal | Size cap, in-memory decoding, strict validation | Relies on `soundfile`/decoder safety for supported formats |
| False sense of safety / silent suppression | Biometrics never suppress alarms; silence never auto-marks safe | Software prototype only; hardware/OS permissions can still block browser notifications |
