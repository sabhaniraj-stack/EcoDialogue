# models/model_a

Real-data component models (main), trained by `scripts/train_real_models.py`. Each `.joblib` is a dict: `pipeline` (encoder + XGBoost), `categorical`, `numeric` (input columns), `labels` (code -> text from the RECS codebook), `unit`, `model_name`, `train_numeric_range`. Predict with `bundle["pipeline"].predict(frame[categorical + numeric])`. Git-ignored; the real copies go to Supabase Storage.

| File | Predicts | Data |
|---|---|---|
| `home_electricity.joblib` | annual electricity, kWh | RECS 2020 |
| `home_other_fuel.joblib` | annual gas + propane + oil, kWh | RECS 2020 |
| `vehicle_miles.joblib` | annual miles of a vehicle (weak, R2 0.06) | NHTS 2022 |

Legacy synthetic comparison (not the main model): `model_a.joblib` and `feature_schema.json` (Kaggle D1, 19 fields).
Results: `eval/study_a/real/results.md`.
