# Benchmark: A: chat schema redesign + validator + feature builder

2026-10-27T13:17:35+00:00 UTC, commit ba38c27 (uncommitted changes).
Machine: Windows-11-10.0.26200-SP0, 12 threads, 16.4 GB RAM, Python 3.14.5, scikit-learn 1.9.1, XGBoost 3.4.1.
Timings are for this machine; compare records from the same machine only.

## Models (held-out test split, recomputed from the saved files)

| Model | Algorithm | Test MAE | Test R2 | Reproduces saved results | Weight (MB) | Inputs | Encoded features | Trees / nodes | Load (ms) | Single-row p50 / p95 (ms) | Batch (rows/s) | Train time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| home_electricity | xgboost | 3320.6 | 0.5191 | yes | 1.201 | 27 | 82 | 500 / 24908 | 1723.6 | 14.565 / 16.056 | 77,403 | 98.3 |
| home_other_fuel | xgboost | 4497.4 | 0.6895 | yes | 0.534 | 27 | 82 | 200 / 11134 | 8.3 | 14.398 / 16.611 | 78,570 | 93.9 |
| vehicle_miles | xgboost | 6326.6 | 0.0595 | yes | 0.587 | 11 | 39 | 500 / 7064 | 10.0 | 9.249 / 10.72 | 141,136 | 48.4 |

## Calculator and pipeline speed

- CO2 calculator (109 factors loaded): p50 0.026 ms, p95 0.027 ms, p99 0.031 ms over 5000 calls
- Home survey answers -> predicted kWh -> footprint: p50 28.281 ms, p95 30.439 ms

## Chat layer (schema, validator, feature builder)

- 38 questions (18 required, 20 optional), 15 cross-field validator rules

| Stage | p50 (ms) | p95 (ms) | p99 (ms) | calls |
|---|---|---|---|---|
| profile_parse | 0.004 | 0.004 | 0.004 | 2000 |
| lenient_parse_3_bad_fields | 0.02 | 0.02 | 0.024 | 1000 |
| validate | 0.001 | 0.002 | 0.002 | 3000 |
| follow_up | 0.003 | 0.003 | 0.003 | 3000 |
| to_home_profile | 0.003 | 0.003 | 0.005 | 3000 |
| to_footprint_inputs | 0.006 | 0.006 | 0.007 | 3000 |

- Tests: 91 passed, 0 failed in 12.2 s
- Code: 42 Python files, 1874 code lines, 438 test lines, 36 READMEs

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

## Change since previous record (docs and memory updated (no code change))

| Metric | Before | Now |
|---|---|---|
| home_electricity single-row p50 ms | 14.709 | 14.565 |
| home_electricity batch rows/s | 72491 | 77403 |
| home_other_fuel single-row p50 ms | 14.53 | 14.398 |
| home_other_fuel batch rows/s | 81281 | 78570 |
| vehicle_miles single-row p50 ms | 9.259 | 9.249 |
| vehicle_miles batch rows/s | 140419 | 141136 |
| calculator p50 ms | 0.018 | 0.026 |
| home->footprint p50 ms | 28.557 | 28.281 |
| tests passed | None | 91 |
| code lines | 1433 | 1874 |
| test lines | 311 | 438 |
