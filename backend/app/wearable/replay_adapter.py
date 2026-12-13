"""Wearable adapter interface and WESAD recorded replay implementation."""
from __future__ import annotations

import json
from abc import ABC, abstractmethod
from pathlib import Path
from backend.app.biometrics.predictor import BiometricPredictor


class WearableAdapter(ABC):
    """Abstract interface for physiological wearable data sources."""

    @abstractmethod
    def list_subjects(self) -> list[dict]:
        """List available subjects/streams."""

    @abstractmethod
    def get_window(self, subject_id: str, index: int) -> dict:
        """Fetch a single physiological window and run model inference."""


class WesadReplayAdapter(WearableAdapter):
    """Replays real recorded WESAD Empatica E4 wrist windows from demo_data/wesad_replay.json."""

    def __init__(self, replay_path: Path, predictor: BiometricPredictor) -> None:
        self.replay_path = Path(replay_path)
        self.predictor = predictor
        self._data: dict = {"provenance": "unavailable", "subjects": {}}
        if self.replay_path.exists():
            self._data = json.loads(self.replay_path.read_text(encoding="utf-8"))

    def list_subjects(self) -> list[dict]:
        subjects = self._data.get("subjects", {})
        return [
            {
                "subject_id": sid,
                "window_count": len(windows),
                "provenance": self._data.get("provenance", "WESAD replay"),
                "connectivity_mode": "simulated_replay",
            }
            for sid, windows in subjects.items()
        ]

    def get_window(self, subject_id: str, index: int) -> dict:
        subjects = self._data.get("subjects", {})
        if subject_id not in subjects:
            raise KeyError(f"Subject '{subject_id}' not found in WESAD replay.")
        windows = subjects[subject_id]
        if not windows:
            raise ValueError(f"No replay windows for '{subject_id}'.")
        idx = index % len(windows)
        win = windows[idx]
        prediction = self.predictor.predict_window(win)
        return {
            "subject_id": subject_id,
            "window_index": idx,
            "total_windows": len(windows),
            "provenance": {
                "source": self._data.get("provenance"),
                "connectivity": "simulated_replay_not_live_watch",
                "recorded_ground_truth_label": win["wesad_label_name"],
                "note": "Recorded WESAD laboratory session; unrelated to acoustic alarm stream.",
            },
            "signals": {
                "eda_4hz": win["eda"],
                "bvp_64hz": win["bvp"],
                "acc_x_32hz": win["acc_x"],
                "acc_y_32hz": win["acc_y"],
                "acc_z_32hz": win["acc_z"],
                "temp_4hz": win["temp"],
            },
            "prediction": prediction,
        }
