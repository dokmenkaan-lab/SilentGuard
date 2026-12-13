"""Core configuration for SilentGuard."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(REPO_ROOT / ".env")


@dataclass
class Settings:
    host: str = os.environ.get("SILENTGUARD_HOST", "127.0.0.1")
    port: int = int(os.environ.get("SILENTGUARD_PORT", "8000"))
    db_path: Path = Path(os.environ.get("SILENTGUARD_DB_PATH", str(REPO_ROOT / "silentguard.db")))
    cache_dir: Path = Path(os.environ.get("CACHE_DIR", str(REPO_ROOT.parent / "silentguard_cache")))
    models_dir: Path = Path(os.environ.get("SILENTGUARD_MODELS_DIR", str(REPO_ROOT / "models")))
    demo_data_dir: Path = Path(os.environ.get("SILENTGUARD_DEMO_DIR", str(REPO_ROOT / "demo_data")))
    evidence_dir: Path = Path(os.environ.get("SILENTGUARD_EVIDENCE_DIR", str(REPO_ROOT / "evidence")))
    frontend_dir: Path = Path(os.environ.get("SILENTGUARD_FRONTEND_DIR", str(REPO_ROOT / "frontend")))

    user_token: str = os.environ.get("SILENTGUARD_USER_TOKEN", "sg-user-demo-token")
    caregiver_token: str = os.environ.get("SILENTGUARD_CAREGIVER_TOKEN", "sg-caregiver-demo-token")
    research_token: str = os.environ.get("SILENTGUARD_RESEARCH_TOKEN", "sg-research-demo-token")

    response_timeout_sec: int = int(os.environ.get("SILENTGUARD_RESPONSE_TIMEOUT_SEC", "20"))
    alert_cooldown_sec: int = int(os.environ.get("SILENTGUARD_ALERT_COOLDOWN_SEC", "10"))
    fire_threshold: float = float(os.environ.get("SILENTGUARD_FIRE_ALARM_THRESHOLD", "0.45"))
    uncertain_threshold: float = float(os.environ.get("SILENTGUARD_UNCERTAIN_THRESHOLD", "0.25"))


def get_settings() -> Settings:
    return Settings()
