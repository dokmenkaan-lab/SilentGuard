# SilentGuard — Honest Limitations & Boundaries

1. **Not a Certified Life-Safety or Medical Device**: SilentGuard is a 24-hour hackathon prototype. It must never replace certified smoke/fire detectors or emergency services (112/911).
2. **Genuine Building Fire Alarm Scarcity**: Only 3 independent original building fire/bell/buzzer recordings were available with verified licenses (`NFPA_Fire_Alarm.ogg`, `ALRMBell`, `ALRMBuzr`). Mechanical fire bells in training did not generalize directly to unseen Temporal-3 electronic horns, so the active runtime policy combines YAMNet + custom head + conservative thresholding.
3. **WESAD Labels Are Not Autism/Freezing Diagnoses**: WESAD captures laboratory stress/baseline/amusement in neurotypical adults. Per-subject LOSO balanced accuracy varies widely (`0.4385` for S17 to `1.0000` for S5/S9/S10). Biometrics are optional replay context only.
4. **Simulated Wearable Connectivity**: No live smartwatch hardware was connected or tested; the Wearable Lab replays recorded Empatica E4 windows from `demo_data/wesad_replay.json`.
5. **Local Demo Authentication**: Static demo tokens in `.env` are designed for local demonstration only; public internet deployment would require TLS, proper user accounts, and push/SMS gateway integration.
6. **Recording-Based Mic Capture**: Browser microphone capture records a 3-second WAV clip on demand with explicit permission rather than continuous background listening.
