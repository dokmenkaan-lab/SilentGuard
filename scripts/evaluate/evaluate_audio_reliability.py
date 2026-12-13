"""Comprehensive AI reliability evaluation: dedup audit, calibration, SNR sweep, FAPH, and latency."""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import time
import tracemalloc
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import soundfile as sf
from sklearn.metrics import brier_score_loss, classification_report, confusion_matrix

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "scripts" / "train_audio_classifier"))

from backend.app.audio.classifier import AudioAnalyzer, CLASSES  # noqa: E402
from backend.app.audio.preprocessing import TARGET_SAMPLE_RATE  # noqa: E402
from train_audio import build_dataset_records  # noqa: E402

DATA_DIR = Path(os.environ.get("DATA_DIR", str(REPO_ROOT.parent / "silentguard_data"))).resolve()
CACHE_DIR = Path(os.environ.get("CACHE_DIR", str(REPO_ROOT.parent / "silentguard_cache"))).resolve()


def wav_to_bytes(wav: np.ndarray, sr: int = TARGET_SAMPLE_RATE) -> bytes:
    buf = io.BytesIO()
    sf.write(buf, wav, sr, format="WAV")
    return buf.getvalue()


def compute_ece(y_true: np.ndarray, y_prob: np.ndarray, n_bins: int = 5) -> float:
    bins = np.linspace(0.0, 1.0, n_bins + 1)
    ece = 0.0
    n = len(y_true)
    for i in range(n_bins):
        lo, hi = bins[i], bins[i + 1]
        mask = (y_prob >= lo) & (y_prob <= hi if i == n_bins - 1 else y_prob < hi)
        if np.any(mask):
            acc = float(np.mean(y_true[mask]))
            conf = float(np.mean(y_prob[mask]))
            ece += (np.sum(mask) / n) * abs(acc - conf)
    return round(float(ece), 4)


def mix_at_snr(signal: np.ndarray, noise: np.ndarray, snr_db: float) -> np.ndarray:
    n = min(len(signal), len(noise))
    s = signal[:n]
    nz = noise[:n]
    p_sig = float(np.mean(s ** 2)) + 1e-12
    p_nz = float(np.mean(nz ** 2)) + 1e-12
    target_nz_rms = np.sqrt(p_sig / (10 ** (snr_db / 10.0)))
    scaled_nz = nz * (target_nz_rms / np.sqrt(p_nz))
    return np.clip(s + scaled_nz, -1.0, 1.0).astype(np.float32)


