# database

Supabase (hosted Postgres + Storage) is the only hosted part of the project. Project: `bbzkbiukqtrepstkwusl.supabase.co`. Keys are in `.env` (git-ignored); never commit them.

## Migrations
- `0001_init.sql` **run, confirmed live (2026-10-27)**: 8 tables, row-level security on every table, cascade deletion, no personal-data columns. Live checks: all tables exist; the anon key reads no user data and is refused writes (HTTP 401, error 42501).
- `0002_seed_emission_factors.sql` 109 factors, generated from the CSV by `scripts/make_seed_sql.py`. **Run it in the Supabase SQL editor** (no key needed); safe to re-run.
- `0003` (to write) the `vehicles` table from D2, once Model B is built.

## Check everything
`python scripts/check_supabase.py` verifies tables, RLS, the service-role key, the seed, a full save-read-delete round trip through the real store code, and the cascade; prints latency; never prints keys. `python scripts/sync_models_to_storage.py` uploads the trained models to a private bucket and verifies hashes; `python scripts/sync_eval_runs.py` copies all results into `eval_runs`.

## Status
The service-role key supplied on 2026-10-27 was rejected by Supabase ("Invalid API key"; its payload names no project or role, so it was probably mistyped). Re-copy it from Project Settings -> API -> service_role, put it in `.env`, then run the three scripts above. Until then the app runs without persistence (sessions in memory).
