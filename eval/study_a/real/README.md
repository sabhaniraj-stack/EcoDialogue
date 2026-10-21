# eval/study_a/real

Study A on REAL survey data (the main Model A). Run `python scripts/train_real_models.py`. Full tables: `results.md`, `results.json`.

Three component models, all XGBoost (chosen by 5-fold CV on train; test set scored once). They predict measured energy use and miles, not CO2.

| Task | Data | Rows | Test MAE | Mean-guess MAE | Test R2 |
|---|---|---|---|---|---|
| Home electricity (kWh/year) | RECS 2020 | 17,666 | 3,321 | 5,244 | 0.519 |
| Home gas+propane+oil (kWh/year) | RECS 2020 | 17,666 | 4,497 | 10,943 | 0.690 |
| Vehicle annual miles | NHTS 2022 | 12,610 | 6,327 | 6,867 | 0.060 |

## What this means (honest reading)
- **Home energy:** useful. Heating fuel and water-heater fuel are the biggest drivers, then floor area, climate, number of TVs/fridges, washer use and household size. Predictions are rough (typical error about 2,400 kWh/year for electricity), which is normal for household energy from survey answers.
- **Other fuel:** best fit. Largest errors are in gas/oil/propane homes (6,000 to 7,500 kWh) and very cold climates; electric-heated homes are easy (1,294).
- **Vehicle miles: weak.** R2 is 0.06 and the error barely beats guessing the mean. Household attributes do not predict how far a car is driven. Decision for the app: ask the user for their own distance and use this model only as a fallback when they do not know, and say so.
- Every number is a modelled estimate for US households. UK use needs the caveats in `docs/data_audit_real.md`.
- Unlike the synthetic D1 results (R2 0.99), these are honest real-world accuracies. The comparison itself is a finding for the write-up.

Not done yet: ablation (there is no Sex/Body Type here), per-user SHAP in the app, UK validation, the rule-based parts (diet, flights, waste, shopping).
