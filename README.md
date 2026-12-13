# SilentGuard — Team TwinCoreCrew

**Closing the emergency communication loop for deaf, hard-of-hearing, and autistic people.**

- **Live Showcase Website:** https://dokmenkaan-lab.github.io/SilentGuard/
- **Windows Portable Release:** https://github.com/dokmenkaan-lab/SilentGuard/releases/tag/v1.0.0

![SilentGuard Landing Overview](evidence/screenshots/landing_desktop.png)

## After the Headlines Connection
Major disasters—such as the 6 February 2023 Türkiye earthquakes—briefly spotlight how emergency infrastructure fails disabled people (voice-only hotlines, missing sign language/captions, and audible-only camp announcements). After media attention fades, everyday building emergencies (fire and smoke alarms) continue to rely on an exclusionary default: a loud, one-way acoustic siren.

## Importance & Neglectedness
- **Why it matters**: Deaf and hard-of-hearing individuals can miss audible alarms entirely; autistic individuals may experience sensory overload, physical pain, or freeze/shutdown responses at 85–110 dBA.
- **Who else is working on it**: Apple Sound Recognition and Android Sound Notifications detect alarms locally and notify the user's phone, but stop at **one-way device alerts**. Neither closes the two-party loop with timeout-based caregiver escalation, confirmed caregiver receipt, and explicit user safety self-report. See [docs/RESEARCH.md](docs/RESEARCH.md) and [docs/CLAIM_EVIDENCE.md](docs/CLAIM_EVIDENCE.md).

## Working Features vs. Experimental / Simulated
| Component | Status | Notes |
| --- | --- | --- |
| Closed-loop state machine (`awaiting_response` &rarr; `acknowledged` / `help_requested` / `response_overdue` &rarr; `supporter_notified` &rarr; `supporter_receipt_confirmed` &rarr; `user_reported_safe`) | **Working & Verified** | SQLite persistence, configurable timeout, deduplication, idempotent transitions, WebSocket sync |
| Accessible Multi-View UI (User, Caregiver, Audio Lab, Wearable Lab, Research, History) | **Working & Verified** | High contrast, large touch targets, reduced motion, no flashing, keyboard focus, mobile responsive |
| Audio Intelligence (YAMNet 521-class baseline + custom LogisticRegression head) | **Working (Experimental Custom Head)** | Verified on genuine fire bell, NFPA T3 alarm, sirens, clock alarms, and silence; limited independent fire-alarm training recordings (`n=3`) |
| WESAD Biometric Random Forest & Replay | **Working (Replay Only)** | 15-subject LOSO CV (`0.8679` balanced acc); replays recorded Empatica E4 windows, NOT live smartwatch |
| Browser Microphone & Consent-Based GPS | **Working (Browser Permission Gated)** | Optional; functional fallbacks when denied or unavailable |

## Architecture
```mermaid
flowchart LR
  Audio["Audio Upload / Mic / Demo WAV"] --> Pre["16kHz Mono Preprocessing"]
  Pre --> YAMNet["YAMNet 521-Class + 2048-D Embeddings"]
  YAMNet --> Head["Custom Head + Decision Policy"]
  Head -->|"Building Alarm / Uncertain"| SM["Closed-Loop State Machine + SQLite"]
  SM -->|"WebSocket Sync"| UserUI["User Console (Ack / Help / Safe)"]
  SM -->|"Timeout or Help"| CareUI["Supporter Dashboard (Confirm Receipt)"]
  WESAD["WESAD Replay Adapter"] --> RF["Random Forest (Optional Context Only)"]
```
See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for API contracts, state transitions, and threat model.

## Quick Start (Windows)
```powershell
git clone https://github.com/dokmenkaan-lab/SilentGuard.git
cd SilentGuard
.\KURULUM.bat
.\BASLAT.bat
```
Then open `http://127.0.0.1:8000`. Run tests anytime via `.\SISTEM_TESTI.bat`.

## Measured Results Summary
- **Audio**: YAMNet Baseline test macro F1 = `0.6098` vs Custom Head test macro F1 = `0.6596` on untouched held-out group split (see [docs/MODEL_EVALUATION.md](docs/MODEL_EVALUATION.md) for honest failure analysis).
- **WESAD Biometrics (15-subject LOSO CV)**: Balanced Accuracy = `0.8679` (Majority Baseline: `0.5000`), Macro F1 = `0.8726` (Baseline: `0.4115`).

## Safety & Privacy Disclaimer
SilentGuard is a **hackathon & research prototype**, NOT a certified life-safety or medical device. Acoustic predictions are probabilistic; absence of detection or normal biometrics is never proof of safety. Biometrics never suppress acoustic alerts and never auto-mark a user safe.

## Documentation Index
- [Engineering Audit](docs/ENGINEERING_AUDIT.md) · [Final Engineering Report](docs/FINAL_ENGINEERING_REPORT.md) · [AI Reliability](docs/AI_RELIABILITY.md)
- [Reliability & Failure Modes](docs/RELIABILITY_AND_FAILURE_MODES.md) · [Accessibility Audit](docs/ACCESSIBILITY_AUDIT.md) · [Security & Privacy](docs/SECURITY_AND_PRIVACY.md)
- [Demo Scenarios](docs/DEMO_SCENARIOS.md) · [Competition Rules](docs/COMPETITION_RULES.md) · [Research & Prior Art](docs/RESEARCH.md) · [Claim-to-Evidence](docs/CLAIM_EVIDENCE.md)
- [Architecture](docs/ARCHITECTURE.md) · [Datasets](docs/DATASETS.md) · [Model Training](docs/MODEL_TRAINING.md) · [Model Evaluation](docs/MODEL_EVALUATION.md)
- [Test Results](docs/TEST_RESULTS.md) · [Limitations](docs/LIMITATIONS.md) · [Distribution Report](docs/DISTRIBUTION_REPORT.md) · [AI Usage](docs/AI_USAGE.md)
