# models/model_a

- `feature_schema.json` written by `scripts/prepare_model_a.py`: seed, split sizes, input columns, encodings and vocabularies, the 40 (or 37 without Sex/Body Type) feature names, train numeric ranges, target stats. Used by the feature builder.
- The trained model (`model_a.joblib`) will go here after phase 2 training. It is git-ignored; the real copy lives in Supabase Storage.
