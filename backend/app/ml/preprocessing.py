"""Model A pre-training pipeline: cleaning, encoding, split.

Encoding lives in ONE scikit-learn ColumnTransformer that is fitted on training data
only. The same object (saved with the model) is used online by the feature builder, so
training and serving cannot drift apart. Input rows use the D1 column names; the two
list columns hold Python lists (as produced by clean() and ExtractedProfile.to_model_row()).
"""
import ast

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer
from sklearn.preprocessing import OneHotEncoder, OrdinalEncoder

TARGET = "CarbonEmission"
SEED = 42
TEST_SIZE = 0.2

# Encoding groups (proposal section 3.1). Ordinal lists run low -> high.
ONEHOT_PERSONAL = ["Sex"]
ORDINAL_PERSONAL = {"Body Type": ["underweight", "normal", "overweight", "obese"]}
# Fixed vocabularies, so the feature layout never depends on the training data.
ONEHOT_CATS = {
    "Diet": ["omnivore", "pescatarian", "vegetarian", "vegan"],
    "Heating Energy Source": ["electricity", "natural gas", "coal", "wood"],
    "Transport": ["walk/bicycle", "public", "private"],
    "Vehicle Type": ["none", "petrol", "diesel", "hybrid", "lpg", "electric"],
}
ONEHOT = list(ONEHOT_CATS)
SEX_CATS = ["female", "male"]
ORDINAL = {
    "How Often Shower": ["less frequently", "daily", "twice a day", "more frequently"],
    "Energy efficiency": ["No", "Sometimes", "Yes"],
    "Frequency of Traveling by Air": ["never", "rarely", "frequently", "very frequently"],
    "Social Activity": ["never", "sometimes", "often"],
    "Waste Bag Size": ["small", "medium", "large", "extra large"],
}
MULTIHOT = {
    "Cooking_With": ["Stove", "Oven", "Microwave", "Grill", "Airfryer"],
    "Recycling": ["Paper", "Plastic", "Glass", "Metal"],
}
NUMERIC = [
    "Monthly Grocery Bill",
    "Vehicle Monthly Distance Km",
    "Waste Bag Weekly Count",
    "How Long TV PC Daily Hour",
    "How Many New Clothes Monthly",
    "How Long Internet Daily Hour",
]
PERSONAL = ONEHOT_PERSONAL + list(ORDINAL_PERSONAL)


def feature_columns(include_personal: bool = True) -> list[str]:
    cols = ONEHOT + list(ORDINAL) + list(MULTIHOT) + NUMERIC
    return (PERSONAL + cols) if include_personal else cols


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Fix D1 quirks. Returns a new frame; the target column (if present) is kept."""
    df = raw.copy()
    df.columns = [c.strip() for c in df.columns]
    # blank Vehicle Type = non-private transport (audit finding): becomes "none"
    df["Vehicle Type"] = df["Vehicle Type"].fillna("none")
    for col in MULTIHOT:  # "['Paper', 'Glass']" -> ['Paper', 'Glass']
        df[col] = df[col].map(lambda v: ast.literal_eval(v) if isinstance(v, str) else list(v))
    return df


def _to_float(X):
    return X.astype(float)  # training gives ints, the chat schema gives floats: make them identical


class MultiHot(BaseEstimator, TransformerMixin):
    """One 0/1 column per item in a fixed vocabulary, from a single column of lists."""

    def __init__(self, categories):
        self.categories = categories

    def fit(self, X, y=None):
        self.column_ = X.columns[0]
        return self

    def transform(self, X):
        col = X.iloc[:, 0] if hasattr(X, "iloc") else X[:, 0]
        return np.array([[int(c in items) for c in self.categories] for items in col])

    def get_feature_names_out(self, input_features=None):
        name = input_features[0] if input_features is not None else self.column_
        return np.array([f"{name}_{c}" for c in self.categories])


def build_preprocessor(include_personal: bool = True) -> ColumnTransformer:
    """Unfitted encoder. include_personal=False drops Sex and Body Type (ablation)."""
    parts = [
        ("onehot", OneHotEncoder(categories=list(ONEHOT_CATS.values()), handle_unknown="ignore", sparse_output=False), ONEHOT),
        (
            "ordinal",
            OrdinalEncoder(categories=list(ORDINAL.values())),
            list(ORDINAL),
        ),
    ]
    parts += [(f"multihot_{c}", MultiHot(v), [c]) for c, v in MULTIHOT.items()]
    parts.append(("numeric", FunctionTransformer(_to_float, feature_names_out="one-to-one"), NUMERIC))
    if include_personal:
        parts.append(("onehot_personal", OneHotEncoder(categories=[SEX_CATS], handle_unknown="ignore", sparse_output=False), ONEHOT_PERSONAL))
        parts.append(("ordinal_personal", OrdinalEncoder(categories=list(ORDINAL_PERSONAL.values())), list(ORDINAL_PERSONAL)))
    ct = ColumnTransformer(parts, remainder="drop", verbose_feature_names_out=False)
    ct.set_output(transform="pandas")
    return Pipeline([("encode", ct)])


def split(df: pd.DataFrame, seed: int = SEED):
    """Fixed 80/20 split. Returns (train_idx, test_idx) as sorted lists of row labels."""
    train, test = train_test_split(df.index, test_size=TEST_SIZE, random_state=seed)
    return sorted(train.tolist()), sorted(test.tolist())
