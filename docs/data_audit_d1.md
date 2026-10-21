# Data audit: D1 Individual Carbon Footprint Calculation

Source: Kaggle, `dumanmesut/individual-carbon-footprint-calculation` (downloaded 2026-10-21 with `scripts/download_d1.py`).
Reproduce: `python scripts/audit_d1.py`.

## Matches the proposal
- 10,000 rows, 19 features + target `CarbonEmission` (kg CO2 per month).
- Target range 306 to 8,377, mean 2,269, median 2,080, std 1,018.
- `Vehicle Type` blank for 6,721 rows. 0 duplicate rows. No other nulls.

## Findings
1. **Blank Vehicle Type is fully explained by Transport.** All 3,279 `private` users have a vehicle type; all 3,294 `public` and 3,427 `walk/bicycle` users are blank. So "none" is implied, and the chatbot should not ask non-private users about their vehicle.
2. **Vehicle distance depends on Transport.** private: 3 to 9,999 km (median 5,175); public: 0 to 2,000 (median 1,023); walk/bicycle: 0 to 99 (median 50). The validator should flag a mismatch (e.g. "walk" with 5,000 km) as a follow-up, not silently accept it.
3. **Categories are almost perfectly balanced** (e.g. Diet 24 to 26% each, Sex 50/50). This is typical of synthetic uniform sampling, and supports the proposal's warning that this is not real population data.
4. **Weak diet signal:** mean emission omnivore 2,392 vs vegan 2,216, vegetarian 2,217, pescatarian 2,252. **Transport is a big driver:** private 2,981, public 1,966, walk/bicycle 1,880.
5. **List columns** `Recycling` and `Cooking_With` are strings like `"['Paper', 'Glass']"` (16 combinations each, including `[]`). They need `ast.literal_eval` then multi-hot encoding.
6. **Odd values:** TV/PC and Internet hours reach 24 each (can sum above 24 h/day across both); `Energy efficiency` uses capitalised `No/Sometimes/Yes`.
7. Vehicle types in D1: petrol, diesel, hybrid, lpg, electric. D2 will need mapping to these.

## Allowed values (used in `backend/app/schema.py`)
See the Literal types in the schema. Numeric validator ranges are provisional and wider than observed.

## Open
- D2 (vehicle dataset) not yet obtained: source undocumented, see `docs/data_audit_d2.md`.