def main() -> None:
    tracemalloc.start()
    records = build_dataset_records()

    # 1. Duplicate & near-duplicate audit
    hashes = {}
    exact_dups = []
    for r in records:
        h = hashlib.sha256(r["waveform"].tobytes()).hexdigest()
        if h in hashes:
            exact_dups.append((r["id"], hashes[h]))
        else:
            hashes[h] = r["id"]

    # Check train vs test group overlap
    train_groups = {r["group"] for r in records if r["split"] in ("train", "val")}
    test_groups = {r["group"] for r in records if r["split"] == "test"}
    group_overlap = sorted(train_groups & test_groups)

    # 2. Load AudioAnalyzer (runtime path)
    analyzer = AudioAnalyzer(
        model_path=REPO_ROOT / "models" / "audio_classifier.joblib",
        meta_path=REPO_ROOT / "models" / "audio_classifier_meta.json",
        cache_dir=str((CACHE_DIR / "tfhub").resolve()),
    )

    test_recs = [r for r in records if r["split"] == "test"]
    y_true = []
    y_base = []
    y_custom = []
    y_policy_trigger = []
    fire_probs_custom = []
    latencies = []
    false_negatives = []
    false_positives_on_non_fire = []
    non_fire_duration_sec = 0.0

    for r in test_recs:
        raw = wav_to_bytes(r["waveform"])
        t0 = time.perf_counter()
        res = analyzer.analyze_bytes(raw)
        latencies.append((time.perf_counter() - t0) * 1000.0)

        lbl = r["label"]
        y_true.append(lbl)
        b_pred = res["baseline"]["predicted_class"]
        c_pred = res["custom_head"]["predicted_class"]
        y_base.append(b_pred)
        y_custom.append(c_pred)

        c_probs = res["custom_head"]["probabilities"] or {}
        fire_probs_custom.append(float(c_probs.get("building_fire_alarm", 0.0)))

        trig = bool(res["decision"]["should_trigger_alert"])
        y_policy_trigger.append(trig)

        if lbl == "building_fire_alarm" and not trig:
            false_negatives.append({
                "id": r["id"],
                "source": r["source"],
                "policy_status": res["decision"]["status"],
                "baseline_scores": res["baseline"]["scores"],
                "custom_probs": c_probs,
            })
        if lbl != "building_fire_alarm":
            non_fire_duration_sec += len(r["waveform"]) / TARGET_SAMPLE_RATE
            if trig:
                false_positives_on_non_fire.append({
                    "id": r["id"],
                    "true_label": lbl,
                    "policy_status": res["decision"]["status"],
                    "baseline_scores": res["baseline"]["scores"],
                })

    # 3. Calibration (binary fire_alarm vs rest for custom head)
    y_bin_fire = np.array([1 if y == "building_fire_alarm" else 0 for y in y_true])
    p_fire = np.array(fire_probs_custom)
    brier = round(float(brier_score_loss(y_bin_fire, p_fire)), 4)
    ece = compute_ece(y_bin_fire, p_fire, n_bins=5)

    # 4. SNR & Gain variability sweep on held-out NFPA & Bell
    fire_clip = next(r["waveform"] for r in test_recs if r["id"] == "nfpa_fire_0")
    noise_clip = next(r["waveform"] for r in test_recs if r["label"] == "environmental_other")
    snr_results = []
    for snr_db in [12, 6, 0]:
        mixed = mix_at_snr(fire_clip, noise_clip, snr_db)
        res = analyzer.analyze_bytes(wav_to_bytes(mixed))
        snr_results.append({
            "snr_db": snr_db,
            "final_class": res["decision"]["final_class"],
            "status": res["decision"]["status"],
            "triggered": res["decision"]["should_trigger_alert"],
            "baseline_fire": res["baseline"]["scores"]["building_fire_alarm"],
            "baseline_generic": res["baseline"]["scores"]["generic_alarm_beep"],
        })

    gain_results = []
    for gain in [1.0, 0.2, 0.05]:
        scaled = np.clip(fire_clip * gain, -1.0, 1.0).astype(np.float32)
        res = analyzer.analyze_bytes(wav_to_bytes(scaled))
        gain_results.append({
            "gain": gain,
            "rms": res["audio_meta"]["rms"],
            "final_class": res["decision"]["final_class"],
            "triggered": res["decision"]["should_trigger_alert"],
        })

    # 5. False Alarms Per Hour (extrapolated from held-out non-fire stream)
    fp_count = len(false_positives_on_non_fire)
    faph = round((fp_count / max(1.0, non_fire_duration_sec)) * 3600.0, 2)

    _, peak_mem_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    report = {
        "evaluated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_audit": {
            "total_clips": len(records),
            "exact_waveform_duplicates": len(exact_dups),
            "train_test_group_overlap": group_overlap,
            "test_clips": len(test_recs),
        },
        "baseline_report": classification_report(y_true, y_base, labels=CLASSES, output_dict=True, zero_division=0),
        "custom_report": classification_report(y_true, y_custom, labels=CLASSES, output_dict=True, zero_division=0),
        "baseline_confusion_matrix": confusion_matrix(y_true, y_base, labels=CLASSES).tolist(),
        "custom_confusion_matrix": confusion_matrix(y_true, y_custom, labels=CLASSES).tolist(),
        "policy_false_negatives": false_negatives,
        "policy_false_positives": false_positives_on_non_fire,
        "non_fire_eval_duration_sec": round(non_fire_duration_sec, 2),
        "extrapolated_false_alarms_per_hour": faph,
        "custom_head_calibration": {
            "brier_score_fire_vs_rest": brier,
            "ece_5bin_fire_vs_rest": ece,
        },
        "snr_sweep_nfpa": snr_results,
        "gain_sweep_nfpa": gain_results,
        "latency_ms": {
            "mean": round(float(np.mean(latencies)), 2),
            "p50": round(float(np.percentile(latencies, 50)), 2),
            "p95": round(float(np.percentile(latencies, 95)), 2),
        },
        "peak_traced_python_memory_mb": round(peak_mem_bytes / (1024 * 1024), 2),
    }

    out_path = REPO_ROOT / "evidence" / "audio_reliability_report.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({
        "exact_dups": len(exact_dups),
        "group_overlap": group_overlap,
        "policy_FN_count": len(false_negatives),
        "policy_FP_count": fp_count,
        "non_fire_sec": report["non_fire_eval_duration_sec"],
        "FAPH": faph,
        "brier": brier,
        "ece": ece,
        "latency_ms": report["latency_ms"],
        "snr_sweep": snr_results,
        "gain_sweep": gain_results,
    }, indent=2))


if __name__ == "__main__":
    main()
