# eval/uk_validation

UK check of the US-trained home-energy models. Run `python scripts/uk_validation.py`. Full report: `results.md`. Factors used by the app: `backend/app/data/uk_calibration.json`.

## Method (declared before looking at results)
Proxy "UK-like" homes in the US survey: gas-heated, no air conditioning, 500 to 2,000 sq ft, not mobile homes, Marine or Cold climate zone (345 homes). One factor per target = official UK median / US survey median on those homes.
Fit targets: DESNZ 2024 Great Britain median domestic use, 2,471 kWh electricity and 9,859 kWh gas.
Independent checks (NOT used to fit): Ofgem 2026 typical values (2,500 / 9,500 kWh), DESNZ GB mean (3,323 / 11,359 kWh), and the share of meters inside a band.

## Result
| | Electricity | Gas and other fuel |
|---|---|---|
| Calibration factor | 0.537 (95% CI 0.49 to 0.59) | 0.604 (95% CI 0.57 to 0.67) |
| Sensitivity to home definition | 0.40 to 0.73 | 0.56 to 0.77 |
| Calibrated median vs Ofgem typical | +8.2% | +8.9% |
| Calibrated mean vs DESNZ mean | -15.3% | -7.0% |
| Share inside UK band (UK actual) | 83% (70%) | 90% (69%) |

Reading: the US models predicted roughly 1.7 to 1.9 times typical UK use; scaling puts the typical home within about 9% of the independent Ofgem values. The spread of predictions is narrower than real UK meters (high users are under-predicted), and the factor depends noticeably on how UK-like homes are defined (smaller homes need a higher factor). Treat UK home-energy numbers as typical-home estimates, not individual meter readings.

## Sources
- DESNZ, Subnational electricity and gas consumption summary report 2024 (published 18 Dec 2025), gov.uk
- Ofgem, Summary of changes to the energy price cap, 1 October to 31 December 2026 (TDCV effective 1 July 2026)
