# database

Supabase (hosted Postgres + Storage) is the only hosted part of the project.

- `migrations/0001_init.sql` tables for sessions, messages, profiles (confirmed answers), predictions (full result object, timings, model versions), scenarios, advice (every advice text and its check attempts: the Study C data), emission_factors (public reference) and eval_runs. Row-level security is on for every table; there are no policies on user data, so only the backend (service role key) can read or write it. No names or contact details are stored; deleting a session cascades to everything under it.
- The `vehicles` table (dataset D2) is added in `0002` once D2 has been obtained and audited.

## Status
Written and checked (syntax parsed as Postgres, RLS on every table, no personal-data columns, emission_factors columns match the CSV: all in `backend/tests/test_extractor_and_study.py`). **Not yet run against a real Supabase project.** After the first run, check: the migration applies cleanly, `select * from sessions` from the anon key returns nothing, deleting a session removes its rows, and load `emission_factors.csv` into the factors table.

## Until Supabase exists
`backend/app/services/sessions.py` holds sessions in memory (lost on restart).
