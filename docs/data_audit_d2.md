# Data audit: D2 vehicles (US EPA fuel economy data, model years 2015 to 2026)

Found 2026-10-27. The proposal listed D2 as "EV vs ICE Vehicle Specs 2015 to 2026, source to be documented". I could not find a dataset with that title, but the figures in the proposal match the public US EPA fuel economy file closely enough to identify its origin.

## Source
US EPA and DOE, fueleconomy.gov, `vehicles.csv` (https://www.fueleconomy.gov/feg/epadata/vehicles.csv.zip), downloaded 2026-10-27; the file was last updated 2026-09-29. Filtered to model years 2015 to 2026 with `python scripts/audit_d2.py`, which writes `data/raw/d2_vehicles.csv`. Raw files are git-ignored. Check the site's terms of use before redistributing.

## How well it matches the proposal
| Item | Proposal | EPA file (2015 to 2026) |
|---|---|---|
| Vehicles | 15,301 | 15,455 (+1.0%) |
| Makes | 63 | 63 (exact) |
| Model names | 3,079 | 3,098 (+0.6%) |
| EV tailpipe CO2 | 0 | 0 for all 1,373 EVs (exact) |
| CO2 g/mile vs 1/MPG, plain petrol | 0.998 | 0.9976 (11,440 cars) |
| Method: 33.7 kWh per gallon-equivalent | used | gives 0.366 kWh/mile; EPA's own combE gives 0.364 (within 0.6%) |

The small count difference is what a newer snapshot would give (the file already holds some 2027 models; the 2015 to 2026 filter removes those). This is a near match, not proof that it is byte-for-byte the proposal's file; say "derived from the EPA fuel economy data" in the write-up, not "identical".

## Content
- Per year 1,172 to 1,350 rows. Primary fuel: premium petrol 7,044, regular petrol 6,560, electricity 1,373, diesel 308, midgrade 126, hydrogen 41, natural gas 1.
- Vehicle type: conventional 11,440, hybrid 1,440, EV 1,373, flex-fuel 424, plug-in hybrid 424, diesel 308, fuel cell 41+2, CNG 3.
- Columns Model B needs are nearly complete: missing only for `cylinders` and `displ` (1,416 and 1,415 rows, 9.2%: electric and fuel-cell cars have no engine), `fuelType1` 2 rows.
- 709 rows repeat the same year, make, model, fuel, engine, drive and transmission (variants such as different trims); Model B must split by model name so these never straddle train and test.

## What this means for the design
1. **MPG leaks the answer.** For plain petrol cars CO2 is 0.9976 correlated with 1/MPG, so MPG must be dropped from Model B (as the proposal says). Hybrids (0.9965) and flex-fuel (0.9962) behave the same; plug-in hybrids do not (0.78) because CO2 depends on how much runs on electricity.
2. **EVs must not be zero.** All 1,373 EVs show 0 g/mile tailpipe. The calculator already costs them as kWh per mile times the UK grid factor (DESNZ's figure is 0.328 kWh/mile for an average electric car); this dataset gives a make-and-model-specific kWh per mile (`combE`/100, or 33.7 / MPGe) for the vehicle lookup.
3. **US-style ratings.** MPG is US gallons; CO2 is in grams per mile on the US test cycle, which is more favourable than real-world and than the UK/WLTP cycle. Keep the DESNZ per-km factors for the UK average car and use this dataset for relative comparisons between named vehicles and for the lookup.
4. The PHEV rows have an electricity part; the vehicle lookup should report tailpipe plus electricity, not tailpipe alone.

## To do (Model B and the vehicle engine)
- [ ] Vehicle lookup by make, model, year (and fuel) returning CO2 g/mile or kWh/mile with the source row
- [ ] Model B: CO2 g/mile for fuel-burning cars from year, fuel, cylinders, displacement, drive, transmission, class; MPG dropped; split grouped by model name; compare Ridge, Random Forest, XGBoost
- [ ] Vehicle switch scenarios from the lookup, shown separately from Model A
- [ ] `0002` migration for a `vehicles` table
