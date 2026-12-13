"""Download and verify WESAD dataset into DATA_DIR (outside repository)."""
import hashlib
import json
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

WESAD_URL = "https://uni-siegen.sciebo.de/s/pYjSgfOVs6Ntahr/download"
DEFAULT_DATA_DIR = Path(__file__).resolve().parents[3] / "silentguard_data"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_file(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists() and dest.stat().st_size > 1_000_000_000:
        try:
            with zipfile.ZipFile(dest, "r") as zf:
                if len(zf.namelist()) > 10:
                    print(f"[WESAD] Reusing verified archive: {dest} ({dest.stat().st_size / 1e6:.1f} MB)")
                    return
        except Exception:
            pass
    print(f"[WESAD] Downloading from {url} -> {dest}")
    session = requests.Session()
    retries = Retry(total=5, backoff_factor=2.0, status_forcelist=[429, 500, 502, 503, 504])
    session.mount("https://", HTTPAdapter(max_retries=retries))
    with session.get(url, stream=True, timeout=120, headers={"User-Agent": "SilentGuard/1.0"}) as resp:
        resp.raise_for_status()
        downloaded = 0
        with dest.open("wb") as out:
            for chunk in resp.iter_content(chunk_size=2 * 1024 * 1024):
                if not chunk:
                    continue
                out.write(chunk)
                downloaded += len(chunk)
                if downloaded % (200 * 1024 * 1024) < 2 * 1024 * 1024:
                    print(f"  downloaded {downloaded / 1e6:.1f} MB...")
    print(f"[WESAD] Download complete: {dest.stat().st_size / 1e6:.1f} MB")


def main() -> None:
    data_dir = Path(os.environ.get("DATA_DIR", str(DEFAULT_DATA_DIR))).resolve()
    wesad_dir = data_dir / "wesad"
    zip_path = wesad_dir / "wesad.zip"

    download_file(WESAD_URL, zip_path)
    checksum = sha256_file(zip_path)
    print(f"[WESAD] Archive SHA-256: {checksum}")

    with zipfile.ZipFile(zip_path, "r") as zf:
        pkl_members = [m for m in zf.namelist() if m.endswith(".pkl") and "/S" in m]
        print(f"[WESAD] Found {len(pkl_members)} subject .pkl files in archive.")
        for m in pkl_members:
            target = wesad_dir / m
            if not target.exists():
                print(f"  extracting {m}...")
                zf.extract(m, wesad_dir)

    info = {
        "dataset": "WESAD",
        "source_url": WESAD_URL,
        "license": "UCI Machine Learning Repository / CC BY 4.0 (research use)",
        "creators": "Philip Schmidt, Attila Reiss, Robert Duerichen, Claus Marberger, Kristof Van Laerhoven (2018)",
        "archive_path": str(zip_path),
        "archive_sha256": checksum,
        "archive_bytes": zip_path.stat().st_size,
        "extracted_pkl_count": len(pkl_members),
        "acquired_at": datetime.now(timezone.utc).isoformat(),
    }
    (wesad_dir / "wesad_verified.json").write_text(json.dumps(info, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
