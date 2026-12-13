"""Download and verify ESC-50 dataset into DATA_DIR (outside repository)."""
import csv
import hashlib
import json
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

ESC50_URL = "https://github.com/karolpiczak/ESC-50/archive/refs/heads/master.zip"
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[3] / "silentguard_data"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 100_000_000:
        try:
            with zipfile.ZipFile(dest, "r") as zf:
                if zf.testzip() is None:
                    print(f"[ESC-50] Reusing verified archive: {dest} ({dest.stat().st_size / 1e6:.1f} MB)")
                    return
        except Exception:
            pass
    print(f"[ESC-50] Downloading from {url} -> {dest}")
    session = requests.Session()
    retries = Retry(total=5, backoff_factor=1.5, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retries))
    with session.get(url, stream=True, timeout=60, headers={"User-Agent": "SilentGuard/1.0"}) as resp:
        resp.raise_for_status()
        downloaded = 0
        with dest.open("wb") as out:
            for chunk in resp.iter_content(chunk_size=1024 * 1024):
                if not chunk:
                    continue
                out.write(chunk)
                downloaded += len(chunk)
                if downloaded % (50 * 1024 * 1024) < 1024 * 1024:
                    print(f"  downloaded {downloaded / 1e6:.1f} MB...")
    print(f"[ESC-50] Download complete: {dest.stat().st_size / 1e6:.1f} MB")


def main() -> None:
    data_dir = Path(os.environ.get("DATA_DIR", str(DEFAULT_DATA_DIR))).resolve()
    esc_dir = data_dir / "esc50"
    zip_path = esc_dir / "ESC-50-master.zip"
    extract_dir = esc_dir / "ESC-50-master"

    download_file(ESC50_URL, zip_path)
    checksum = sha256_file(zip_path)
    print(f"[ESC-50] Archive SHA-256: {checksum}")

    meta_csv = extract_dir / "meta" / "esc50.csv"
    if not meta_csv.exists():
        print(f"[ESC-50] Extracting to {esc_dir}...")
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(esc_dir)

    with meta_csv.open("r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    print(f"[ESC-50] Verified metadata rows: {len(rows)}")

    info = {
        "dataset": "ESC-50",
        "source_url": ESC50_URL,
        "license": "CC BY-NC 4.0 (Audio) / MIT (Code)",
        "creator": "Karol J. Piczak",
        "archive_path": str(zip_path),
        "archive_sha256": checksum,
        "archive_bytes": zip_path.stat().st_size,
        "num_rows": len(rows),
        "acquired_at": datetime.now(timezone.utc).isoformat(),
    }
    (esc_dir / "esc50_verified.json").write_text(json.dumps(info, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
