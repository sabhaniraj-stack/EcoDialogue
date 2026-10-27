# UK validation of the home-energy models

US-trained models scaled to typical UK use with one factor per target. See `scripts/uk_validation.py` for the method declared in advance.

## electricity

- Proxy UK-like homes: 345 (71 held-out by the model)
- US survey actual use on these homes: median 4,604 kWh, mean 5,180 kWh
- Model median on these homes: 5,042 kWh (held-out model / actual median = 1.046)
- UK target (DESNZ 2024 GB median): 2,471 kWh
- **Calibration factor = 0.5367** (95% bootstrap CI 0.493 to 0.5919); sensitivity range across alternative home definitions 0.4 to 0.7255

Independent checks (not used to fit):
- Calibrated median 2,706 kWh vs Ofgem 2026 typical 2,500 kWh: +8.2%
- Held-out proxy homes only (n=71, small and noisy): calibrated median 2,503 kWh vs DESNZ median 2,471 kWh
- Calibrated mean 2,815 kWh vs DESNZ GB mean 3,323 kWh: -15.3%
- Share of calibrated homes inside 500-4,000 kWh: 83% (DESNZ: 70% of GB meters)

| Alternative home definition | n | factor |
|---|---|---|
| primary (Marine+Cold, gas, no AC, 500-2000 sq ft) | 345 | 0.5367 |
| Marine only | 122 | 0.51 |
| Marine+Cold+Mixed-Humid | 401 | 0.5137 |
| smaller homes 600-1400 sq ft | 181 | 0.7255 |
| allow air conditioning | 2294 | 0.4 |
| all climates | 548 | 0.5169 |

## other_fuel

- Proxy UK-like homes: 345 (71 held-out by the model)
- US survey actual use on these homes: median 16,331 kWh, mean 17,397 kWh
- Model median on these homes: 17,133 kWh (held-out model / actual median = 1.186)
- UK target (DESNZ 2024 GB median): 9,859 kWh
- **Calibration factor = 0.6037** (95% bootstrap CI 0.5749 to 0.6655); sensitivity range across alternative home definitions 0.5559 to 0.7715

Independent checks (not used to fit):
- Calibrated median 10,343 kWh vs Ofgem 2026 typical 9,500 kWh: +8.9%
- Held-out proxy homes only (n=71, small and noisy): calibrated median 10,423 kWh vs DESNZ median 9,859 kWh
- Calibrated mean 10,561 kWh vs DESNZ GB mean 11,359 kWh: -7.0%
- Share of calibrated homes inside 3,000-15,000 kWh: 90% (DESNZ: 69% of GB meters)

| Alternative home definition | n | factor |
|---|---|---|
| primary (Marine+Cold, gas, no AC, 500-2000 sq ft) | 345 | 0.6037 |
| Marine only | 122 | 0.7592 |
| Marine+Cold+Mixed-Humid | 401 | 0.619 |
| smaller homes 600-1400 sq ft | 181 | 0.7715 |
| allow air conditioning | 2294 | 0.5559 |
| all climates | 548 | 0.6035 |

## Limits

- One multiplicative factor per fuel corrects the typical LEVEL only; it cannot fix UK-specific differences in how use changes with house size, insulation or occupancy.
- The proxy sample is chosen by rules; the sensitivity range shows how much that choice matters.
- The other-fuel factor comes from gas-heated homes and is also applied to LPG and oil, which is an approximation.
- UK reference values are medians over all GB meters; electrically heated UK homes use more electricity than the calibrated typical home.
- No UK household-level data is used, so the spread around the typical home is not validated beyond the band-share check.
