# backend/app/db

- `store.py` `SupabaseStore`: saves chat turns, full analyses (profile, prediction, scenarios, advice attempts), deletes a session (cascade), logs evaluation runs, pings. Talks to PostgREST with the service-role key, server side only. Best effort: a database failure is logged and counted (`persist_error ...` in `GET /metrics`), never shown to the user, and writes run as background tasks so users never wait for the database. Session ids that are not uuids are not stored. `ECODIALOGUE_PERSIST=0` switches it off (tests and benchmarks always do).
