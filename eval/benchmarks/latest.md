# Benchmark: D: LLM extractor, API wired end to end, database SQL, Study B harness

2026-10-27T13:39:08+00:00 UTC, commit b729c66 (uncommitted changes).
Machine: Windows-11-10.0.26200-SP0, 12 threads, 16.4 GB RAM, Python 3.14.5, scikit-learn 1.9.1, XGBoost 3.4.1.
Timings are for this machine; compare records from the same machine only.

## Models (held-out test split, recomputed from the saved files)

| Model | Algorithm | Test MAE | Test R2 | Reproduces saved results | Weight (MB) | Inputs | Encoded features | Trees / nodes | Load (ms) | Single-row p50 / p95 (ms) | Batch (rows/s) | Train time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| home_electricity | xgboost | 3320.6 | 0.5191 | yes | 1.201 | 27 | 82 | 500 / 24908 | 1717.7 | 14.432 / 16.258 | 77,781 | 98.3 |
| home_other_fuel | xgboost | 4497.4 | 0.6895 | yes | 0.534 | 27 | 82 | 200 / 11134 | 8.9 | 14.255 / 15.943 | 79,697 | 93.9 |
| vehicle_miles | xgboost | 6326.6 | 0.0595 | yes | 0.587 | 11 | 39 | 500 / 7064 | 10.8 | 9.213 / 10.587 | 148,657 | 48.4 |

## Calculator and pipeline speed

- CO2 calculator (109 factors loaded): p50 0.026 ms, p95 0.028 ms, p99 0.031 ms over 5000 calls
- Home survey answers -> predicted kWh -> footprint: p50 27.887 ms, p95 29.55 ms

## Chat layer (schema, validator, feature builder)

- 38 questions (18 required, 20 optional), 15 cross-field validator rules

| Stage | p50 (ms) | p95 (ms) | p99 (ms) | calls |
|---|---|---|---|---|
| profile_parse | 0.004 | 0.004 | 0.006 | 2000 |
| lenient_parse_3_bad_fields | 0.019 | 0.02 | 0.03 | 1000 |
| validate | 0.001 | 0.002 | 0.002 | 3000 |
| follow_up | 0.003 | 0.003 | 0.004 | 3000 |
| to_home_profile | 0.003 | 0.003 | 0.005 | 3000 |
| to_footprint_inputs | 0.006 | 0.006 | 0.009 | 3000 |


## Full analysis of one household (validate, models, footprint, SHAP, scenarios), 40 runs

- Cold start (building the two SHAP explainers): 179.5 ms
- 13 scenarios defined, 13 apply to this household, 8 ranked; result object 10.8 KB

| Stage | p50 (ms) | p95 (ms) | max (ms) |
|---|---|---|---|
| validate | 0.01 | 0.01 | 0.01 |
| predict_and_footprint | 28.78 | 32.47 | 39.43 |
| drivers_shap | 60.8 | 63.69 | 73.73 |
| scenarios | 116.6 | 121.76 | 129.47 |
| display | 0.03 | 0.03 | 0.04 |
| total | 205.71 | 213.87 | 233.37 |
| SHAP explanation alone | 60.57 | 62.854 | - |


## Advice writing and the number check

- Template advice: 171 words, 17 numbers, checked against a pool of 29 valid numbers; the LLM would be shown 3.0 KB of JSON

| Stage | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| build_display | 0.014 | 0.014 | 0.018 |
| template_write | 0.012 | 0.012 | 0.014 |
| allowed_numbers_extract | 0.144 | 0.327 | 0.337 |
| number_check | 0.128 | 0.142 | 0.202 |
| explain_with_fake_llm | 0.308 | 0.322 | 0.36 |
| explain_template_only | 0.297 | 0.316 | 0.365 |


## HTTP API (in-process client, no network; LLM replaced by an instant fake)

| Endpoint | p50 (ms) | p95 (ms) | p99 (ms) | calls |
|---|---|---|---|---|
| health | 3.294 | 4.596 | 5.425 | 200 |
| questions | 3.376 | 4.408 | 5.323 | 200 |
| profile_form_full | 3.601 | 5.134 | 6.395 | 200 |
| chat_fake_llm_instant | 6.203 | 7.916 | 9.693 | 200 |
| confirm_full_analysis | 142.216 | 159.565 | 161.883 | 30 |
| scenario_what_if | 32.915 | 38.01 | 39.061 | 60 |

- Confirm response 11.4 KB; stage breakdown (ms) of one /confirm: validate 0.011, predict_and_footprint 30.432, drivers_shap 51.101, scenarios 51.333, display 0.028, total 132.962, advice 0.8, request_total 133.8
- Extraction prompt: 925 words (5465 characters) sent with every message; build 1.542 ms, parse 0.003 ms, whole extract with instant fake LLM 1.574 ms
- NOT measured: real LLM latency, token cost and live API errors (no DeepSeek key yet). A real /chat adds one LLM call; /confirm adds one only if the LLM writes the advice.

- Tests: 164 passed, 0 failed in 19.2 s
- Code: 51 Python files, 2802 code lines, 849 test lines, 36 READMEs

## UK calibration

```
{
 "electricity": {
  "factor": 0.5367,
  "ci": [
   0.493,
   0.5919
  ],
  "n": 345,
  "ofgem_gap_pct": 8.2,
  "mean_gap_pct": -15.3
 },
 "other_fuel": {
  "factor": 0.6037,
  "ci": [
   0.5749,
   0.6655
  ],
  "n": 345,
  "ofgem_gap_pct": 8.9,
  "mean_gap_pct": -7.0
 }
}
```

## Change since previous record (C: (repeat run for noise check))

| Metric | Before | Now |
|---|---|---|
| home_electricity single-row p50 ms | 14.352 | 14.432 |
| home_electricity batch rows/s | 71401 | 77781 |
| home_other_fuel single-row p50 ms | 14.302 | 14.255 |
| home_other_fuel batch rows/s | 85928 | 79697 |
| vehicle_miles single-row p50 ms | 9.115 | 9.213 |
| vehicle_miles batch rows/s | 139967 | 148657 |
| home->footprint p50 ms | 27.422 | 27.887 |
| analysis total p50 ms | 196.9 | 205.71 |
| analysis total p95 ms | 209.14 | 213.87 |
| SHAP explain p50 ms | 60.296 | 60.57 |
| cold SHAP build ms | 181.6 | 179.5 |
| template write p50 ms | 0.008 | 0.012 |
| tests passed | None | 164 |
| code lines | 2452 | 2802 |
| test lines | 614 | 849 |
