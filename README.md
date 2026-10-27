# EcoDialogue

A hybrid LLM and machine learning framework for explainable personal carbon footprint estimation and reduction.
BSc Computer Science final year project, University of West London, 2026/27.

**Principle:** the LLM handles language, code handles numbers. All outputs are modelled estimates, not measured emissions.

Everything runs locally (no Docker). Supabase is the only hosted part (Postgres + Storage).

## Folders (each has its own README)
| Folder | Purpose |
|---|---|
| `backend/` | FastAPI server: `app/` (api, services incl. CO2 calculator, ml, data, db, schema) and `tests/` |
| `frontend/` | React + Chart.js app with tests and a real-browser check |
| `database/` | Supabase migrations (tables are live) |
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
About 55% complete against the proposal (my estimate; see `docs/report_log.md`). Built and tested: real-data home-energy and vehicle-miles models, UK calibration, DESNZ CO2 calculator, 38-question chat schema with validator, per-household SHAP and 13 ranked scenarios, number-checked advice, LLM extractor (fake-tested), FastAPI with per-stage timings and start-up warm-up, Supabase tables (live) and persistence code, React frontend (tested in a real browser at phone and desktop sizes), D2 identified and audited (US EPA fuel economy data), Studies A and C (checker), Study B harness. 175 backend tests and 13 frontend tests. Everything is benchmarked at every step (`eval/benchmarks/`).
Waiting on: a valid Supabase service-role key, a DeepSeek API key (live extraction and advice, Studies B and C), Model B (next, D2 is available), ethics approval (pilot).
