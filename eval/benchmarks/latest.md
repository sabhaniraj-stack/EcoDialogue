# Benchmark: docs and memory updated (no code change)

2026-10-27T13:05:21+00:00 UTC, commit 194d1c6 (uncommitted changes).
Machine: Windows-11-10.0.26200-SP0, 12 threads, 16.4 GB RAM, Python 3.14.5, scikit-learn 1.9.1, XGBoost 3.4.1.
Timings are for this machine; compare records from the same machine only.

## Models (held-out test split, recomputed from the saved files)

| Model | Algorithm | Test MAE | Test R2 | Reproduces saved results | Weight (MB) | Inputs | Encoded features | Trees / nodes | Load (ms) | Single-row p50 / p95 (ms) | Batch (rows/s) | Train time (s) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| home_electricity | xgboost | 3320.6 | 0.5191 | yes | 1.201 | 27 | 82 | 500 / 24908 | 1740.3 | 14.709 / 16.49 | 72,491 | 98.3 |
| home_other_fuel | xgboost | 4497.4 | 0.6895 | yes | 0.534 | 27 | 82 | 200 / 11134 | 8.0 | 14.53 / 16.209 | 81,281 | 93.9 |
| vehicle_miles | xgboost | 6326.6 | 0.0595 | yes | 0.587 | 11 | 39 | 500 / 7064 | 7.0 | 9.259 / 10.685 | 140,419 | 48.4 |

## Calculator and pipeline speed

- CO2 calculator (109 factors loaded): p50 0.018 ms, p95 0.027 ms, p99 0.031 ms over 5000 calls
- Home survey answers -> predicted kWh -> footprint: p50 28.557 ms, p95 30.502 ms
- Code: 38 Python files, 1433 code lines, 311 test lines, 35 READMEs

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

## Change since previous record (UK validation: home-energy calibration factors (elec x0.54, fuel x0.60))

| Metric | Before | Now |
|---|---|---|
| home_electricity single-row p50 ms | 14.62 | 14.709 |
| home_electricity batch rows/s | 88861 | 72491 |
| home_other_fuel single-row p50 ms | 14.436 | 14.53 |
| home_other_fuel batch rows/s | 78079 | 81281 |
| vehicle_miles single-row p50 ms | 9.296 | 9.259 |
| vehicle_miles batch rows/s | 144855 | 140419 |
| calculator p50 ms | 0.026 | 0.018 |
| home->footprint p50 ms | 28.311 | 28.557 |
| tests passed | 47 | None |
