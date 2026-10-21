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
python scripts/prepare_model_a.py
python scripts/train_model_a.py
pytest backend/tests
```
Copy `.env.example` to `.env` and fill in keys (never commit `.env`).

## Status
Phase 1 (Oct to Nov 2026): folder structure created, D1 audited, extraction schema drafted, Model A trained and compared (XGBoost wins, test MAE 74.9 kg CO2/month, R2 0.990 on synthetic labels; see `eval/study_a/`). 16 tests pass. D2 not yet obtained, so Model B and the vehicle engine are blocked.
