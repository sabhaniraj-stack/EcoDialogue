# backend/tests

pytest tests. Run from the repo root: `pytest backend/tests`.

- `test_schema.py` schema validation, missing-field logic, and that real D1 rows validate (needs `scripts/download_d1.py` first)
- `test_api.py` health check, incomplete-profile rejection, 501 placeholders
- `test_preprocessing.py` cleaning, split (80/20, disjoint, repeatable), encoder shapes (40 / 37 features), no NaN, no data-dependent state, and that a chat-schema profile encodes exactly like a training row
- `test_preprocessing.py` also checks that the saved Model A predicts sensibly from a chat-schema profile (skipped if the model file is missing)
- `test_real_data.py` no leaky features, target filters, disjoint repeatable splits, encoder handles unseen categories and missing numbers, codebook parsing, and saved models give plausible predictions (27 tests in total pass)
