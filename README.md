# EcoDialogue

A hybrid LLM and machine learning framework for explainable personal carbon footprint estimation and reduction.
BSc Computer Science final year project, University of West London, 2026/27.

**Principle:** the LLM handles language, code handles numbers. All outputs are modelled estimates, not measured emissions.

## Layout
| Path | Purpose |
|---|---|
| `backend/app/` | FastAPI app. `schema.py` is the strict extraction schema (phase 1) |
| `backend/tests/` | pytest tests |
| `frontend/` | React + Chart.js dashboard (phase 3) |
| `notebooks/` | Google Colab training notebooks for Model A and B (phase 2) |
| `models/` | Local copies of trained models. `.joblib` files are git-ignored (stored in Supabase Storage) |
| `eval/` | Studies A, B and C |
| `data/raw`, `data/processed` | Datasets. Raw data is git-ignored; re-download with `scripts/` |
| `scripts/` | Download and audit scripts |
| `docs/` | Data audits, ethics, literature notes |

Everything runs locally (no Docker). Supabase is the only hosted part (Postgres + Storage).

## Setup
```
py -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python scripts/download_d1.py
pytest backend/tests
```

## Status
Phase 1 (Oct to Nov 2026): D1 audited, extraction schema drafted and tested. D2 not yet obtained. See `docs/`.
