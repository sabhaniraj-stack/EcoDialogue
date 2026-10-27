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
About 50% complete against the proposal (my estimate; see `docs/report_log.md`). Built and tested (164 tests): real-data home-energy and vehicle-miles models, UK calibration, DESNZ CO2 calculator, 38-question chat schema with validator, per-household SHAP and 13 ranked scenarios, number-checked advice, LLM extractor (fake-tested), FastAPI endpoints with per-stage timings, database SQL, Study A, number-checker evaluation, Study B harness. Everything is benchmarked at every step (`eval/benchmarks/`).
Waiting on: a DeepSeek API key (live extraction and advice, Studies B and C), dataset D2 (Model B, vehicle engine), a Supabase project, Node.js (frontend), ethics approval (pilot).
