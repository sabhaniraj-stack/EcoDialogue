"""Data audit for D1 (Individual Carbon Footprint Calculation). Prints a report."""
import sys
from pathlib import Path

import pandas as pd

path = Path(sys.argv[1] if len(sys.argv) > 1 else "data/raw/d1_carbon_emission.csv")
df = pd.read_csv(path)

print("shape:", df.shape)
print("\nduplicate rows:", df.duplicated().sum())
print("\ncolumns / dtype / nulls / unique")
for c in df.columns:
    print(f"  {c:40s} {str(df[c].dtype):8s} nulls={df[c].isna().sum():5d} unique={df[c].nunique()}")

print("\ntarget CarbonEmission:")
print(df["CarbonEmission"].describe().round(1).to_string())

print("\ncategorical value counts")
for c in df.select_dtypes(include=["object", "string"]).columns:
    vc = df[c].value_counts(dropna=False)
    shown = vc.head(8).to_dict()
    print(f"  {c}: {shown}" + (" ..." if len(vc) > 8 else ""))

print("\nnumeric ranges")
print(df.select_dtypes("number").describe().T[["min", "50%", "max"]].round(1).to_string())

print("\nmean emission by Diet:")
print(df.groupby("Diet")["CarbonEmission"].mean().round(0).to_string())
print("\nmean emission by Transport:")
print(df.groupby("Transport")["CarbonEmission"].mean().round(0).to_string())
