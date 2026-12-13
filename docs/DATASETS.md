# SilentGuard — Dataset Provenance, Licensing & Disk Budget

All raw datasets are stored outside the distributable repository (`DATA_DIR=../silentguard_data`, `CACHE_DIR=../silentguard_cache`). Total external footprint is ~2.0 GB, well within our <4 GB budget.

## 1. Audio Datasets
| Source | License | Original Recordings Used | Purpose | Redistribution Status |
| --- | --- | --- | --- | --- |
| **ESC-50** (`karolpiczak/ESC-50`) | CC BY-NC 4.0 (audio) | `siren` (40), `clock_alarm` (40), `environmental` subset (e.g. `helicopter`, `car_horn`, `church_bells`, `rain`, `wind`, `engine`, `crying_baby`, `door_wood_knock`, `glass_breaking`, `washing_machine`, `vacuum_cleaner`, `footsteps`, `keyboard_typing`) | Negative/confounder classes (sirens, clock alarms, ambient/household) | Raw dataset NOT redistributed in repo; acquired via `scripts/download_datasets/download_esc50.py` |
| **SSE_Library_ALARMS** (Internet Archive, Craig Smith / USC) | CC0 1.0 Universal | 5 WAVs: `ALRMBell_Old style fire alarm bell`, `ALRMBuzr_Bell and buzzer alarm`, `ALRMClok_Electric buzzer alarm clock`, `ALRMSirn_Distant siren`, `ALRMSirn_French police siren` | Independent building alarm bells/buzzers, clock alarm, and sirens | CC0; compact excerpts/demo clips may be included in `demo_data/` with attribution |
| **Wikimedia Commons: `NFPA_Fire_Alarm.ogg`** | Public Domain / Wikimedia | 1 OGG (8.0s, 44.1 kHz, Temporal-3 NFPA pattern) | Genuine building fire alarm positive | Compact demo clip included in `demo_data/` with attribution |
| **AudioSet / YAMNet** (Google / TensorFlow Hub) | Apache 2.0 (model) | Pretrained 521-class AudioSet ontology | Baseline acoustic classifier & frozen 1024-D embedding extractor | Cached in `CACHE_DIR`; fetched from official TFHub URL |

### Important Audio Data Limitations
- **Genuine Building Fire/Smoke Alarm Scarcity**: We have 3 independent original building fire/alarm-bell/buzzer recordings (`NFPA_Fire_Alarm.ogg`, `ALRMBell_Old style fire alarm bell`, `ALRMBuzr_Bell and buzzer alarm`). Non-overlapping windows are grouped strictly by original recording ID so no recording leaks across train/val/test.
- **Metadata Verification**: ESC-50 class 40 is `helicopter` (verified via `meta/esc50.csv`), NOT `siren` (class 42). ESC-50 `clock_alarm` (class 37) is treated as `generic_alarm_beep`, NOT a building fire alarm.

## 2. Biometric Dataset
| Source | License | Subjects & Rows | Purpose | Redistribution Status |
| --- | --- | --- | --- | --- |
| **WESAD** (`LouisSimon/wesad-parquet` `wesad_4_3_120.parquet`, derived from Schmidt et al. 2018) | Research use / CC BY 4.0 | 15 subjects (S2–S11, S13–S17), 11,044 4-second windows (`acc_x/y/z` 32 Hz, `bvp` 64 Hz, `eda` 4 Hz, `temp` 4 Hz; labels: 1=baseline, 2=stress, 3=amusement) | Leave-One-Subject-Out Random Forest training & wearable replay | Raw parquet NOT redistributed in repo; compact anonymized replay JSON for demo subjects included in `demo_data/` |

*Note: Official UCI WESAD archive (`archive.ics.uci.edu/dataset/465/wesad`) currently contains `WESAD.txt` pointing to a `404` `uni-siegen.sciebo.de` URL (verified 2026-12-13). We used the verified public `wesad_4_3_120.parquet` mirror and documented this provenance.*
