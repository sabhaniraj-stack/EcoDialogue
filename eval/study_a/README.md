# eval/study_a

Study A, ML regression (RQ1). Run `python scripts/train_model_a.py` (after `prepare_model_a.py`).

- `results.md` readable results table, error by group, ablation, SHAP top 10
- `results.json` the same numbers for the evaluation log

## Headline (modelled estimates on synthetic labels)
| Model | CV MAE | Test MAE | Test R2 |
|---|---|---|---|
| mean baseline | 781.9 | 777.2 | -0.001 |
| Ridge | 210.5 | 205.6 | 0.921 |
| Random Forest | 208.9 | 205.6 | 0.930 |
| **XGBoost** | **77.4** | **74.9** | **0.990** |

- XGBoost was chosen by 5-fold CV on the training part only. The test set was scored once per model.
- A very high R2 shows the model recovers the synthetic formula. It is not evidence of real-world accuracy.
- Ablation: without Sex and Body Type the test MAE goes from 74.9 to 238.6 (R2 0.990 to 0.902). The synthetic labels depend strongly on these two fields, so they stay in the model and the chat must ask for them. This is a property of the dataset, not a claim about real emissions.
- Transport is the hardest group: private-transport users have the largest error (MAE 104 vs 58 to 63).

## Honest notes for the write-up
- The first XGBoost grid put the best setting on every edge, so the grid was widened once (CV MAE 82.3 to 77.4). That decision used CV results, but the first run's test scores were printed in the same output, so the test set was seen once before the final run. No other changes were made after seeing test numbers.
- Only `n_estimators` (1500) is still at its grid edge; further tuning would give small gains.
- Study A items still to do: Model B on unseen cars (needs D2), per-user SHAP in the app.

## Note (2026-10-21)
This folder is the SYNTHETIC D1 model, kept only as a comparison. The main Model A now uses real survey data: see `real/`.
