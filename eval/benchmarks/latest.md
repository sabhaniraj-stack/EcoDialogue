# Benchmark: E (repeat, to separate noise from change)

2026-10-27T14:09:20+00:00 UTC, commit 3e87e0d (uncommitted changes).
Machine: Windows-11-10.0.26200-SP0, 12 threads, 16.4 GB RAM, Python 3.14.5, scikit-learn 1.9.1, XGBoost 3.4.1.
Timings are for this machine; compare records from the same machine only.

## Models (held-out test split, recomputed from the saved files)

| Model | Algorithm | Test MAE | Test R2 | Reproduces saved results | Weight (MB) | Inputs | Encoded features | Trees / nodes | Load (ms) | Single-row p50 / p95 (ms) | Batch (rows/s) | Train time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| home_electricity | xgboost | 3320.6 | 0.5191 | yes | 1.201 | 27 | 82 | 500 / 24908 | 1757.0 | 16.267 / 19.988 | 71,084 | 98.3 |
| home_other_fuel | xgboost | 4497.4 | 0.6895 | yes | 0.534 | 27 | 82 | 200 / 11134 | 7.8 | 16.647 / 21.004 | 44,985 | 93.9 |
| vehicle_miles | xgboost | 6326.6 | 0.0595 | yes | 0.587 | 11 | 39 | 500 / 7064 | 10.6 | 11.231 / 14.523 | 99,002 | 48.4 |

## Calculator and pipeline speed

- CO2 calculator (109 factors loaded): p50 0.022 ms, p95 0.029 ms, p99 0.035 ms over 5000 calls
- Home survey answers -> predicted kWh -> footprint: p50 32.867 ms, p95 38.069 ms

## Chat layer (schema, validator, feature builder)

- 38 questions (18 required, 20 optional), 15 cross-field validator rules

| Stage | p50 (ms) | p95 (ms) | p99 (ms) | calls |
|---|---|---|---|---|
| profile_parse | 0.005 | 0.005 | 0.007 | 2000 |
| lenient_parse_3_bad_fields | 0.023 | 0.024 | 0.073 | 1000 |
| validate | 0.002 | 0.002 | 0.003 | 3000 |
| follow_up | 0.003 | 0.003 | 0.003 | 3000 |
| to_home_profile | 0.004 | 0.005 | 0.006 | 3000 |
| to_footprint_inputs | 0.007 | 0.012 | 0.021 | 3000 |


## Full analysis of one household (validate, models, footprint, SHAP, scenarios), 40 runs

- Cold start (building the two SHAP explainers): 178.3 ms
- 13 scenarios defined, 13 apply to this household, 8 ranked; result object 10.8 KB

| Stage | p50 (ms) | p95 (ms) | max (ms) |
|---|---|---|---|
| validate | 0.01 | 0.01 | 0.07 |
| predict_and_footprint | 32.74 | 42.02 | 45.41 |
| drivers_shap | 66.31 | 76.76 | 82.59 |
| scenarios | 135.27 | 147.14 | 164.59 |
| display | 0.03 | 0.03 | 0.08 |
| total | 236.98 | 260.96 | 273.95 |
| SHAP explanation alone | 68.85 | 80.036 | - |


## Advice writing and the number check

- Template advice: 171 words, 17 numbers, checked against a pool of 29 valid numbers; the LLM would be shown 3.0 KB of JSON

| Stage | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| build_display | 0.013 | 0.016 | 0.023 |
| template_write | 0.011 | 0.012 | 0.014 |
| allowed_numbers_extract | 0.179 | 0.325 | 0.509 |
| number_check | 0.157 | 0.278 | 0.368 |
| explain_with_fake_llm | 0.382 | 0.584 | 0.979 |
| explain_template_only | 0.389 | 0.743 | 0.98 |


## HTTP API (in-process client, no network; LLM replaced by an instant fake)

| Endpoint | p50 (ms) | p95 (ms) | p99 (ms) | calls |
|---|---|---|---|---|
| health | 5.525 | 7.282 | 8.971 | 200 |
| questions | 9.025 | 11.888 | 13.842 | 200 |
| profile_form_full | 6.296 | 7.733 | 8.272 | 200 |
| chat_fake_llm_instant | 10.41 | 12.329 | 14.106 | 200 |
| confirm_full_analysis | 193.094 | 218.358 | 223.695 | 30 |
| scenario_what_if | 45.295 | 51.993 | 53.812 | 60 |

- Confirm response 11.4 KB; stage breakdown (ms) of one /confirm: validate 0.015, predict_and_footprint 36.166, drivers_shap 63.973, scenarios 57.84, display 0.026, total 158.079, advice 0.69, request_total 158.82
- Extraction prompt: 925 words (5465 characters) sent with every message; build 1.983 ms, parse 0.004 ms, whole extract with instant fake LLM 2.038 ms
- NOT measured: real LLM latency, token cost and live API errors (no DeepSeek key yet). A real /chat adds one LLM call; /confirm adds one only if the LLM writes the advice.


## Frontend (React + Chart.js)

- Production bundle: index-C40ddScm.css 3.9 KB (1.4 KB gzipped), index-DP_Nime4.js 296.3 KB (100.1 KB gzipped); 101.5 KB gzipped in total
- Real Chrome, production build, 4 runs (phone and desktop, light and dark): 0 failures; first paint 82.0 ms, page to form 997.5 ms, confirm click to results 370.0 ms, 4 requests, JS heap 5.1 MB, 2014.0 DOM nodes, sideways scrolling found: False
- Servers ready in 4.8 s; first /confirm 209.5 ms, warm 211.8 ms (through the proxy)

- Code: 61 Python files, 3502 code lines, 960 test lines, 37 READMEs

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

## Change since previous record (E: Supabase layer (store, SQL, scripts), D2 identified, React frontend + real-browser checks, start-up warm-up)

| Metric | Before | Now |
|---|---|---|
| home_electricity single-row p50 ms | 17.709 | 16.267 |
| home_electricity batch rows/s | 50203 | 71084 |
| home_other_fuel single-row p50 ms | 16.171 | 16.647 |
| home_other_fuel batch rows/s | 59737 | 44985 |
| vehicle_miles single-row p50 ms | 11.064 | 11.231 |
| vehicle_miles batch rows/s | 112291 | 99002 |
| calculator p50 ms | 0.024 | 0.022 |
| home->footprint p50 ms | 36.169 | 32.867 |
| analysis total p50 ms | 248.86 | 236.98 |
| analysis total p95 ms | 273.02 | 260.96 |
| SHAP explain p50 ms | 71.246 | 68.85 |
| cold SHAP build ms | 210.2 | 178.3 |
| number check p50 ms | 0.156 | 0.157 |
| API profile_form_full p50 ms | 6.118 | 6.296 |
| API confirm_full_analysis p50 ms | 200.144 | 193.094 |
| API scenario_what_if p50 ms | 46.247 | 45.295 |
| frontend tests passed | 13 | None |
| tests passed | 175 | None |
