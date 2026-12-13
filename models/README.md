# Models Directory

This directory stores lightweight, redistributable runtime model artifacts and metadata:
- `audio_classifier.joblib`: StandardScaler + LogisticRegression trained on frozen YAMNet 1024-D embeddings.
- `audio_classifier_meta.json`: Class mapping, thresholds, feature parameters, random seed, and split metrics.
- `wesad_rf.joblib`: Random Forest classifier trained on WESAD wrist physiological window features.
- `wesad_rf_meta.json`: Feature schema, window/hop parameters, LOSO CV metrics, and disclaimer.

Note: Pretrained YAMNet weights are fetched from TensorFlow Hub (`https://tfhub.dev/google/yamnet/1`) and cached in `CACHE_DIR` (outside this repository) or bundled only if license-verified.
