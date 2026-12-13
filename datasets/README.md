# Datasets Directory

Raw datasets and downloaded archives are stored **outside** this repository in `DATA_DIR` (configured via `.env`) so the repository stays clean, lightweight, and compliant with third-party licensing.

- `manifest.json` tracks every dataset and recording used in training, evaluation, and demo replay, including source URL, license, checksum, original recording ID, class, and split assignment.
- See `docs/DATASETS.md` for full acquisition instructions, licensing notes, and disk budget details.
