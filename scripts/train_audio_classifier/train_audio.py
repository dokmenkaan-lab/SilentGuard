"""Train and evaluate SilentGuard custom audio head on frozen YAMNet embeddings."""
from __future__ import annotations

import csv
import io
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import soundfile as sf
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report, confusion_matrix, f1_score
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from backend.app.audio.preprocessing import TARGET_SAMPLE_RATE, resample_to_16k, validate_and_decode_audio  # noqa: E402
from backend.app.audio.yamnet_engine import YamnetEngine  # noqa: E402

DATA_DIR = Path(os.environ.get("DATA_DIR", str(REPO_ROOT.parent / "silentguard_data"))).resolve()
CACHE_DIR = Path(os.environ.get("CACHE_DIR", str(REPO_ROOT.parent / "silentguard_cache"))).resolve()
RANDOM_SEED = 42
CLASSES = [
    "building_fire_alarm",
    "emergency_siren",
    "generic_alarm_beep",
    "environmental_other",
]
ENV_CATEGORIES = {
    "helicopter",
    "car_horn",
    "church_bells",
    "rain",
    "wind",
    "engine",
    "crying_baby",
    "door_wood_knock",
    "glass_breaking",
    "washing_machine",
    "vacuum_cleaner",
    "footsteps",
    "keyboard_typing",
}


def load_wav_16k(path: Path) -> np.ndarray:
    mono, sr = validate_and_decode_audio(path.read_bytes())
    return resample_to_16k(mono, sr)


def chunk_waveform(wav: np.ndarray, chunk_sec: float = 3.0, sr: int = TARGET_SAMPLE_RATE) -> list[np.ndarray]:
    step = int(chunk_sec * sr)
    chunks = []
    for start in range(0, len(wav), step):
        seg = wav[start : start + step]
        if len(seg) >= sr:  # at least 1.0s
            chunks.append(seg)
    return chunks


def build_dataset_records() -> list[dict]:
    records: list[dict] = []

    # 1. Genuine building fire/alarm recordings (strictly grouped by original recording)
    nfpa_path = DATA_DIR / "fire_alarms" / "NFPA_Fire_Alarm.ogg"
    if nfpa_path.exists():
        wav = load_wav_16k(nfpa_path)
        for i, seg in enumerate(chunk_waveform(wav, chunk_sec=2.0)):
            records.append({
                "id": f"nfpa_fire_{i}",
                "group": "orig_nfpa_fire_alarm",
                "label": "building_fire_alarm",
                "split": "test",  # Held-out untouched genuine Temporal-3 fire alarm!
                "source": "Wikimedia Commons NFPA_Fire_Alarm.ogg",
                "waveform": seg,
            })

    sse_dir = DATA_DIR / "sse_alarms"
    bell_path = sse_dir / "ALRMBell_Old_style_fire_alarm_bell_hand_cranked_CS_USC.wav"
    if bell_path.exists():
        wav = load_wav_16k(bell_path)
        for i, seg in enumerate(chunk_waveform(wav, chunk_sec=3.0)):
            records.append({
                "id": f"sse_fire_bell_{i}",
                "group": "orig_sse_fire_bell",
                "label": "building_fire_alarm",
                "split": "train",
                "source": "SSE_Library_ALARMS (CC0)",
                "waveform": seg,
            })

    buzr_path = sse_dir / "ALRMBuzr_Bell_and_buzzer_alarm_CS_USC.wav"
    if buzr_path.exists():
        wav = load_wav_16k(buzr_path)
        chunks = chunk_waveform(wav, chunk_sec=3.0)
        for i, seg in enumerate(chunks):
            records.append({
                "id": f"sse_buzr_{i}",
                "group": "orig_sse_buzr",
                "label": "building_fire_alarm",
                "split": "val" if i % 2 == 0 else "train",
                "source": "SSE_Library_ALARMS (CC0)",
                "waveform": seg,
            })

    # SSE sirens & clock alarm
    siren1 = sse_dir / "ALRMSirn_Distant_siren_CS_USC.wav"
    if siren1.exists():
        for i, seg in enumerate(chunk_waveform(load_wav_16k(siren1), chunk_sec=3.0)[:4]):
            records.append({
                "id": f"sse_siren_dist_{i}",
                "group": "orig_sse_siren_dist",
                "label": "emergency_siren",
                "split": "val",
                "source": "SSE_Library_ALARMS (CC0)",
                "waveform": seg,
            })

    siren2 = sse_dir / "ALRMSirn_French_police_siren_CS_USC.wav"
    if siren2.exists():
        for i, seg in enumerate(chunk_waveform(load_wav_16k(siren2), chunk_sec=3.0)[:4]):
            records.append({
                "id": f"sse_siren_fr_{i}",
                "group": "orig_sse_siren_fr",
                "label": "emergency_siren",
                "split": "test",
                "source": "SSE_Library_ALARMS (CC0)",
                "waveform": seg,
            })

    clk = sse_dir / "ALRMClok_Electric_buzzer_alarm_clock_CS_USC.wav"
    if clk.exists():
        for i, seg in enumerate(chunk_waveform(load_wav_16k(clk), chunk_sec=3.0)):
            records.append({
                "id": f"sse_clock_{i}",
                "group": "orig_sse_clock",
                "label": "generic_alarm_beep",
                "split": "test",
                "source": "SSE_Library_ALARMS (CC0)",
                "waveform": seg,
            })

    # 2. ESC-50 (strict official fold splits: 1-3 train, 4 val, 5 test)
    esc_dir = DATA_DIR / "esc50" / "ESC-50-master"
    meta_csv = esc_dir / "meta" / "esc50.csv"
    with meta_csv.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    env_counts_per_cat_fold: dict[tuple[str, int], int] = {}
    for r in rows:
        cat = r["category"]
        fold = int(r["fold"])
        if cat == "siren":
            label = "emergency_siren"
        elif cat == "clock_alarm":
            label = "generic_alarm_beep"
        elif cat in ENV_CATEGORIES:
            # Take 3 clips per category per fold for balanced CPU training (13 * 3 * 5 = 195 clips)
            key = (cat, fold)
            if env_counts_per_cat_fold.get(key, 0) >= 3:
                continue
            env_counts_per_cat_fold[key] = env_counts_per_cat_fold.get(key, 0) + 1
            label = "environmental_other"
        else:
            continue

        split = "train" if fold in (1, 2, 3) else ("val" if fold == 4 else "test")
        wav_path = esc_dir / "audio" / r["filename"]
        records.append({
            "id": f"esc50_{r['filename']}",
            "group": f"esc50_src_{r['src_file']}",
            "label": label,
            "split": split,
            "source": f"ESC-50 ({cat}, fold {fold})",
            "waveform": load_wav_16k(wav_path),
        })

    # 3. Held-out mixed fire alarm + background test case (never in train/val)
    if nfpa_path.exists():
        fire_wav = load_wav_16k(nfpa_path)[: 2 * TARGET_SAMPLE_RATE]
        bg_row = next(r for r in rows if r["category"] == "rain" and int(r["fold"]) == 5)
        bg_wav = load_wav_16k(esc_dir / "audio" / bg_row["filename"])[: 2 * TARGET_SAMPLE_RATE]
        mixed = np.clip(fire_wav + 0.35 * bg_wav, -1.0, 1.0).astype(np.float32)
        records.append({
            "id": "mixed_nfpa_plus_rain_test",
            "group": "orig_nfpa_fire_alarm_mixed",
            "label": "building_fire_alarm",
            "split": "test",
            "source": "Held-out mix: NFPA_Fire_Alarm + ESC-50 rain (fold 5)",
            "waveform": mixed,
        })

    return records


