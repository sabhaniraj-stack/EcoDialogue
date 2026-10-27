# scripts

- `download_d1.py` downloads D1 from Kaggle into `data/raw/`
- `audit_d1.py` prints a data audit report for D1

Run from the repo root.
- `prepare_model_a.py` runs the Model A pre-training pipeline: clean, split, fit encoder on train, sanity checks, writes `models/model_a/feature_schema.json` and `data/processed/model_a_split.json`
- `train_model_a.py` trains and compares the mean baseline, Ridge, Random Forest and XGBoost (5-fold CV on train), scores the test set once, runs the ablation and SHAP, saves `models/model_a/model_a.joblib` and `eval/study_a/results.*` (about 2 minutes)
- `download_real_data.py` downloads RECS 2020 and NHTS 2022 (public) into `data/raw/`
- `train_real_models.py` trains and compares the three real-data models (about 15 minutes), saves `models/model_a/<task>.joblib` and `eval/study_a/real/results.*`
- `build_emission_factors.py` extracts the curated factors from the DESNZ 2026 spreadsheet into `backend/app/data/emission_factors.csv` (needs `data/raw/desnz2026_flat.xlsx`)
- `benchmark.py --step "label"` measures accuracy, speed, weight, features, memory, tests and code size and appends to `eval/benchmarks/history.jsonl`. Run after every step.
- `uk_validation.py` estimates the UK calibration factors and runs the independent checks; writes `backend/app/data/uk_calibration.json` and `eval/uk_validation/results.md`
- Study B and C runs live in `eval/` (`eval/study_b/run_study_b.py`, `eval/study_c/checker_benchmark.py`)
- `audit_d2.py` audit of D2 (US EPA fuel economy data), writes `data/raw/d2_vehicles.csv`
- `make_seed_sql.py` generates `database/migrations/0002_seed_emission_factors.sql`
- `check_supabase.py` live check of the Supabase project (tables, RLS, key, seed, round trip, cascade, latency)
- `sync_models_to_storage.py` uploads or pulls the trained models (private bucket, hash-verified); `sync_eval_runs.py` copies all results into `eval_runs`
- `make_frontend_fixtures.py` real API responses for the frontend tests
- `e2e_smoke.py` the whole journey through the real servers with latency; `ui_check.py [--prod]` the real-browser check (phone and desktop, light and dark); `screenshot_ui.py` quick screenshots. These start their own servers and stop only those.
