# Study A results (Model A)

Modelled estimates on synthetic D1 labels. A high R2 shows the model recovers the formula, not real-world accuracy.

Split: 8000 train / 2000 test, seed 42. Tuning: 5-fold CV on train, scored by MAE. Chosen by CV: **xgboost**.

| Model | CV MAE | Test MAE | Test RMSE | Test R2 | Best params |
|---|---|---|---|---|---|
| mean_baseline | 781.9 | 777.22 | 1020.04 | -0.0008 | {} |
| ridge | 210.53 | 205.58 | 285.81 | 0.9214 | {'model__alpha': 10} |
| random_forest | 208.93 | 205.63 | 269.88 | 0.9299 | {'model__max_depth': None, 'model__min_samples_leaf': 1, 'model__n_estimators': 300} |
| xgboost | 77.41 | 74.86 | 101.75 | 0.99 | {'model__learning_rate': 0.1, 'model__max_depth': 3, 'model__n_estimators': 1500} |

## Error by group (chosen model, test MAE kg CO2/month)
- Diet: omnivore 79.67, pescatarian 71.79, vegan 75.19, vegetarian 72.5
- Transport: private 104.18, public 63.15, walk/bicycle 58.25
- Heating: coal 79.41, electricity 68.49, natural gas 71.08, wood 80.29

## Ablation without Sex and Body Type (same settings, test)
- with: {'MAE': 74.86, 'RMSE': 101.75, 'R2': 0.99}
- without: {'MAE': 238.57, 'RMSE': 318.97, 'R2': 0.9021}

## Top 10 SHAP features (mean |SHAP|, kg CO2/month, 500 test rows)
- Vehicle Monthly Distance Km: 457.3
- Frequency of Traveling by Air: 440.7
- Body Type: 182.0
- How Many New Clothes Monthly: 168.5
- Sex_female: 163.0
- Waste Bag Weekly Count: 139.6
- Waste Bag Size: 121.0
- Vehicle Type_electric: 107.7
- Heating Energy Source_electricity: 85.8
- Heating Energy Source_coal: 75.3
