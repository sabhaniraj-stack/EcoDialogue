# EcoDialogue

A hybrid LLM and machine learning framework for explainable personal carbon footprint estimation and reduction.
BSc Computer Science final year project, University of West London, 2026/27.

**Principle:** the LLM handles language, code handles numbers. All outputs are modelled estimates, not measured emissions.

Everything runs locally (no Docker). Supabase is the only hosted part (Postgres + Storage).

## Folders (each has its own README)
| Folder | Purpose |
|---|---|
| `backend/` | FastAPI server: `app/` (api, services, db, schema) and `tests/` |
| `frontend/` | React + Chart.js dashboard (not started) |
| `database/` | Supabase table definitions (not written yet) |
| `notebooks/` | Colab training notebooks for Model A and B |
| `models/` | Trained models (`.joblib` git-ignored) |
| `eval/` | Studies A, B and C |
| `data/` | `raw/` (git-ignored) and `processed/` |
| `scripts/` | Download and audit scripts |
| `docs/` | Data audits, proposal PDFs, ethics, literature |

## Setup
```
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python scripts/download_d1.py
pytest backend/tests
```
Copy `.env.example` to `.env` and fill in keys (never commit `.env`).

## Status
Phase 1 (Oct to Nov 2026): folder structure created, D1 audited, extraction schema drafted, Model A pre-training pipeline built (clean, encode, split; 15 tests pass). No model trained yet. D2 not yet obtained.
