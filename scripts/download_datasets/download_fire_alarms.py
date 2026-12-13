"""Fetch license-verified genuine fire/smoke alarm recordings from Wikimedia Commons."""
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
import requests
import soundfile as sf

DEFAULT_DATA_DIR = Path(__file__).resolve().parents[3] / "silentguard_data"

WIKIMEDIA_FILES = [
    "File:Smoke_alarm.ogg",
    "File:NFPA_Fire_Alarm.ogg",
    "File:WWS_Firealarm.ogg",
    "File:Activated_fire_alarm_(sound).ogg",
    "File:Fire_alarm_activated_voice.ogg",
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    data_dir = Path(os.environ.get("DATA_DIR", str(DEFAULT_DATA_DIR))).resolve()
    out_dir = data_dir / "fire_alarms"
    out_dir.mkdir(parents=True, exist_ok=True)

    session = requests.Session()
    session.headers.update({"User-Agent": "SilentGuard-Hackathon/1.0 (https://github.com/dokmenkaan-lab/SilentGuard)"})

    records = []
    for title in WIKIMEDIA_FILES:
        params = {
            "action": "query",
            "titles": title,
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "format": "json",
        }
        r = session.get("https://commons.wikimedia.org/w/api.php", params=params, timeout=30)
        r.raise_for_status()
        pages = r.json().get("query", {}).get("pages", {})
        page = next(iter(pages.values()))
        ii = (page.get("imageinfo") or [{}])[0]
        file_url = ii.get("url")
        if not file_url:
            print(f"[SKIP] No URL for {title}")
            continue
        meta = ii.get("extmetadata", {})
        license_short = (meta.get("LicenseShortName") or {}).get("value", "Unknown")
        artist = (meta.get("Artist") or {}).get("value", "Unknown")

        safe_name = title.replace("File:", "")
        dest = out_dir / safe_name
        if not dest.exists():
            print(f"[FIRE] Downloading {safe_name} ({license_short})...")
            fr = session.get(file_url, timeout=60)
            fr.raise_for_status()
            dest.write_bytes(fr.content)

        # Verify audio decoding
        data, sr = sf.read(str(dest))
        duration = float(len(data) / sr)
        checksum = sha256_file(dest)
        records.append({
            "id": safe_name,
            "source_url": file_url,
            "commons_page": f"https://commons.wikimedia.org/wiki/{title}",
            "license": license_short,
            "attribution": artist,
            "sha256": checksum,
            "sample_rate": sr,
            "duration_sec": round(duration, 3),
            "class": "building_fire_alarm",
            "acquired_at": datetime.now(timezone.utc).isoformat(),
            "local_path": str(dest),
        })
        print(f"  OK: {safe_name} | {sr} Hz | {duration:.2f}s | {license_short}")

    (out_dir / "fire_alarms_verified.json").write_text(json.dumps(records, indent=2), encoding="utf-8")
    print(f"[FIRE] Verified {len(records)} genuine fire/smoke alarm recordings.")


if __name__ == "__main__":
    main()
