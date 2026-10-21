# Study A on real survey data: results

Targets are MEASURED energy use (RECS 2020) and odometer-based miles (NHTS 2022), US households. CO2 is computed later in code with DESNZ factors.
Split 80/20, seed 42. 5-fold CV on train (MAE) chooses the model; test set scored once.

## home_electricity: electricity_kwh (kWh/year)

17666 rows (14132 train / 3534 test). Target mean 11040.9, median 9547.4. Chosen by CV: **xgboost**.

| Model | CV MAE | Test MAE | Test MedAE | Test RMSE | Test R2 | Best params |
|---|---|---|---|---|---|---|
| mean_baseline | 5245.9 | 5244.0 | 4411.6 | 7070.2 | -0.0 | {} |
| ridge | 3502.9 | 3477.5 | 2610.4 | 5030.7 | 0.4937 | {'alpha': 100} |
| random_forest | 3428.2 | 3388.6 | 2457.4 | 4969.1 | 0.506 | {'max_depth': 16, 'min_samples_leaf': 3, 'n_estimators': 300} |
| xgboost | 3325.7 | 3320.6 | 2368.3 | 4903.1 | 0.5191 | {'learning_rate': 0.02, 'max_depth': 5, 'min_child_weight': 10, 'n_estimators': 500} |

Test MAE by group (chosen model, code: mean abs error, n):
- FUELHEAT: -2: 3672 (n=131), 1: 2925 (n=1839), 2: 3889 (n=168), 3: 2789 (n=218), 5: 4022 (n=1093), 7: 2558 (n=83), 99: 2427 (n=2)
- TYPEHUQ: 1: 3963 (n=181), 2: 3596 (n=2441), 3: 2472 (n=311), 4: 2771 (n=191), 5: 2297 (n=410)
- BA_climate: Cold: 2899 (n=1346), Hot-Dry: 3912 (n=304), Hot-Humid: 3837 (n=477), Marine: 2783 (n=175), Mixed-Dry: 2939 (n=21), Mixed-Humid: 3536 (n=1096), Subarctic: 2639 (n=14), Very-Cold: 3488 (n=101)

Top 10 SHAP features (mean |SHAP|, 500 test rows):
- FUELHEAT_5: 1662.5
- FUELH2O_5: 946.2
- TOTSQFT_EN: 818.5
- TVCOLOR: 764.7
- NUMFRIG: 761.7
- WASHLOAD: 723.8
- NHSLDMEM: 611.2
- BEDROOMS: 493.9
- BA_climate_Cold: 417.2
- AIRCOND_0: 287.1

## home_other_fuel: other_fuel_kwh (kWh/year)

17666 rows (14132 train / 3534 test). Target mean 13779.8, median 11480.8. Chosen by CV: **xgboost**.

| Model | CV MAE | Test MAE | Test MedAE | Test RMSE | Test R2 | Best params |
|---|---|---|---|---|---|---|
| mean_baseline | 10910.7 | 10942.7 | 10945.7 | 14031.8 | -0.0 | {} |
| ridge | 5850.2 | 5867.8 | 4385.4 | 8786.7 | 0.6079 | {'alpha': 100} |
| random_forest | 4642.3 | 4510.5 | 2398.9 | 7985.6 | 0.6761 | {'max_depth': None, 'min_samples_leaf': 3, 'n_estimators': 300} |
| xgboost | 4616.6 | 4497.4 | 2534.4 | 7819.1 | 0.6895 | {'learning_rate': 0.05, 'max_depth': 5, 'min_child_weight': 1, 'n_estimators': 200} |

Test MAE by group (chosen model, code: mean abs error, n):
- FUELHEAT: -2: 2028 (n=131), 1: 6072 (n=1839), 2: 6330 (n=168), 3: 7511 (n=218), 5: 1294 (n=1093), 7: 4002 (n=83), 99: 7498 (n=2)
- TYPEHUQ: 1: 2562 (n=181), 2: 5374 (n=2441), 3: 3667 (n=311), 4: 2946 (n=191), 5: 1488 (n=410)
- BA_climate: Cold: 5646 (n=1346), Hot-Dry: 3698 (n=304), Hot-Humid: 2217 (n=477), Marine: 3825 (n=175), Mixed-Dry: 3983 (n=21), Mixed-Humid: 4003 (n=1096), Subarctic: 10397 (n=14), Very-Cold: 8188 (n=101)

Top 10 SHAP features (mean |SHAP|, 500 test rows):
- FUELHEAT_5: 4468.0
- FUELH2O_5: 2942.9
- BA_climate_Cold: 1692.7
- TOTSQFT_EN: 1649.2
- WINDOWS: 1422.5
- FUELHEAT_1: 809.1
- BA_climate_Hot-Humid: 588.7
- FUELHEAT_3: 484.8
- FUELHEAT_7: 461.9
- BA_climate_Hot-Dry: 456.6

## vehicle_miles: annual_miles (miles/year)

12610 rows (10088 train / 2522 test). Target mean 9182.0, median 6000.0. Chosen by CV: **xgboost**.

| Model | CV MAE | Test MAE | Test MedAE | Test RMSE | Test R2 | Best params |
|---|---|---|---|---|---|---|
| mean_baseline | 7055.8 | 6866.6 | 5648.3 | 11462.8 | -0.0008 | {} |
| ridge | 6592.9 | 6311.0 | 4340.9 | 11078.7 | 0.0651 | {'alpha': 100} |
| random_forest | 6571.3 | 6331.2 | 4242.9 | 11091.1 | 0.063 | {'max_depth': 8, 'min_samples_leaf': 10, 'n_estimators': 300} |
| xgboost | 6535.1 | 6326.6 | 4213.9 | 11112.1 | 0.0595 | {'learning_rate': 0.02, 'max_depth': 3, 'min_child_weight': 10, 'n_estimators': 500} |

Test MAE by group (chosen model, code: mean abs error, n):
- VEHFUEL: 1: 6394 (n=2332), 2: 4430 (n=42), 3: 62761 (n=1), 4: 7273 (n=19), 5: 4469 (n=36), 6: 5652 (n=79), 97: 4519 (n=5), missing: 3501 (n=8)
- VEHTYPE: 1: 6363 (n=1085), 2: 6430 (n=109), 3: 6631 (n=810), 4: 6498 (n=399), 5: 11090 (n=9), 6: 4430 (n=25), 7: 1820 (n=78), 97: 5001 (n=7)
- URBRUR: 1: 6053 (n=1933), 2: 7225 (n=589)

Top 10 SHAP features (mean |SHAP|, 500 test rows):
- VEHAGE: 1656.0
- LIF_CYC_10: 626.4
- HHVEHCNT: 565.4
- WRKCOUNT: 481.3
- URBRUR_1: 336.2
- VEHTYPE_7: 314.0
- HOMEOWN_2: 288.0
- HHFAMINC: 239.0
- HHSIZE: 235.5
- HOMEOWN_3: 203.6

