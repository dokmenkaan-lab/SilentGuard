# SilentGuard — Portable Distribution Report

## Package Summary
- **Archive**: `SilentGuard_Portable.zip` (generated outside repo in `../SilentGuard_Release/`)
- **Package Size**: `1.85 MB` (77 allowlisted files, `5.89 MB` uncompressed)
- **SHA-256**: Recorded in `../SilentGuard_Release/SilentGuard_Portable.zip.sha256`
- **Excluded**: `.venv/`, `node_modules/`, raw datasets (`ESC-50`, `WESAD`, `SSE_Library_ALARMS`), `.db` files, `.env`, `__pycache__/`, `.git/`

## Installed Size & Network Requirements
- Fresh `.venv` installed size: `~1.4 GB` (primarily `tensorflow` 2.22.0 + `pyarrow` + `scipy` + `scikit-learn`).
- First run requires internet access for `pip install -r requirements.txt` and fetching pretrained YAMNet (`https://tfhub.dev/google/yamnet/1`) into `CACHE_DIR`. Not claimed as offline-capable without pre-populated wheel/TFHub caches.

## Clean-Room Verification
- **Location**: `C:\Users\kaand\SG_CR\SilentGuard` (separate directory, no access to original `.venv` or `silentguard_data`)
- **Commands**: `KURULUM.bat && SISTEM_TESTI.bat`
- **Result**: Exit code `0` — `5 passed, 2 warnings in 57.43s` (2026-12-13T14:15:25+03:00).
- **Windows Path Finding**: Extracting into a very deep path (`>100` chars) triggered Windows `MAX_PATH` (260-char) on a TensorFlow header file when Windows Long Paths was disabled; extracting to a short path (`C:\SilentGuard` / `C:\Users\kaand\SG_CR`) succeeded cleanly. Documented in `INSTALLATION_GUIDE_TR.md`.