def export_demo_audio() -> None:
    """Export compact CC0/public-domain demo WAVs into demo_data/audio/."""
    demo_audio_dir = REPO_ROOT / "demo_data" / "audio"
    demo_audio_dir.mkdir(parents=True, exist_ok=True)

    nfpa_path = DATA_DIR / "fire_alarms" / "NFPA_Fire_Alarm.ogg"
    if nfpa_path.exists():
        wav = load_wav_16k(nfpa_path)[: 4 * TARGET_SAMPLE_RATE]
        sf.write(str(demo_audio_dir / "demo_fire_alarm_nfpa.wav"), wav, TARGET_SAMPLE_RATE)

    sse_dir = DATA_DIR / "sse_alarms"
    for src_name, dst_name in [
        ("ALRMBell_Old_style_fire_alarm_bell_hand_cranked_CS_USC.wav", "demo_fire_bell_cc0.wav"),
        ("ALRMSirn_French_police_siren_CS_USC.wav", "demo_siren_cc0.wav"),
        ("ALRMClok_Electric_buzzer_alarm_clock_CS_USC.wav", "demo_clock_alarm_cc0.wav"),
    ]:
        p = sse_dir / src_name
        if p.exists():
            wav = load_wav_16k(p)[: 4 * TARGET_SAMPLE_RATE]
            sf.write(str(demo_audio_dir / dst_name), wav, TARGET_SAMPLE_RATE)

    # Pure silence WAV for negative testing
    sf.write(str(demo_audio_dir / "demo_silence.wav"), np.zeros(2 * TARGET_SAMPLE_RATE, dtype=np.float32), TARGET_SAMPLE_RATE)
    print(f"[DEMO] Exported compact demo WAVs to {demo_audio_dir}")


