# SilentGuard — Model Evaluation & Honest Failure Analysis

## 1. Audio Evaluation (Untouched Held-Out Test Set: 68 clips, 52 unique groups)
Evidence file: `evidence/audio_evaluation.json`

| Model | Test Macro F1 | Latency (ms/clip) | Notes |
| --- | --- | --- | --- |
| **YAMNet 521-Class Baseline** | `0.6098` | `~45 ms` | Strong on sirens (`11/12`) and environmental (`36/39`); scored `NFPA_Fire_Alarm.ogg` higher on `Alarm`/`Siren` than `Fire alarm`. |
| **Custom Head (`yamnet_emb2048_logreg_v1`)** | `0.6596` | `~1 ms` (head) | Improved `environmental_other` (`38/39`) and `generic_alarm_beep` (`9/12`), but missed unseen Temporal-3 `NFPA_Fire_Alarm.ogg` (`0/5`) because `train` only had mechanical fire bells. |

### Active Decision Policy (`hybrid_yamnet_baseline_plus_custom_head`)
Because neither model alone covers all fire alarm timbres with `n=3` original positives, the runtime policy combines YAMNet baseline scores + custom head probabilities + RMS silence gating + conservative siren/clock-alarm separation. Verified on `demo_data/audio/`:
- `demo_fire_bell_cc0.wav` &rarr; `building_fire_alarm` (`possible_alarm`, triggers alert)
- `demo_fire_alarm_nfpa.wav` &rarr; `uncertain_warning` (triggers accessible check-in)
- `demo_siren_cc0.wav` &rarr; `emergency_siren` (does NOT trigger building fire alert)
- `demo_clock_alarm_cc0.wav` &rarr; `environmental_other` (does NOT trigger)
- `demo_silence.wav` &rarr; `silence_detected` (does NOT trigger; not proof of safety)

## 2. WESAD Biometric Evaluation (15-Subject LOSO Cross-Validation)
Evidence file: `evidence/wesad_evaluation.json`

| Model | LOSO Balanced Accuracy | LOSO Macro F1 |
| --- | --- | --- |
| **Majority Class Baseline (all non-stress)** | `0.5000` | `0.4115` |
| **WESAD Random Forest (`wesad_rf_19feat_v1`)** | **`0.8679`** | **`0.8726`** |

- **LOSO Confusion Matrix** (`[[TN, FP], [FN, TP]]`): `[[7213, 509], [659, 2663]]`
- **Inter-Subject Variability**: Balanced accuracy ranges from `0.4385` (S17) and `0.6373` (S11) to `1.0000` (S5, S9, S10), underscoring why physiological models cannot be used as diagnostic gates or alarm suppressors.
