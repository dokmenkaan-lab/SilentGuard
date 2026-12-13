# SilentGuard — Execution Plan (Team TwinCoreCrew)

Target Deadline: Sun 13 Dec 2026, 06:00 AoE (21:00 TRT).
Work paced with breaks/meals protected and 2–3 hours reserved at the end for clean-room tests, demo recording, repo audit, and submission buffer.

## Milestones & Priorities
- **P0 (Core — Must Ship Verified)**:
  1. Repo initialization, competition rules verification, `PLAN.md`, `STATUS.md`, `DECISIONS.md`.
  2. Evidence-backed problem & neglectedness research (`RESEARCH.md`, `SEARCH_LOG.md`, `CLAIM_EVIDENCE.md`).
  3. Real audio inference: YAMNet pretrained baseline + custom classifier on frozen YAMNet embeddings trained on genuine, verified audio subsets (with strict group-by-source splits and honest evaluation).
  4. FastAPI backend + WebSocket event sync + SQLite persistence + closed-loop state machine (detection → accessible alert → ack/help → timeout escalation → caregiver receipt → explicit safety self-report).
  5. Accessible responsive frontend (Landing, User, Caregiver, Audio Lab, Wearable Lab, Research, History/Settings) with token-based role auth.
  6. Comprehensive `pytest` (unit + integration) and Playwright E2E acceptance tests.
  7. Portable Windows package (`SilentGuard_Portable.zip`) + clean-room test in a separate directory.
- **P1 (High Value — Ship If Verified)**:
  1. WESAD wrist biometric Random Forest (LOSO CV, strict subject split) + wearable replay simulator.
  2. Browser microphone recording-based analysis + explicit-consent geolocation.
  3. Polished Research & Metrics views with real confusion matrices and baseline comparisons.
- **P2 (Optional — Only After P0/P1 Verified & Feature Freeze)**:
  - None planned unless time remains; feature freeze enforced before final QA.

## 20-Minute Blocker Rule
If any dataset download, dependency build, or integration stalls for >20 minutes, switch to the documented fallback (e.g., compact verified CC/public-domain subset for audio; compact licensed WESAD replay asset) and record the limitation honestly.
