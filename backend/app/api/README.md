# backend/app/api

HTTP endpoints (FastAPI). All tested with a fake LLM, so they run without a key.

| Endpoint | What it does |
|---|---|
| `POST /chat` | the user's words -> LLM extraction -> validation -> answers so far, warnings, next questions. 503 with a way forward if no `DEEPSEEK_API_KEY` |
| `POST /profile` | the same answers sent directly as fields (the form path; also works with no LLM key) |
| `POST /confirm` | after the user confirms: full analysis (models, footprint, SHAP drivers, 13 scenarios) plus number-checked advice. 404 unknown session, 422 with the missing fields |
| `POST /scenario` | change some answers, compare with the confirmed footprint |
| `GET /questions` | all 38 questions (field, group, required, text) for building a form |
| `GET /metrics` | latency p50/p95/max per endpoint since start |
| `GET /health` | status, whether an LLM key is configured, number of sessions |
| `DELETE /session/{id}` | delete everything held for a session |

Every response carries `timings_ms`, and every HTTP response has an `X-Process-Time-ms` header. `deps.py` holds the LLM dependency (overridden in tests) and the deterministic chat reply.

Persistence: `/confirm` and `/chat` save to Supabase in the background when a key is configured (response field `persistence`: queued or off); `DELETE /session/{id}` also deletes the database rows (`database_delete`). `GET /health` reports `warmup_ms`, the time the start-up warm-up took (models loaded, SHAP explainers built, one full analysis run).
