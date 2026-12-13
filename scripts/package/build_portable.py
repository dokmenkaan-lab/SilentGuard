"""Allowlist-based portable packager for SilentGuard_Portable.zip."""
from __future__ import annotations

import hashlib
import os
import zipfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = REPO_ROOT.parent / "SilentGuard_Release"

ALLOWLIST_DIRS = [
    "backend",
    "frontend",
    "models",
    "demo_data",
    "docs",
    "evidence",
    "scripts/setup",
    "scripts/run",
    "scripts/package",
    "tests/unit",
    "tests/integration",
]

ALLOWLIST_FILES = [
    "README.md",
    "LICENSE",
    "THIRD_PARTY_NOTICES.md",
    "PLAN.md",
    "STATUS.md",
    "DECISIONS.md",
    ".env.example",
    "requirements.txt",
    "KURULUM.bat",
    "BASLAT.bat",
    "SISTEM_TESTI.bat",
    "INSTALLATION_GUIDE_TR.md",
]

EXCLUDE_PARTS = {"__pycache__", ".pytest_cache", ".venv", "node_modules"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".db", ".sqlite", ".log"}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def should_include(p: Path) -> bool:
    if any(part in EXCLUDE_PARTS for part in p.parts):
        return False
    if p.suffix.lower() in EXCLUDE_SUFFIXES:
        return False
    return True


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    zip_path = OUT_DIR / "SilentGuard_Portable.zip"
    if zip_path.exists():
        zip_path.unlink()

    added_files = []
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for rel in ALLOWLIST_FILES:
            p = REPO_ROOT / rel
            if p.exists() and p.is_file():
                zf.write(p, arcname=f"SilentGuard/{rel}")
                added_files.append((rel, p.stat().st_size))

        for rel_dir in ALLOWLIST_DIRS:
            d = REPO_ROOT / rel_dir
            if not d.exists():
                continue
            for p in sorted(d.rglob("*")):
                if p.is_file() and should_include(p):
                    rel_p = p.relative_to(REPO_ROOT).as_posix()
                    zf.write(p, arcname=f"SilentGuard/{rel_p}")
                    added_files.append((rel_p, p.stat().st_size))

    checksum = sha256_file(zip_path)
    (OUT_DIR / "SilentGuard_Portable.zip.sha256").write_text(f"{checksum}  SilentGuard_Portable.zip\n", encoding="utf-8")

    raw_bytes = sum(sz for _, sz in added_files)
    zip_bytes = zip_path.stat().st_size
    print(f"[PACKAGE] Created: {zip_path}")
    print(f"[PACKAGE] Files: {len(added_files)} | Uncompressed: {raw_bytes / 1e6:.2f} MB | ZIP: {zip_bytes / 1e6:.2f} MB")
    print(f"[PACKAGE] SHA-256: {checksum}")


if __name__ == "__main__":
    main()
