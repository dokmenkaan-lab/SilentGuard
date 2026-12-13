# BlindSpot Hackathon 2026 — Submission Checklist & Draft

## Metadata
- **Team Name**: Team TwinCoreCrew
- **Project Title**: SilentGuard
- **Selected Track**: Wildcard (also aligned with *Bad defaults at scale*)
- **Kickoff Connection (*After the Headlines*)**: Connects post-disaster disability communication gaps (6 Feb 2023 Türkiye earthquakes) to the ongoing neglect of closed-loop building emergency alerts for deaf, hard-of-hearing, and autistic people.
- **Public Repository URL**: *Pending student approval & `gh repo create` / push*
- **Demo Video URL (2–3 min)**: *Pending student recording & upload*

## Core Hackathon Questions
1. **Why does this matter? (Importance)**: Deaf/hard-of-hearing people can miss audible alarms; autistic people can experience sensory overload or freeze responses at 85–110 dBA. Closing the communication loop prevents silent unacknowledged emergencies.
2. **Who else is working on it? (Neglectedness)**: Apple Sound Recognition and Android Sound Notifications provide one-way device alerts only; neither verifies user receipt, escalates on timeout to a supporter, or tracks explicit safety self-report.
3. **Why is 24 hours enough? (Tractability)**: Built a working FastAPI + WebSocket + SQLite state machine, real YAMNet + custom audio head, 15-subject LOSO WESAD Random Forest replay, accessible 7-view UI, and automated `pytest` + Playwright E2E verification. Next step: expand genuine building fire-alarm recordings and add push/SMS delivery.

## AI & Prior Code Disclosure
- Fresh repository created after kickoff (`2026-12-13`). Zero prior code, weights, or datasets imported.
- AI tools used: Antigravity (Gemini 4 Hydrogen) for code/test/doc generation under student review (see `docs/AI_USAGE.md`).

## Student Approval Checklist
- [ ] Confirm exact Discord kickoff phrase wording
- [ ] Review `README.md`, `docs/LIMITATIONS.md`, and `docs/SUBMISSION.md`
- [ ] Approve public GitHub repository creation & push
- [ ] Record & upload 2–3 minute demo video
- [ ] Submit via official BlindSpot Hackathon form before Sun 13 Dec 06:00 AoE (21:00 TRT)
