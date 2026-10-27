# Benchmark: B: per-user SHAP + scenario engine + pipeline

2026-10-27T13:21:20+00:00 UTC, commit 7172e9c (uncommitted changes).
Machine: Windows-11-10.0.26200-SP0, 12 threads, 16.4 GB RAM, Python 3.14.5, scikit-learn 1.9.1, XGBoost 3.4.1.
Timings are for this machine; compare records from the same machine only.

## Models (held-out test split, recomputed from the saved files)

| Model | Algorithm | Test MAE | Test R2 | Reproduces saved results | Weight (MB) | Inputs | Encoded features | Trees / nodes | Load (ms) | Single-row p50 / p95 (ms) | Batch (rows/s) | Train time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| home_electricity | xgboost | 3320.6 | 0.5191 | yes | 1.201 | 27 | 82 | 500 / 24908 | 1709.2 | 14.444 / 16.298 | 79,788 | 98.3 |
| home_other_fuel | xgboost | 4497.4 | 0.6895 | yes | 0.534 | 27 | 82 | 200 / 11134 | 7.3 | 14.324 / 15.728 | 77,800 | 93.9 |
| vehicle_miles | xgboost | 6326.6 | 0.0595 | yes | 0.587 | 11 | 39 | 500 / 7064 | 9.8 | 9.161 / 10.688 | 149,391 | 48.4 |

## Calculator and pipeline speed

- CO2 calculator (109 factors loaded): p50 0.026 ms, p95 0.029 ms, p99 0.036 ms over 5000 calls
- Home survey answers -> predicted kWh -> footprint: p50 27.996 ms, p95 30.332 ms

## Chat layer (schema, validator, feature builder)

- 38 questions (18 required, 20 optional), 15 cross-field validator rules

| Stage | p50 (ms) | p95 (ms) | p99 (ms) | calls |
|---|---|---|---|---|
| profile_parse | 0.004 | 0.004 | 0.006 | 2000 |
| lenient_parse_3_bad_fields | 0.02 | 0.02 | 0.025 | 1000 |
| validate | 0.001 | 0.002 | 0.002 | 3000 |
| follow_up | 0.003 | 0.003 | 0.022 | 3000 |
| to_home_profile | 0.003 | 0.003 | 0.005 | 3000 |
| to_footprint_inputs | 0.006 | 0.006 | 0.009 | 3000 |


## Full analysis of one household (validate, models, footprint, SHAP, scenarios), 40 runs

- Cold start (building the two SHAP explainers): 174.7 ms
- 13 scenarios defined, 13 apply to this household, 8 ranked; result object 9.5 KB

| Stage | p50 (ms) | p95 (ms) | max (ms) |
|---|---|---|---|
| validate | 0.01 | 0.01 | 0.01 |
| predict_and_footprint | 28.68 | 30.31 | 30.93 |
| drivers_shap | 60.09 | 62.18 | 63.03 |
| scenarios | 116.1 | 121.15 | 124.14 |
| total | 204.63 | 210.51 | 214.05 |
| SHAP explanation alone | 59.28 | 63.304 | - |

- Tests: 102 passed, 0 failed in 13.1 s
- Code: 44 Python files, 2130 code lines, 522 test lines, 36 READMEs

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

## Change since previous record (A: chat schema redesign + validator + feature builder)

| Metric | Before | Now |
|---|---|---|
| home_electricity single-row p50 ms | 14.565 | 14.444 |
| home_electricity batch rows/s | 77403 | 79788 |
| home_other_fuel single-row p50 ms | 14.398 | 14.324 |
| home_other_fuel batch rows/s | 78570 | 77800 |
| vehicle_miles single-row p50 ms | 9.249 | 9.161 |
| vehicle_miles batch rows/s | 141136 | 149391 |
| home->footprint p50 ms | 28.281 | 27.996 |
| tests passed | 91 | 102 |
| code lines | 1874 | 2130 |
| test lines | 438 | 522 |
