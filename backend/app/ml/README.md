# backend/app/ml

Model A pre-training pipeline (done and tested). No model is trained here yet.

- `preprocessing.py`
  - `clean()` fills blank Vehicle Type with "none" and parses the two list columns
  - `build_preprocessor(include_personal)` is the ONE scikit-learn encoder: one-hot, ordinal, multi-hot, numeric (floats). `include_personal=False` drops Sex and Body Type for the ablation
  - `split()` is the fixed 80/20 split, seed 42
  - Vocabularies are fixed in code, so the 40 features (37 without Sex/Body Type) never depend on the data
- Fit the encoder on training rows only. The same encoder object will be saved with the model and used online, so training and serving cannot drift.

Run the whole thing: `python scripts/prepare_model_a.py` (writes the schema and split files).

## Real-data pipeline (main)
- `real_data.py` loads RECS 2020 and NHTS 2022, defines the three tasks and their inputs, builds the encoder (one-hot categories, median-imputed numbers with missing flags, fitted on train only), the fixed split, and parses code labels from the RECS codebook. Inputs derived from consumption or cost are excluded (tested).
- `preprocessing.py` is the legacy synthetic D1 pipeline.
