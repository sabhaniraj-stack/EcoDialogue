# backend/tests

pytest tests. Run from the repo root: `pytest backend/tests`.

- `test_schema.py` schema validation, missing-field logic, and that real D1 rows validate (needs `scripts/download_d1.py` first)
- `test_api.py` health check, incomplete-profile rejection, 501 placeholders
- `test_preprocessing.py` cleaning, split (80/20, disjoint, repeatable), encoder shapes (40 / 37 features), no NaN, no data-dependent state, and that a chat-schema profile encodes exactly like a training row
- `test_preprocessing.py` also checks that the saved Model A predicts sensibly from a chat-schema profile (skipped if the model file is missing)
- `test_real_data.py` no leaky features, target filters, disjoint repeatable splits, encoder handles unseen categories and missing numbers, codebook parsing, and saved models give plausible predictions (27 tests in total pass)
- `test_emissions.py` the calculator: factors checked by hand against DESNZ values, electric car not zero and within 2% of DESNZ, plug-in hybrid between petrol and electric, diet ordering, bad inputs rejected, totals add up, household division, every factor has a source
- `test_predictor_footprint.py` end to end: survey home -> predicted kWh -> footprint; unknown inputs rejected; missing inputs allowed (44 tests in total pass)
- UK calibration tests: factors are applied correctly, the calibration record is sane and still passes its independent checks (guard against regressions); the assumption text reflects the calibration flag (47 tests in total pass)
- `conftest.py` shared fixtures (a complete profile)
- `test_chat_layer.py` schema registry, lenient LLM parsing, conditional required fields, follow-up order, every validator rule, unit conversions, survey code bands, all emitted codes checked against the official codebook, end-to-end to a footprint (91 tests in total pass)
- `test_scenarios.py` SHAP additivity and grouping, UK scaling, plain-English labels, scenarios checked against hand calculation, heat pump assumptions, applicability rules, ranking, model-rerun cache, result object completeness (102 tests in total pass)
- `profile_sampler.py` random plausible complete profiles (used by tests and the Study C run)
- `test_advice.py` number matching rule, tokeniser, text numbers allowed, number words, template passes its own check on 30 random households, the LLM sees only the view, retry with feedback, persistent errors fall back, LLM failure does not crash (127 tests in total pass)
- `test_api.py` rewritten: every endpoint with a fake LLM, garbage and exceptions from the LLM, form path, cross-field error clearing, confirm/scenario/delete, metrics
- `test_extractor_and_study.py` prompt contents, JSON parsing variants, merge, extraction never raises, DeepSeek request shape (httpx faked), Study B scoring, seed descriptions validity, SQL syntax (Postgres parser), RLS on every table, no personal-data columns (164 tests in total pass)
- `test_store.py` the Supabase store with a fake database: request shapes, ids matching across tables, the key never in a stored body, failures swallowed and counted, invalid ids skipped, delete, eval-run logging, and wiring into the API (175 tests in total pass; frontend: 13 more with `npm test`)
