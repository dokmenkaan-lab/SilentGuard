# SilentGuard — 2–3 Minute Demo Video Script

Target duration: **2 min 30 sec** (within BlindSpot Hackathon's 2–3 minute rule).
Audio safety: Keep alarm playback at low, comfortable volume or rely on visual UI indicators.

- **0:00–0:20 — Hook & "After the Headlines"**:
  - Show Landing screen (`http://127.0.0.1:8000`).
  - Narration: *"On 6 February 2023, earthquakes in Türkiye exposed how voice-only hotlines and audible-only alerts leave deaf and hard-of-hearing people behind. After the headlines fade, everyday fire alarms still rely on a loud, one-way siren—which deaf people can miss and autistic people can freeze from at 110 dBA."*
- **0:20–0:40 — Existing Solutions & Neglected Gap**:
  - Narration: *"Apple Sound Recognition and Android Sound Notifications detect alarms on your phone, but they stop at a one-way alert. Nobody closes the two-party loop: verifying receipt, escalating on timeout, and confirming safety."*
- **0:40–1:50 — Live Two-Session Closed-Loop Demo**:
  - Side-by-side browser windows: **User Console** (left, `User Session`) and **Supporter Dashboard** (right, `Caregiver Session`).
  - Trigger `Run Genuine Fire Bell (CC0)` &rarr; User Console shows calm high-contrast `AWAITING RESPONSE` with countdown (no flashing!).
  - Click `Request Help Now` &rarr; Supporter Dashboard updates live via WebSocket (`SUPPORTER NOTIFIED`).
  - Caregiver clicks `Confirm Supporter Receipt` &rarr; User sees `SUPPORTER RECEIPT CONFIRMED`.
  - User clicks `I Am Safe (Self-Report)` &rarr; closes loop (`USER REPORTED SAFE`).
  - Briefly show `Test Street Siren` does NOT trigger a false building fire alert.
- **1:50–2:15 — Wearable Replay & Real ML Outputs**:
  - Switch to **Wearable Lab**, step through WESAD `S2`, show real EDA/BVP chart and `wesad_rf_19feat_v1` output, noting it is optional replay context only.
- **2:15–2:30 — Measured Results, Limitations & Next Step**:
  - Show **Research** tab: WESAD LOSO Balanced Accuracy `0.8679`, Audio Macro F1 `0.6596`, honest `n=3` fire-alarm recording limitation, and next step (field-testing with diverse residential smoke detectors and push/SMS gateway).
