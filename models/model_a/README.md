# models/model_a

- `feature_schema.json` written by `scripts/prepare_model_a.py`: seed, split sizes, input columns, encodings and vocabularies, the 40 (or 37 without Sex/Body Type) feature names, train numeric ranges, target stats.
- `model_a.joblib` written by `scripts/train_model_a.py`: a dict with the full pipeline (encoder + XGBoost), the 19 input columns, the model name and seed. Load with `joblib.load`, then `bundle["pipeline"].predict(DataFrame[bundle["input_columns"]])` gives kg CO2 per month. Git-ignored; the real copy goes to Supabase Storage.

Current model: XGBoost (learning rate 0.1, depth 3, 1500 trees). Results: `eval/study_a/results.md`.
