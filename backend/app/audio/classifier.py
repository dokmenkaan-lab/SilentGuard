"""Unified audio analyzer combining YAMNet baseline + custom head + decision policy."""
from __future__ import annotations

import json
import time
from pathlib import Path
import joblib
import numpy as np

from .preprocessing import preprocess_audio_bytes
from .yamnet_engine import YamnetEngine

CLASSES = [
    "building_fire_alarm",
    "emergency_siren",
    "generic_alarm_beep",
    "environmental_other",
]


class AudioAnalyzer:
    """Runs real YAMNet + custom classifier inference with explicit temporal/uncertainty policy."""

    def __init__(
        self,
        model_path: Path,
        meta_path: Path,
        cache_dir: str | None = None,
        fire_threshold: float = 0.45,
        uncertain_threshold: float = 0.25,
    ) -> None:
        self.model_path = Path(model_path)
        self.meta_path = Path(meta_path)
        self.yamnet = YamnetEngine(cache_dir=cache_dir)
        self.fire_threshold = fire_threshold
        self.uncertain_threshold = uncertain_threshold

        self._custom_pipeline = None
        self._custom_meta: dict = {}
        self._inference_executed_count = 0
        self._load_custom_model()

    def _load_custom_model(self) -> None:
        if self.model_path.exists():
            self._custom_pipeline = joblib.load(self.model_path)
        if self.meta_path.exists():
            self._custom_meta = json.loads(self.meta_path.read_text(encoding="utf-8"))

    def reload_custom_model(self) -> None:
        self._load_custom_model()

    def health_status(self) -> dict:
        return {
            "yamnet_loaded": self.yamnet.is_loaded,
            "yamnet_error": self.yamnet.load_error,
            "custom_model_available": self.model_path.exists(),
            "custom_model_loaded": self._custom_pipeline is not None,
            "custom_model_id": self._custom_meta.get("model_id", "none"),
            "inference_executed_count": self._inference_executed_count,
            "active_policy": self._custom_meta.get(
                "recommended_policy",
                "hybrid_yamnet_baseline_plus_custom_head",
            ),
        }

    def analyze_bytes(self, raw_bytes: bytes) -> dict:
        """Analyze raw audio bytes and return baseline, custom head, and policy decision."""
        waveform_16k, audio_meta = preprocess_audio_bytes(raw_bytes)
        if audio_meta["is_silence"]:
            self._inference_executed_count += 1
            return {
                "audio_meta": audio_meta,
                "baseline": {
                    "model_id": "yamnet_audioset_521_baseline",
                    "scores": {c: (1.0 if c == "environmental_other" else 0.0) for c in CLASSES},
                    "predicted_class": "environmental_other",
                    "top_yamnet_classes": [],
                    "latency_ms": 0.0,
                },
                "custom_head": {
                    "model_id": self._custom_meta.get("model_id", "unloaded"),
                    "loaded": self._custom_pipeline is not None,
                    "probabilities": None,
                    "predicted_class": None,
                    "latency_ms": 0.0,
                },
                "decision": {
                    "final_class": "environmental_other",
                    "status": "silence_detected",
                    "uncertainty": "low_energy_silence",
                    "should_trigger_alert": False,
                    "alert_severity": "none",
                    "rationale": "Input RMS energy is below silence threshold; absence of detection is not proof of safety.",
                },
            }

        # Gentle gain normalization only for very quiet microphone/room recordings
        peak = float(np.max(np.abs(waveform_16k)))
        if 0.008 < peak < 0.15:
            waveform_16k = np.clip(waveform_16k * (0.5 / peak), -1.0, 1.0).astype(np.float32)

        ym = self.yamnet.infer(waveform_16k)
        baseline_scores = ym["baseline_scores"]
        baseline_pred = max(baseline_scores, key=baseline_scores.get)

        custom_probs: dict[str, float] | None = None
        custom_pred: str | None = None
        custom_latency_ms = 0.0
        if self._custom_pipeline is not None:
            t0 = time.perf_counter()
            feat = np.concatenate([ym["embedding_mean"], ym["embedding_max"]]).reshape(1, -1)
            probs = self._custom_pipeline.predict_proba(feat)[0]
            cls_names = list(self._custom_pipeline.classes_)
            custom_probs = {str(c): round(float(p), 4) for c, p in zip(cls_names, probs)}
            custom_pred = str(self._custom_pipeline.predict(feat)[0])
            custom_latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        # Decision policy: never treat generic_alarm_beep alone or siren alone as building fire emergency
        fire_base = baseline_scores["building_fire_alarm"]
        siren_base = baseline_scores["emergency_siren"]
        generic_base = baseline_scores["generic_alarm_beep"]

        fire_custom = custom_probs.get("building_fire_alarm", 0.0) if custom_probs else 0.0
        siren_custom = custom_probs.get("emergency_siren", 0.0) if custom_probs else 0.0
        generic_custom = custom_probs.get("generic_alarm_beep", 0.0) if custom_probs else 0.0

        # Combined conservative fire evidence
        combined_fire = max(fire_base, 0.4 * fire_base + 0.6 * fire_custom)

        if (combined_fire >= self.fire_threshold and (fire_base >= 0.08 or fire_custom >= 0.65)) or fire_base >= 0.18:
            final_class = "building_fire_alarm"
            status = "possible_alarm"
            uncertainty = "confirmed_by_acoustic_evidence"
            should_trigger = True
            severity = "high"
            rationale = (
                f"Acoustic evidence matches building fire/smoke alarm "
                f"(YAMNet_fire={fire_base:.2f}, custom_fire={fire_custom:.2f})."
            )
        elif siren_base >= 0.25 and (siren_base > generic_base or generic_base < 0.60) and fire_base < 0.05 and fire_custom < 0.50:
            final_class = "emergency_siren"
            status = "external_siren_detected"
            uncertainty = "non_building_siren"
            should_trigger = False
            severity = "info"
            rationale = "Detected emergency vehicle siren rather than a building fire/smoke alarm."
        elif generic_base >= 0.75 and (siren_base >= 0.25 or fire_base >= 0.03):
            final_class = "uncertain_warning"
            status = "uncertain_warning"
            uncertainty = "high_intensity_alarm_pattern"
            should_trigger = True
            severity = "medium"
            rationale = (
                f"High-intensity alarm/beep pattern detected (Alarm={generic_base:.2f}, Fire={fire_base:.2f}, Siren={siren_base:.2f}); "
                "issuing accessible check-in prompt."
            )
        elif generic_base >= 0.35 and fire_base < 0.08 and fire_custom < 0.55:
            final_class = "generic_alarm_beep"
            status = "generic_alarm_only"
            uncertainty = "non_emergency_alarm"
            should_trigger = False
            severity = "info"
            rationale = "Generic alarm/buzzer/clock beep alone does not establish a building emergency."
        elif (combined_fire >= self.uncertain_threshold and (fire_base >= 0.03 or generic_base >= 0.35)) or fire_base >= 0.08:
            final_class = "uncertain_warning"
            status = "uncertain_warning"
            uncertainty = "ambiguous_acoustic_warning"
            should_trigger = True
            severity = "medium"
            rationale = (
                f"Ambiguous alarm-like acoustic signal (YAMNet_fire={fire_base:.2f}, custom_fire={fire_custom:.2f}); "
                "issuing accessible check-in prompt."
            )
        else:
            final_class = "environmental_other"
            status = "no_alarm_detected"
            uncertainty = "clear"
            should_trigger = False
            severity = "none"
            rationale = "No building fire/smoke alarm pattern detected (not proof of safety)."

        self._inference_executed_count += 1
        return {
            "audio_meta": audio_meta,
            "baseline": {
                "model_id": "yamnet_audioset_521_baseline",
                "scores": baseline_scores,
                "predicted_class": baseline_pred,
                "top_yamnet_classes": ym["top_yamnet_classes"],
                "latency_ms": ym["latency_ms"],
            },
            "custom_head": {
                "model_id": self._custom_meta.get("model_id", "unloaded"),
                "loaded": self._custom_pipeline is not None,
                "probabilities": custom_probs,
                "predicted_class": custom_pred,
                "latency_ms": custom_latency_ms,
            },
            "decision": {
                "final_class": final_class,
                "status": status,
                "uncertainty": uncertainty,
                "should_trigger_alert": should_trigger,
                "alert_severity": severity,
                "rationale": rationale,
            },
        }
