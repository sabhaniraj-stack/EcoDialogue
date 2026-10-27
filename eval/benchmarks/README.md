# eval/benchmarks

Measurements of the whole system at every step. Run after EVERY step:

    python scripts/benchmark.py --step "what changed"        (add --skip-tests for a quick run)

- `history.jsonl` one JSON record per run (append only): accuracy, speed, weight, features, memory, tests, code size, machine, git commit
- `latest.md` the newest record as a table, plus the change since the previous record

What is measured, per model: test accuracy recomputed from the saved files (MAE, MedAE, RMSE, R2) and whether it reproduces the saved results; file size (MB); input and encoded feature counts; trees and nodes; cold-load time and memory; single-row latency (p50/p95/p99 ms); batch throughput (rows/s); training time. Also the CO2 calculator latency, the full home-answers-to-footprint latency, test count and time, code lines, README count.
Timings are for the machine in the record; compare records from the same machine.

## Records so far
1. baseline: real-data Model A + DESNZ calculator (44 tests)
2. UK validation: home-energy calibration factors (47 tests)
