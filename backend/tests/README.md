# backend/tests

pytest tests. Run from the repo root: `pytest backend/tests`.

- `test_schema.py` schema validation, missing-field logic, and that real D1 rows validate (needs `scripts/download_d1.py` first)
- `test_api.py` health check, incomplete-profile rejection, 501 placeholders
