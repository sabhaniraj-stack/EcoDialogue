# backend/app

- `main.py` creates the FastAPI app, CORS, and `/health`
- `config.py` reads settings and keys from environment
- `schema.py` the strict extraction schema: 19 D1 fields plus optional car make/model/year (done, tested)
- `api/` HTTP endpoints
- `services/` one module per pipeline step
- `db/` Supabase access
- `ml/` Model A pre-training pipeline (cleaning, encoding, split)
- `legacy/` the old synthetic-data schema, kept for the comparison model only
- `schema.py` is now the REAL-data chat schema: 38 questions, one registry driving the model, questions and survey-variable mapping
