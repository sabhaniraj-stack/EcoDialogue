# Data audit: real survey data for Model A

Decision (2026-10-21, user): Model A is trained on real survey data, not the synthetic Kaggle D1. Real data has no public "person + total measured footprint" table, so Model A becomes component models that predict measured energy use and miles. CO2 is computed in code from DESNZ factors.

## R1 (new D1): RECS 2020, US Energy Information Administration
- Residential Energy Consumption Survey 2020, public microdata v7: 18,496 households, 799 columns.
- Source: https://www.eia.gov/consumption/residential/data/2020/ (public, no login). Codebook: "RECS 2020 Codebook for Public File - v7.xlsx" on the same page.
- Real measured values: annual electricity `KWH`, natural gas `BTUNG`, propane `BTULP`, fuel oil `BTUFO` (thousand BTU). Mean electricity 10,849 kWh.
- Kept: households that pay all their own electricity (`ELPAY == 1`, 17,666 rows). Others share supply, so their figures are not the household's own.
- Targets: `electricity_kwh = KWH`; `other_fuel_kwh = (BTUNG + BTULP + BTUFO) x 1000 / 3412.14`. 25.8% of homes use none of these (electric-only).
- Wood (`BTUWD`) is excluded (treated as biogenic; to be documented in the write-up).
- 27 inputs a person can answer in chat: 15 coded categories (housing type, year built, own/rent, main heating fuel, air conditioning, water heater fuel, oven fuel, insulation, draughtiness, climate zone, urban type, dishwasher, dryer, solar, employment) and 12 numbers (floor area, bedrooms, household size, day/night thermostat, fridges, TVs, desktops, washer loads/week, age, income band, windows).
- Excluded as leakage: anything computed from consumption or cost (cost, BTU, end-use breakdowns such as `KWHSPH`). A test enforces this.
- Missing: survey code -2 ("not applicable") becomes missing, then median-imputed with a missing flag.

## R2 (new D2a): NHTS 2022, US Federal Highway Administration
- National Household Travel Survey 2022 public CSVs: 7,893 households, 16,997 persons, 14,684 vehicles, 31,074 trips.
- Source: https://nhts.ornl.gov/ (public). Vehicle file `vehv2pub.csv`.
- Target `annual_miles` from `ANNMILES` (odometer-based estimate). Kept: private vehicles with 0 < miles <= 100,000 (12,610 rows). The raw field has a long tail (median 7,000, mean 13,182, max 200,000); the cap is a judgement call to document.
- 11 inputs: vehicle fuel, vehicle type, urban/rural, home ownership, life-cycle stage, vehicle age, household size, drivers, household vehicles, workers, income band.
- NHTS code labels are not yet mapped to text (no codebook downloaded); needed before these become chat questions.

## What real data does NOT cover
Diet, flights, waste, and shopping are in neither survey. They will use published emission factors computed in code from the user's answers (no ML), and the write-up must say so.

## Limits to state in the write-up
1. Both surveys are US households. UK homes use less energy and have a different climate; the climate input defaults to "Marine" for UK users, but absolute kWh predictions will be biased high. Candidate fix: validate against a UK source (e.g. DESNZ/ONS statistics) and report the gap.
2. The two surveys cover different households, so they cannot be merged into one footprint per person.
3. Models predict energy use and miles, not CO2. Totals combine these with DESNZ 2026 factors.
4. Models are trained on unweighted rows; survey weights are not applied, so results describe the sample, not the US population.
5. The old synthetic D1 model is kept as a comparison only (`models/model_a/model_a.joblib`, `eval/study_a/`).

## Reproduce
`python scripts/train_real_models.py` (about 10 to 20 minutes). Raw files must be in `data/raw/` (git-ignored): `recs2020_public_v7.csv`, `recs2020_codebook.xlsx`, `nhts2022/`. Download helper: `python scripts/download_real_data.py`.
