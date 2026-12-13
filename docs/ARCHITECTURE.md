# SilentGuard — System Architecture

## 1. Component Overview
- **Backend (`backend/app/main.py`)**: FastAPI application with background 1-second timeout escalation watcher, SQLite persistence (`backend/app/storage/db.py`), token-based RBAC (`backend/app/security/auth.py`), and WebSocket hub (`backend/app/notifications/ws_hub.py`).
- **Audio Pipeline (`backend/app/audio/`)**: Shared 16 kHz mono validation & resampling (`preprocessing.py`), Google YAMNet SavedModel (`yamnet_engine.py`), and `StandardScaler + LogisticRegression` custom head + conservative policy (`classifier.py`).
- **Biometrics & Wearable (`backend/app/biometrics/`, `backend/app/wearable/`)**: 19-feature wrist window extractor (`features.py`), WESAD Random Forest (`predictor.py`), and `WesadReplayAdapter` (`replay_adapter.py`).
- **Frontend (`frontend/`)**: Zero-build semantic HTML5, CSS3, and ES6 JS with 7 views, WebSocket live sync, Web Audio microphone WAV capture, Canvas signal charts, and WCAG 2.2 AA-oriented controls.

## 2. Closed-Loop Event State Machine
```mermaid
stateDiagram-v2
  [*] --> awaiting_response : Alarm or Uncertain Warning
  awaiting_response --> acknowledged : User Ack
  awaiting_response --> help_requested : User Help
  awaiting_response --> response_overdue : Server Timeout
  acknowledged --> help_requested : User Help
  acknowledged --> user_reported_safe : User Safe
  help_requested --> supporter_notified : Immediate Escalation
  response_overdue --> supporter_notified : Timeout Escalation
  supporter_notified --> supporter_receipt_confirmed : Caregiver Receipt
  supporter_notified --> user_reported_safe : User Safe
  supporter_receipt_confirmed --> user_reported_safe : User Safe
  user_reported_safe --> resolved : Archive
```

## 3. Core API Contracts
- `GET /health`: Public status + model availability/loaded/inference counts.
- `GET /api/auth/session`: Validates Bearer token and returns role (`user`, `caregiver`, `research`).
- `POST /api/audio/analyze`: Multipart audio upload (max 10 MB, magic-byte/decoder validated) + optional workflow trigger.
- `POST /api/audio/analyze-demo`: Runs real inference on verified `demo_data/audio/*.wav`.
- `GET /api/events`, `DELETE /api/events`: List or clear stored events.
- `POST /api/events/{id}/{ack|help|safe|caregiver-receipt|resolve}`: Role-enforced idempotent state transitions.
- `GET /PUT /api/preferences`: Accessibility preferences & escalation timeout.
- `GET /api/wearable/subjects`, `GET /api/wearable/replay/{subject_id}/{idx}`: WESAD replay + RF inference.
- `WS /ws?token=...`: Authenticated real-time event synchronization.
