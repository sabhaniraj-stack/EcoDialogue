# database

Supabase (hosted Postgres + Storage) is the only hosted part of the project.

- `migrations/` SQL to create the tables (not written yet)

Planned Postgres tables: sessions, messages, profiles (confirmed), predictions, scenarios, vehicles (15,301 rows), emission_factors (DESNZ), eval_runs. Row-level security on, no names stored, deletion on request.
Planned Storage: datasets/, models/model_a.joblib, models/model_b.joblib, feature_schema.json, evaluation reports.
