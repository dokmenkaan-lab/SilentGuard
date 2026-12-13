# SilentGuard — Status Tracker

Status vocabulary: `NOT STARTED`, `IN PROGRESS`, `BLOCKED`, `IMPLEMENTED BUT UNTESTED`, `TESTED`, `VERIFIED`.

| Area | Status | Command / Timestamp / Result / Evidence |
| --- | --- | --- |
| Competition Rules & Repo Init | VERIFIED | `blindspothack.io` verified 2026-12-13; Git initialized (`docs/COMPETITION_RULES.md`) |
| Problem & Neglectedness Research | VERIFIED | `docs/RESEARCH.md`, `docs/SEARCH_LOG.md`, `docs/CLAIM_EVIDENCE.md` |
| Python Environment & Datasets | VERIFIED | ESC-50 (645.7 MB), SSE CC0 WAVs, Wikimedia NFPA OGG, WESAD parquet (70.1 MB) in `DATA_DIR` (`docs/DATASETS.md`) |
| Audio Baseline (YAMNet) & Custom Head | VERIFIED | `train_audio.py` -> `models/audio_classifier.joblib`, `evidence/audio_evaluation.json` (Baseline F1 `0.6098`, Custom F1 `0.6596`) |
| WESAD Biometric RF & Replay | VERIFIED | `train_wesad.py` -> `models/wesad_rf.joblib`, `evidence/wesad_evaluation.json` (15-subj LOSO Bal Acc `0.8679`, Macro F1 `0.8726`) |
| Backend API, WebSocket & State Machine | VERIFIED | `backend/app/` (`docs/ARCHITECTURE.md`) |
| Accessible Frontend & Security | VERIFIED | `frontend/` + `docs/SECURITY.md` |
| Automated Tests (pytest + Playwright) | VERIFIED | `.\.venv\Scripts\python.exe -m pytest -v tests/unit tests/integration tests/e2e` \| 2026-12-13T14:12:29+03:00 \| Exit 0 (6 passed) \| `docs/TEST_RESULTS.md`, `evidence/screenshots/` |
| Portable Package & Clean-Room Test | VERIFIED | `KURULUM.bat && SISTEM_TESTI.bat` in `C:\Users\kaand\SG_CR\SilentGuard` \| 2026-12-13T14:15:25+03:00 \| Exit 0 (5 passed) \| `docs/DISTRIBUTION_REPORT.md` |
| GitHub Public Release & Submission | BLOCKED | Awaiting explicit student approval for public GitHub push, video recording, and official form submission |
