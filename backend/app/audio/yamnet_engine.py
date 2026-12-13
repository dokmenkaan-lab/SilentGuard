"""Pretrained YAMNet engine (521-class baseline + 1024-D embeddings)."""
from __future__ import annotations

import csv
import ctypes
import os
import shutil
import tempfile
import time
from pathlib import Path
import numpy as np

YAMNET_HUB_URL = "https://tfhub.dev/google/yamnet/1"

# Exact AudioSet class names in YAMNet's 521-class ontology
FIRE_ALARM_CLASSES = {"Fire alarm", "Smoke detector, smoke alarm"}
SIREN_CLASSES = {
    "Siren",
    "Civil defense siren",
    "Police car (siren)",
    "Ambulance (siren)",
    "Fire engine, fire truck (siren)",
}
GENERIC_ALARM_CLASSES = {
    "Alarm",
    "Alarm clock",
    "Buzzer",
    "Beep, bleep",
    "Bell",
    "Telephone bell ringing",
    "Ringtone",
    "Timer",
}


def _windows_short_path(path: Path) -> str | None:
    """Convert a Windows Unicode path to its pure-ASCII 8.3 short path if supported."""
    if os.name != "nt":
        return str(path)
    try:
        buf = ctypes.create_unicode_buffer(1024)
        res = ctypes.windll.kernel32.GetShortPathNameW(str(path), buf, len(buf))
        if res and buf.value and buf.value.isascii():
            return buf.value
    except Exception:
        pass
    return None


def resolve_ascii_safe_cache_dir(preferred_dir: str | None) -> Path:
    """Return a writable, ASCII-safe cache directory for TensorFlow C++ gfile on Windows."""
    candidates: list[Path] = []
    if preferred_dir:
        candidates.append(Path(preferred_dir).resolve())
    candidates.append(Path("C:/Users/Public/SilentGuard_TFHub"))
    candidates.append(Path(tempfile.gettempdir()) / "SilentGuard_TFHub")

    for cand in candidates:
        try:
            cand.mkdir(parents=True, exist_ok=True)
            s = str(cand)
            if s.isascii():
                return cand
            short = _windows_short_path(cand)
            if short and short.isascii():
                return Path(short)
        except Exception:
            continue

    fallback = Path("C:/SilentGuard_TFHub")
    fallback.mkdir(parents=True, exist_ok=True)
    return fallback


class YamnetEngine:
    """Lazy-loading wrapper around Google's pretrained YAMNet SavedModel."""

    def __init__(self, cache_dir: str | None = None) -> None:
        self._cache_dir = cache_dir
        self._resolved_cache_dir: Path | None = None
        self._model = None
        self._class_names: list[str] = []
        self._load_error: str | None = None

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    @property
    def load_error(self) -> str | None:
        return self._load_error

    def load(self) -> None:
        if self._model is not None:
            return
        safe_cache = resolve_ascii_safe_cache_dir(self._cache_dir)
        self._resolved_cache_dir = safe_cache
        os.environ["TFHUB_CACHE_DIR"] = str(safe_cache)

        # Ensure temp dirs used during TFHub tar extraction are ASCII-safe on Windows
        for env_k in ("TMP", "TEMP", "TMPDIR"):
            cur_v = os.environ.get(env_k, "")
            if cur_v and not cur_v.isascii():
                short_tmp = _windows_short_path(Path(cur_v))
                if short_tmp:
                    os.environ[env_k] = short_tmp
                else:
                    os.environ[env_k] = str(safe_cache)

        try:
            import tensorflow as tf  # noqa: F401
            import tensorflow_hub as hub

            try:
                self._model = hub.load(YAMNET_HUB_URL)
            except Exception:
                # Retry once in a clean public ASCII cache if existing cache was corrupted/non-ASCII
                public_cache = Path("C:/Users/Public/SilentGuard_TFHub")
                if safe_cache != public_cache:
                    public_cache.mkdir(parents=True, exist_ok=True)
                    os.environ["TFHUB_CACHE_DIR"] = str(public_cache)
                    self._resolved_cache_dir = public_cache
                    self._model = hub.load(YAMNET_HUB_URL)
                else:
                    # Clear partial cache and retry once
                    shutil.rmtree(safe_cache, ignore_errors=True)
                    safe_cache.mkdir(parents=True, exist_ok=True)
                    self._model = hub.load(YAMNET_HUB_URL)

            class_map_path = self._model.class_map_path().numpy().decode("utf-8")
            with open(class_map_path, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                self._class_names = [row["display_name"] for row in reader]
            self._load_error = None
        except Exception as exc:
            self._load_error = str(exc)
            raise

    def infer(self, waveform_16k: np.ndarray) -> dict:
        """Run YAMNet on 16 kHz mono float32 waveform."""
        self.load()
        t0 = time.perf_counter()
        scores, embeddings, _ = self._model(waveform_16k.astype(np.float32))
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        scores_np = scores.numpy()  # (N_frames, 521)
        emb_np = embeddings.numpy()  # (N_frames, 1024)

        # Temporal aggregation: mean across frames, plus max frame score for short-clip sensitivity
        mean_scores = np.mean(scores_np, axis=0)
        max_scores = np.max(scores_np, axis=0)

        fire_idx = [i for i, n in enumerate(self._class_names) if n in FIRE_ALARM_CLASSES]
        siren_idx = [i for i, n in enumerate(self._class_names) if n in SIREN_CLASSES]
        generic_idx = [i for i, n in enumerate(self._class_names) if n in GENERIC_ALARM_CLASSES]

        fire_score = float(np.max(max_scores[fire_idx])) if fire_idx else 0.0
        siren_score = float(np.max(max_scores[siren_idx])) if siren_idx else 0.0
        generic_score = float(np.max(max_scores[generic_idx])) if generic_idx else 0.0
        env_score = float(max(0.0, 1.0 - max(fire_score, siren_score, generic_score)))

        top_indices = np.argsort(mean_scores)[::-1][:5]
        top_classes = [
            {
                "label": self._class_names[int(i)],
                "mean_score": round(float(mean_scores[int(i)]), 4),
                "max_score": round(float(max_scores[int(i)]), 4),
            }
            for i in top_indices
        ]

        return {
            "num_frames": int(scores_np.shape[0]),
            "embedding_mean": np.mean(emb_np, axis=0),
            "embedding_max": np.max(emb_np, axis=0),
            "baseline_scores": {
                "building_fire_alarm": round(fire_score, 4),
                "emergency_siren": round(siren_score, 4),
                "generic_alarm_beep": round(generic_score, 4),
                "environmental_other": round(env_score, 4),
            },
            "top_yamnet_classes": top_classes,
            "latency_ms": latency_ms,
        }