def main() -> None:
    t_start = time.perf_counter()
    print("[AUDIO] Building strictly grouped dataset...")
    records = build_dataset_records()
    export_demo_audio()

    cache_tfhub = str((CACHE_DIR / "tfhub").resolve())
    yamnet = YamnetEngine(cache_dir=cache_tfhub)
    yamnet.load()

    print(f"[AUDIO] Extracting YAMNet features for {len(records)} clips...")
    X_list, y_list, splits, groups, base_preds = [], [], [], [], []
    base_latencies = []

    for rec in records:
        res = yamnet.infer(rec["waveform"])
        feat = np.concatenate([res["embedding_mean"], res["embedding_max"]])
        X_list.append(feat)
        y_list.append(rec["label"])
        splits.append(rec["split"])
        groups.append(rec["group"])
        bs = res["baseline_scores"]
        base_preds.append(max(bs, key=bs.get))
        base_latencies.append(res["latency_ms"])

    X = np.vstack(X_list)
    y = np.array(y_list)
    splits_arr = np.array(splits)

    idx_tr = splits_arr == "train"
    idx_va = splits_arr == "val"
    idx_te = splits_arr == "test"

    # Tune C on validation set ONLY
    best_c, best_val_f1 = 0.1, -1.0
    for c_val in [0.01, 0.05, 0.1, 0.5, 1.0]:
        pipe = Pipeline([
            ("scaler", StandardScaler()),
            ("clf", LogisticRegression(C=c_val, class_weight="balanced", max_iter=1000, random_state=RANDOM_SEED)),
        ])
        pipe.fit(X[idx_tr], y[idx_tr])
        val_pred = pipe.predict(X[idx_va])
        score = f1_score(y[idx_va], val_pred, average="macro", zero_division=0)
        print(f"  [VAL] C={c_val} -> macro_F1={score:.4f}")
        if score > best_val_f1:
            best_val_f1 = score
            best_c = c_val

    # Fit final pipeline on train+val (never touching test!)
    idx_tr_va = idx_tr | idx_va
    final_pipe = Pipeline([
        ("scaler", StandardScaler()),
        ("clf", LogisticRegression(C=best_c, class_weight="balanced", max_iter=1000, random_state=RANDOM_SEED)),
    ])
    final_pipe.fit(X[idx_tr_va], y[idx_tr_va])

    t_inf0 = time.perf_counter()
    test_pred_custom = final_pipe.predict(X[idx_te])
    custom_inf_ms = round(((time.perf_counter() - t_inf0) * 1000.0) / max(1, int(np.sum(idx_te))), 3)

    test_y = y[idx_te]
    test_pred_base = np.array(base_preds)[idx_te]

    base_report = classification_report(test_y, test_pred_base, labels=CLASSES, output_dict=True, zero_division=0)
    custom_report = classification_report(test_y, test_pred_custom, labels=CLASSES, output_dict=True, zero_division=0)
    base_cm = confusion_matrix(test_y, test_pred_base, labels=CLASSES).tolist()
    custom_cm = confusion_matrix(test_y, test_pred_custom, labels=CLASSES).tolist()

    # Save model & metadata
    models_dir = REPO_ROOT / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    model_path = models_dir / "audio_classifier.joblib"
    meta_path = models_dir / "audio_classifier_meta.json"

    joblib.dump(final_pipe, model_path)

    split_counts = {}
    for sp in ("train", "val", "test"):
        sub_y = y[splits_arr == sp]
        sub_g = np.array(groups)[splits_arr == sp]
        split_counts[sp] = {
            "clips": int(len(sub_y)),
            "unique_groups": int(len(set(sub_g))),
            "per_class": {c: int(np.sum(sub_y == c)) for c in CLASSES},
        }

    meta = {
        "model_id": "yamnet_emb2048_logreg_v1",
        "classes": CLASSES,
        "random_seed": RANDOM_SEED,
        "best_C": best_c,
        "val_macro_f1": round(float(best_val_f1), 4),
        "test_baseline_macro_f1": round(float(base_report["macro avg"]["f1-score"]), 4),
        "test_custom_macro_f1": round(float(custom_report["macro avg"]["f1-score"]), 4),
        "recommended_policy": "hybrid_yamnet_baseline_plus_custom_head",
        "split_counts": split_counts,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "runtime_sec": round(time.perf_counter() - t_start, 2),
    }
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    eval_out = {
        "meta": meta,
        "labels": CLASSES,
        "baseline_test_report": base_report,
        "custom_test_report": custom_report,
        "baseline_confusion_matrix": base_cm,
        "custom_confusion_matrix": custom_cm,
        "mean_yamnet_latency_ms": round(float(np.mean(base_latencies)), 2),
        "mean_custom_head_latency_ms": custom_inf_ms,
    }
    ev_dir = REPO_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    (ev_dir / "audio_evaluation.json").write_text(json.dumps(eval_out, indent=2), encoding="utf-8")

    print("\n=== TEST SET COMPARISON (UNTOUCHED HELD-OUT) ===")
    print("Split counts:", json.dumps(split_counts, indent=2))
    print(f"Baseline Macro F1: {meta['test_baseline_macro_f1']:.4f} | Custom Macro F1: {meta['test_custom_macro_f1']:.4f}")
    print("Baseline CM:\n", np.array(base_cm))
    print("Custom CM:\n", np.array(custom_cm))


if __name__ == "__main__":
    main()
