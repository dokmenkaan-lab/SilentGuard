"""Train and evaluate WESAD Random Forest with strict Leave-One-Subject-Out CV."""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import balanced_accuracy_score, classification_report, confusion_matrix, f1_score

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from backend.app.biometrics.features import FEATURE_NAMES, extract_window_features  # noqa: E402

DATA_DIR = Path(os.environ.get("DATA_DIR", str(REPO_ROOT.parent / "silentguard_data"))).resolve()
RANDOM_SEED = 42


def export_demo_replay(df: pd.DataFrame) -> None:
    """Export compact anonymized replay windows for 3 subjects into demo_data/wesad_replay.json."""
    demo_dir = REPO_ROOT / "demo_data"
    demo_dir.mkdir(parents=True, exist_ok=True)
    subjects = ["2", "10", "14"]
    replay: dict[str, list[dict]] = {}

    for subj in subjects:
        sub_df = df[df["user"] == subj]
        selected = []
        # Take up to 12 baseline (1), 12 stress (2), 8 amusement (3) windows in order
        for lbl, limit in [(1, 12), (2, 12), (3, 8)]:
            part = sub_df[sub_df["stress"] == lbl].iloc[:limit]
            for idx, row in part.iterrows():
                selected.append({
                    "window_index": int(idx),
                    "subject_id": f"S{subj}",
                    "wesad_label_code": int(row["stress"]),
                    "wesad_label_name": {1: "baseline", 2: "stress", 3: "amusement"}[int(row["stress"])],
                    "eda": [round(float(v), 4) for v in row["eda"]],
                    "bvp": [round(float(v), 4) for v in row["bvp"]],
                    "acc_x": [round(float(v), 4) for v in row["acc_x"]],
                    "acc_y": [round(float(v), 4) for v in row["acc_y"]],
                    "acc_z": [round(float(v), 4) for v in row["acc_z"]],
                    "temp": [round(float(v), 4) for v in row["temp"]],
                })
        replay[f"S{subj}"] = selected

    out_path = demo_dir / "wesad_replay.json"
    out_path.write_text(json.dumps({"provenance": "WESAD (wesad_4_3_120.parquet, 4s wrist windows)", "subjects": replay}), encoding="utf-8")
    print(f"[DEMO] Exported compact WESAD replay ({out_path.stat().st_size / 1e3:.1f} KB)")


def main() -> None:
    t0 = time.perf_counter()
    parquet_path = DATA_DIR / "wesad" / "wesad_4_3_120.parquet"
    df = pd.read_parquet(parquet_path)
    print(f"[WESAD] Loaded {len(df)} windows across {df['user'].nunique()} subjects.")

    export_demo_replay(df)

    print("[WESAD] Extracting 19 features per window...")
    X = np.vstack([
        extract_window_features(r["eda"], r["bvp"], r["acc_x"], r["acc_y"], r["acc_z"], r["temp"])
        for _, r in df.iterrows()
    ])
    # Binary target: 1 = WESAD stress (code 2), 0 = baseline/amusement (codes 1, 3)
    y = (df["stress"].to_numpy() == 2).astype(int)
    users = df["user"].to_numpy()
    unique_users = sorted(df["user"].unique().tolist(), key=lambda u: int(u))

    oof_preds = np.zeros_like(y)
    per_subject = []
    for subj in unique_users:
        te_mask = users == subj
        tr_mask = ~te_mask
        clf = RandomForestClassifier(
            n_estimators=120,
            max_depth=10,
            class_weight="balanced",
            random_state=RANDOM_SEED,
            n_jobs=-1,
        )
        clf.fit(X[tr_mask], y[tr_mask])
        preds = clf.predict(X[te_mask])
        oof_preds[te_mask] = preds
        bal_acc = balanced_accuracy_score(y[te_mask], preds)
        f1_m = f1_score(y[te_mask], preds, average="macro", zero_division=0)
        per_subject.append({
            "subject": f"S{subj}",
            "n_windows": int(np.sum(te_mask)),
            "stress_windows": int(np.sum(y[te_mask] == 1)),
            "balanced_accuracy": round(float(bal_acc), 4),
            "macro_f1": round(float(f1_m), 4),
        })
        print(f"  [LOSO S{subj}] bal_acc={bal_acc:.4f} | macro_f1={f1_m:.4f}")

    # Majority baseline (all 0 = non-stress)
    maj_preds = np.zeros_like(y)
    maj_bal_acc = balanced_accuracy_score(y, maj_preds)
    maj_macro_f1 = f1_score(y, maj_preds, average="macro", zero_division=0)

    loso_bal_acc = balanced_accuracy_score(y, oof_preds)
    loso_macro_f1 = f1_score(y, oof_preds, average="macro", zero_division=0)
    loso_report = classification_report(y, oof_preds, target_names=["non_stress", "stress"], output_dict=True, zero_division=0)
    loso_cm = confusion_matrix(y, oof_preds, labels=[0, 1]).tolist()

    # Refit final model on all 15 subjects for runtime replay inference
    final_clf = RandomForestClassifier(
        n_estimators=120,
        max_depth=10,
        class_weight="balanced",
        random_state=RANDOM_SEED,
        n_jobs=-1,
    )
    final_clf.fit(X, y)

    models_dir = REPO_ROOT / "models"
    models_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump(final_clf, models_dir / "wesad_rf.joblib")

    meta = {
        "model_id": "wesad_rf_19feat_v1",
        "feature_names": FEATURE_NAMES,
        "window_sec": 4.0,
        "hop_sec": 3.0,
        "random_seed": RANDOM_SEED,
        "n_subjects": len(unique_users),
        "n_windows": int(len(df)),
        "loso_balanced_accuracy": round(float(loso_bal_acc), 4),
        "loso_macro_f1": round(float(loso_macro_f1), 4),
        "majority_baseline_balanced_accuracy": round(float(maj_bal_acc), 4),
        "majority_baseline_macro_f1": round(float(maj_macro_f1), 4),
        "final_model_refit_on_all_subjects": True,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "runtime_sec": round(time.perf_counter() - t0, 2),
    }
    (models_dir / "wesad_rf_meta.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")

    ev_dir = REPO_ROOT / "evidence"
    ev_dir.mkdir(parents=True, exist_ok=True)
    (ev_dir / "wesad_evaluation.json").write_text(
        json.dumps(
            {
                "meta": meta,
                "loso_classification_report": loso_report,
                "loso_confusion_matrix": loso_cm,
                "per_subject_loso": per_subject,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"\n[WESAD] LOSO Balanced Acc: {loso_bal_acc:.4f} (Baseline: {maj_bal_acc:.4f})")
    print(f"[WESAD] LOSO Macro F1:     {loso_macro_f1:.4f} (Baseline: {maj_macro_f1:.4f})")
    print("[WESAD] LOSO Confusion Matrix:\n", np.array(loso_cm))


if __name__ == "__main__":
    main()
