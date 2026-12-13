"""Runtime WESAD Random Forest predictor (optional physiological context only)."""
from __future__ import annotations

import json
import time
from pathlib import Path
import joblib
import numpy as np

from .features import FEATURE_NAMES, extract_window_features


class BiometricPredictor:
    """Loads trained WESAD Random Forest and executes real predict/predict_proba on replay windows."""

    def __init__(self, model_path: Path, meta_path: Path) -> None:
        self.model_path = Path(model_path)
        self.meta_path = Path(meta_path)
        self._model = None
        self._meta: dict = {}
        self._inference_count = 0
        self._load()

    def _load(self) -> None:
        if self.model_path.exists():
            self._model = joblib.load(self.model_path)
        if self.meta_path.exists():
            self._meta = json.loads(self.meta_path.read_text(encoding="utf-8"))

    def health_status(self) -> dict:
        return {
            "available": self.model_path.exists(),
            "loaded": self._model is not None,
            "model_id": self._meta.get("model_id", "none"),
            "inference_executed_count": self._inference_count,
            "disclaimer": (
                "WESAD laboratory stress model provides optional physiological context only. "
                "Not a medical or autism/freezing diagnosis; never suppresses acoustic alarms."
            ),
        }

    def predict_window(self, window: dict) -> dict:
        """Extract features from a recorded wrist window and run Random Forest predict/predict_proba."""
        feats = extract_window_features(
            eda=window["eda"],
            bvp=window["bvp"],
            acc_x=window["acc_x"],
            acc_y=window["acc_y"],
            acc_z=window["acc_z"],
            temp=window["temp"],
        )
        feat_dict = {name: round(float(val), 4) for name, val in zip(FEATURE_NAMES, feats)}

        if self._model is None:
            return {
                "model_id": "unloaded",
                "model_loaded": False,
                "predicted_label": None,
                "stress_probability": None,
                "derived_features": feat_dict,
                "latency_ms": 0.0,
            }

        t0 = time.perf_counter()
        X = feats.reshape(1, -1)
        pred = int(self._model.predict(X)[0])
        probs = self._model.predict_proba(X)[0]
        classes = list(self._model.classes_)
        stress_idx = classes.index(1) if 1 in classes else 0
        stress_prob = float(probs[stress_idx])
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 3)

        self._inference_count += 1
        return {
            "model_id": self._meta.get("model_id", "wesad_rf_v1"),
            "model_loaded": True,
            "predicted_label": "elevated_physiological_arousal_wesad" if pred == 1 else "baseline_or_non_stress_wesad",
            "predicted_binary": pred,
            "stress_probability": round(stress_prob, 4),
            "non_stress_probability": round(1.0 - stress_prob, 4),
            "derived_features": feat_dict,
            "latency_ms": latency_ms,
            "clinical_disclaimer": "WESAD laboratory stress proxy only; NOT a medical or freezing diagnosis.",
        }
