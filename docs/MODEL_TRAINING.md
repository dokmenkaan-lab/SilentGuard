# SilentGuard — Model Training & Reproducibility

## 1. Audio Classifier (`scripts/train_audio_classifier/train_audio.py`)
- **Base Feature Extractor**: Pretrained Google YAMNet (`https://tfhub.dev/google/yamnet/1`, frozen weights).
- **Preprocessing**: Mono 16 kHz resampling (`scipy.signal.resample_poly`), clipped `[-1.0, 1.0]`.
- **Feature Vector**: 2048-D concatenation of frame-wise `embedding_mean` (1024-D) and `embedding_max` (1024-D).
- **Classifier Head**: `Pipeline([StandardScaler(), LogisticRegression(C=0.1, class_weight="balanced", max_iter=1000, random_state=42)])`.
- **Group Splitting**: Strictly grouped by original recording ID (`src_file` for ESC-50 official folds 1–3 train, 4 val, 5 test; independent groups for `SSE_Library_ALARMS` and `NFPA_Fire_Alarm.ogg`). `StandardScaler` fit on training split only; `C` tuned on validation split only.
- **Runtime**: `~22s` on CPU (Intel i5-14450HX).
- **Command**: `.\.venv\Scripts\python.exe scripts/train_audio_classifier/train_audio.py`

## 2. WESAD Biometric Random Forest (`scripts/train_wesad_rf/train_wesad.py`)
- **Dataset**: `wesad_4_3_120.parquet` (11,044 4-second windows across 15 subjects: S2–S11, S13–S17).
- **Features (19)**: `eda` (mean, std, min, max, range, slope), `bvp` (mean, std, min, max, iqr, energy), `acc_mag` (mean, std, max, range), `temp` (mean, std, slope). No invented heart rate or blood pressure.
- **Target**: Binary `stress == 2` (`1`) vs `baseline/amusement` (`0`).
- **Validation**: Leave-One-Subject-Out (LOSO) cross-validation across all 15 subjects (0 overlapping windows across train/test).
- **Final Model**: `RandomForestClassifier(n_estimators=120, max_depth=10, class_weight="balanced", random_state=42)` refit on all 15 subjects after LOSO evaluation.
- **Runtime**: `~18s` on CPU.
- **Command**: `.\.venv\Scripts\python.exe scripts/train_wesad_rf/train_wesad.py`
