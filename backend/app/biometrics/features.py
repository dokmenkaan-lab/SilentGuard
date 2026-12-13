"""Shared physiological feature extraction for WESAD wrist windows."""
from __future__ import annotations

import numpy as np

FEATURE_NAMES = [
    "eda_mean",
    "eda_std",
    "eda_min",
    "eda_max",
    "eda_range",
    "eda_slope",
    "bvp_mean",
    "bvp_std",
    "bvp_min",
    "bvp_max",
    "bvp_iqr",
    "bvp_energy",
    "acc_mag_mean",
    "acc_mag_std",
    "acc_mag_max",
    "acc_mag_range",
    "temp_mean",
    "temp_std",
    "temp_slope",
]


def _linear_slope(arr: np.ndarray) -> float:
    if len(arr) < 2:
        return 0.0
    x = np.arange(len(arr), dtype=np.float64)
    x_mean = x.mean()
    denom = np.sum((x - x_mean) ** 2)
    if denom == 0:
        return 0.0
    return float(np.sum((x - x_mean) * (arr - arr.mean())) / denom)


def extract_window_features(
    eda: np.ndarray | list[float],
    bvp: np.ndarray | list[float],
    acc_x: np.ndarray | list[float],
    acc_y: np.ndarray | list[float],
    acc_z: np.ndarray | list[float],
    temp: np.ndarray | list[float],
) -> np.ndarray:
    """Extract 19 reproducible statistical features from a single WESAD wrist window."""
    eda_a = np.asarray(eda, dtype=np.float64)
    bvp_a = np.asarray(bvp, dtype=np.float64)
    ax = np.asarray(acc_x, dtype=np.float64)
    ay = np.asarray(acc_y, dtype=np.float64)
    az = np.asarray(acc_z, dtype=np.float64)
    temp_a = np.asarray(temp, dtype=np.float64)

    acc_mag = np.sqrt(ax ** 2 + ay ** 2 + az ** 2)
    bvp_q75, bvp_q25 = np.percentile(bvp_a, [75, 25])

    return np.array(
        [
            float(np.mean(eda_a)),
            float(np.std(eda_a)),
            float(np.min(eda_a)),
            float(np.max(eda_a)),
            float(np.max(eda_a) - np.min(eda_a)),
            _linear_slope(eda_a),
            float(np.mean(bvp_a)),
            float(np.std(bvp_a)),
            float(np.min(bvp_a)),
            float(np.max(bvp_a)),
            float(bvp_q75 - bvp_q25),
            float(np.mean(bvp_a ** 2)),
            float(np.mean(acc_mag)),
            float(np.std(acc_mag)),
            float(np.max(acc_mag)),
            float(np.max(acc_mag) - np.min(acc_mag)),
            float(np.mean(temp_a)),
            float(np.std(temp_a)),
            _linear_slope(temp_a),
        ],
        dtype=np.float32,
    )
