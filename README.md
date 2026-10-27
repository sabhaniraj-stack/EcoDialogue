# EcoDialogue

A hybrid LLM and machine learning framework for explainable personal carbon footprint estimation and reduction.
BSc Computer Science final year project, University of West London, 2026/27.

**Principle:** the LLM handles language, code handles numbers. All outputs are modelled estimates, not measured emissions.

Everything runs locally (no Docker). Supabase is the only hosted part (Postgres + Storage).

## Folders (each has its own README)
| Folder | Purpose |
|---|---|
| `backend/` | FastAPI server: `app/` (api, services incl. CO2 calculator, ml, data, db, schema) and `tests/` |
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
python scripts/download_real_data.py
python scripts/train_real_models.py
pytest backend/tests
```
Copy `.env.example` to `.env` and fill in keys (never commit `.env`).

## Status
Phase 1 (Oct to Nov 2026): folder structure created. **Model A now uses real survey data** (not the synthetic Kaggle set): three XGBoost component models trained on RECS 2020 (home electricity R2 0.52, other fuel R2 0.69) and NHTS 2022 (vehicle miles, weak, R2 0.06). CO2 will be computed in code with DESNZ factors. Diet, flights, waste and shopping are rule-based. The synthetic D1 model is kept only as a comparison. **CO2 calculator built** (DESNZ 2026 factors, 109 in `backend/app/data/emission_factors.csv`; electric cars costed through electricity, not zero). **UK-calibrated** home energy (one factor per fuel; see `eval/uk_validation/`). 47 tests pass. Every step is benchmarked (`eval/benchmarks/latest.md`). Details: `docs/data_audit_real.md`, `eval/study_a/real/`.
D2 (vehicles, for Model B) is still not obtained.
