# Benchmark: C: (repeat run for noise check)

2026-10-27T13:32:37+00:00 UTC, commit e2fdfbe (uncommitted changes).
Machine: Windows-11-10.0.26200-SP0, 12 threads, 16.4 GB RAM, Python 3.14.5, scikit-learn 1.9.1, XGBoost 3.4.1.
Timings are for this machine; compare records from the same machine only.

## Models (held-out test split, recomputed from the saved files)

| Model | Algorithm | Test MAE | Test R2 | Reproduces saved results | Weight (MB) | Inputs | Encoded features | Trees / nodes | Load (ms) | Single-row p50 / p95 (ms) | Batch (rows/s) | Train time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| home_electricity | xgboost | 3320.6 | 0.5191 | yes | 1.201 | 27 | 82 | 500 / 24908 | 658.5 | 14.352 / 16.759 | 71,401 | 98.3 |
| home_other_fuel | xgboost | 4497.4 | 0.6895 | yes | 0.534 | 27 | 82 | 200 / 11134 | 7.7 | 14.302 / 15.943 | 85,928 | 93.9 |
| vehicle_miles | xgboost | 6326.6 | 0.0595 | yes | 0.587 | 11 | 39 | 500 / 7064 | 9.5 | 9.115 / 10.507 | 139,967 | 48.4 |

## Calculator and pipeline speed

- CO2 calculator (109 factors loaded): p50 0.026 ms, p95 0.027 ms, p99 0.031 ms over 5000 calls
- Home survey answers -> predicted kWh -> footprint: p50 27.422 ms, p95 30.29 ms

## Chat layer (schema, validator, feature builder)

- 38 questions (18 required, 20 optional), 15 cross-field validator rules

| Stage | p50 (ms) | p95 (ms) | p99 (ms) | calls |
|---|---|---|---|---|
| profile_parse | 0.004 | 0.004 | 0.004 | 2000 |
| lenient_parse_3_bad_fields | 0.02 | 0.02 | 0.022 | 1000 |
| validate | 0.001 | 0.002 | 0.002 | 3000 |
| follow_up | 0.003 | 0.003 | 0.003 | 3000 |
| to_home_profile | 0.003 | 0.003 | 0.004 | 3000 |
| to_footprint_inputs | 0.006 | 0.006 | 0.009 | 3000 |


## Full analysis of one household (validate, models, footprint, SHAP, scenarios), 40 runs

- Cold start (building the two SHAP explainers): 181.6 ms
- 13 scenarios defined, 13 apply to this household, 8 ranked; result object 10.8 KB

| Stage | p50 (ms) | p95 (ms) | max (ms) |
|---|---|---|---|
| validate | 0.01 | 0.01 | 0.02 |
| predict_and_footprint | 28.44 | 30.58 | 31.85 |
| drivers_shap | 57.9 | 62.76 | 63.06 |
| scenarios | 110.83 | 120.03 | 122.7 |
| display | 0.03 | 0.03 | 0.04 |
| total | 196.9 | 209.14 | 217.39 |
| SHAP explanation alone | 60.296 | 62.85 | - |


## Advice writing and the number check

- Template advice: 171 words, 17 numbers, checked against a pool of 29 valid numbers; the LLM would be shown 3.0 KB of JSON

| Stage | p50 (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| build_display | 0.014 | 0.014 | 0.015 |
| template_write | 0.008 | 0.008 | 0.009 |
| allowed_numbers_extract | 0.141 | 0.326 | 0.362 |
| number_check | 0.128 | 0.14 | 0.185 |
| explain_with_fake_llm | 0.307 | 0.342 | 0.396 |
| explain_template_only | 0.296 | 0.325 | 0.44 |

- Code: 46 Python files, 2452 code lines, 614 test lines, 36 READMEs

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

## Change since previous record (C: advice template, LLM wrapper with retry/fallback, number checker)

| Metric | Before | Now |
|---|---|---|
| home_electricity single-row p50 ms | 14.638 | 14.352 |
| home_electricity batch rows/s | 74651 | 71401 |
| home_other_fuel single-row p50 ms | 14.601 | 14.302 |
| home_other_fuel batch rows/s | 95219 | 85928 |
| vehicle_miles single-row p50 ms | 9.308 | 9.115 |
| vehicle_miles batch rows/s | 129702 | 139967 |
| calculator p50 ms | 0.018 | 0.026 |
| home->footprint p50 ms | 28.375 | 27.422 |
| analysis total p50 ms | 199.35 | 196.9 |
| analysis total p95 ms | 210.9 | 209.14 |
| SHAP explain p50 ms | 61.146 | 60.296 |
| cold SHAP build ms | 156.0 | 181.6 |
| tests passed | 127 | None |
