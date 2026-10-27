# backend/app/data

- `emission_factors.csv` 109 curated emission factors, one row per factor: `key`, `category`, `description`, `unit`, `value`, `source`, `desnz_id`. Built by `python scripts/build_emission_factors.py` from the official UK Government GHG Conversion Factors 2026 (DESNZ, flat format v1.2). Each DESNZ row keeps its original DESNZ ID so any number can be traced back to the spreadsheet.

| Category | Rows | Examples |
|---|---|---|
| electricity | 4 | grid generation 0.13096, T&D losses, well-to-tank (kg CO2e/kWh) |
| fuel | 12 | natural gas, LPG, burning oil, coal, wood (kg CO2e/kWh, gross CV) |
| car | 72 | small/medium/large/average, petrol/diesel/hybrid/plug-in hybrid, per mile and km, plus kWh per mile for electric cars |
| flight | 8 | domestic, short, long, international, with and without radiative forcing |
| transit | 5 | local bus, coach, national rail, taxi, motorbike |
| waste | 2 | household residual waste to landfill or combustion (kg CO2e/tonne) |
| diet | 6 | NOT DESNZ: Scarborough et al. 2014 (Climatic Change 125:179-192), kg CO2e per day by diet group |

Rules: the builder fails loudly if a DESNZ lookup matches anything other than exactly one row. Biogenic wood CO2 is excluded by DESNZ's own method. Shopping and goods have no factors here (not modelled).

- `uk_calibration.json` the UK scaling factors (electricity 0.5367, other fuel 0.6037) with sample sizes, confidence intervals, sensitivity range, independent checks and limits. Written by `scripts/uk_validation.py`; read by `services/predictor.py`.
