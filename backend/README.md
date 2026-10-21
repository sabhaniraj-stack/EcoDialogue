# backend

FastAPI server (Python, runs locally, no Docker). It will hold the whole pipeline: LLM extraction, validation, Model A prediction, SHAP and scenarios, vehicle engine, grounded advice and the number check.

- `app/` the application code
- `tests/` pytest tests

Run (once implemented): `uvicorn app.main:app --reload` from this folder. Keys come from `.env` (see `.env.example` in the repo root).
Rule: the LLM writes words, code computes every number.
