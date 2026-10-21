# backend/app/services

One module per pipeline step. All are placeholders (docstring only) until phase 2/3.

| File | Pipeline step |
|---|---|
| `extractor.py` | 2 DeepSeek V4 Flash extraction (words only) |
| `validator.py` | 3 units, ranges, follow-up questions |
| `feature_builder.py` | 4 same encoding as training |
| `predictor.py` | 5 Model A, kg CO2 per month |
| `scenario_engine.py` | 6 SHAP drivers and what-if reruns |
| `vehicle_engine.py` | C4 car lookup, Model B, EV via UK grid factor |
| `explainer.py` | 8 grounded advice from the result object only |
| `faithfulness.py` | 9 every number in the advice must match the result |
