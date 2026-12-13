# SilentGuard — AI Model Reliability & Evaluation Report

**Evaluation Script:** `scripts/evaluate/evaluate_audio_reliability.py`  
**Evidence Output:** `evidence/audio_reliability_report.json`  
**Evaluation Date:** 2026-12-13

---

## 1. Dataset Quality, Leakage & Duplicate Audit
- **Total clips evaluated across train/val/test:** `311`
- **Exact SHA-256 waveform duplicates:** `0`
- **Train/Test group overlap:** `[]` (strict group-by-original-recording split enforced)
- **Independent positive building fire-alarm recordings:** `3` (`NFPA_Fire_Alarm.ogg` held out in test; `ALRMBell` and `ALRMBuzr` in train/val).
- **Insufficient-Data Disclosure:** Because only 3 independent original building fire/bell/buzzer recordings are present, statistical generalization to arbitrary residential smoke detectors is **not** established.

## 2. Held-Out Test Set Results (68 Clips, 52 Unique Groups)
- **Baseline (YAMNet 521-Class) Macro F1:** `0.6098`
- **Custom Head (`yamnet_emb2048_logreg_v1`) Macro F1:** `0.6596`
  - **Custom Head Calibration (Fire vs. Rest):** Brier Score = `0.0831`, Expected Calibration Error (5-bin ECE) = `0.0924`.
  - **Critical Custom Head Failure:** Missed `5/5` held-out `NFPA_Fire_Alarm.ogg` Temporal-3 segments because training positives were mechanical bells.
- **Active Hybrid Runtime Policy (`AudioAnalyzer`):**
  - **False Negatives (`policy_FN_count`):** `2` out of `5` held-out fire-alarm segments (after tightening siren/bell rules).
  - **False Positives (`policy_FP_count`):** `11` across `297.02s` of non-fire test audio (sirens, clock alarms, environmental sounds), corresponding to an extrapolated `133.33` false alarms/hour on a continuous non-fire stream of hard confounders (`ESC-50` sirens/clock alarms/bells).

## 3. Acoustic Robustness: Background Noise (SNR) & Gain Sweeps
Evaluated on held-out `nfpa_fire_0` mixed with `ESC-50` environmental noise:
- **SNR +12 dB:** `uncertain_warning` (`triggered: true`, `baseline_generic=0.7771`)
- **SNR +6 dB:** `generic_alarm_beep` (`triggered: false`, `baseline_generic=0.3564`) — **Missed under moderate noise**
- **SNR 0 dB:** `environmental_other` (`triggered: false`) — **Missed under heavy noise**
- **Gain Sweep (`1.0x` vs `0.2x` vs `0.05x`):** `1.0x` triggered `uncertain_warning`; `0.2x` and `0.05x` fell to `generic_alarm_beep` (`triggered: false`) even with peak normalization to `0.7`, demonstrating sensitivity to recording level/headroom.

## 4. Latency & Memory Footprint (CPU: Intel Core i5-14450HX)
- **Mean Latency (incl. first-call warmup):** `234.58 ms`
- **Median Latency (`p50`):** `26.09 ms`
- **95th Percentile Latency (`p95`):** `29.70 ms`
- **Peak Traced Python Memory (`tracemalloc`):** recorded in `evidence/audio_reliability_report.json`

## 5. Reproducibility
```powershell
.\.venv\Scripts\python.exe scripts/train_audio_classifier/train_audio.py
.\.venv\Scripts\python.exe scripts/evaluate/evaluate_audio_reliability.py
```
