# SilentGuard — Architecture & Engineering Decisions

All consequential decisions are recorded with rationale, alternatives considered, and student review status.

## DEC-001: Fresh Repository & Clean-Room Origin (2026-12-13)
- **Decision**: Initialize a brand-new repository `SilentGuard` with zero imported prior code, weights, or datasets.
- **Rationale**: BlindSpot Hackathon rules require work to be built after kickoff and disqualify undisclosed prior code.

## DEC-002: Track Selection — Wildcard (2026-12-13)
- **Decision**: Select the **Wildcard** track while noting alignment with *Bad defaults at scale*.
- **Rationale**: Inclusive closed-loop emergency notification does not fit narrow data-registry zones; Wildcard allows a direct, honest argument on Importance, Neglectedness, and Build.

## DEC-003: Frontend Stack — Semantic HTML5 / CSS3 / Vanilla JS (2026-12-13)
- **Decision**: Build the frontend using modular semantic HTML5, CSS3, and Vanilla ES6 JavaScript served by FastAPI, rather than React/Vite.
- **Rationale**: Environment inspection showed Node.js/npm is not installed on the target machine (`2026-12-13`). A zero-build HTML/CSS/JS frontend eliminates Node toolchain fragility, simplifies `SilentGuard_Portable.zip` for judges/clean-room Windows execution, and still supports full WCAG 2.2 AA practices, WebSockets, Web Audio API, and Playwright E2E testing.

## DEC-004: Python 3.13.17 Runtime (2026-12-13)
- **Decision**: Use the installed Python 3.13.17 with an isolated `.venv` and pinned `requirements.txt`.
- **Rationale**: Python 3.11 is not installed; TensorFlow 2.22.0, `tensorflow-hub` 0.16.1, `scikit-learn` 1.10.0, `fastapi` 0.168.0, and `playwright` 1.66.0 all publish Python 3.13 wheels.

## DEC-005: Disk & Bandwidth Budget (2026-12-13)
- **Decision**: Keep total external `DATA_DIR` + `CACHE_DIR` strictly under 4 GB (free disk is 27.14 GB on C:). Prefer targeted verified downloads (ESC-50 ~600 MB, curated CC0/CC-BY building fire alarms, compact WESAD subset or direct UCI download if feasible within budget) over multi-GB UrbanSound8K (~6 GB compressed + extracted).
- **Rationale**: Preserves system stability, avoids multi-hour downloads in a 24-hour hackathon, and keeps training reproducible.
