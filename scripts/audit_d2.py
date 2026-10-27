"""Audit of D2: US EPA fuel economy data (fueleconomy.gov), model years 2015 to 2026. Run from the repo root:

    python scripts/audit_d2.py

Reads data/raw/d2_candidate/vehicles.csv (https://www.fueleconomy.gov/feg/epadata/vehicles.csv.zip), writes the
2015-2026 subset to data/raw/d2_vehicles.csv and prints the audit used in docs/data_audit_d2.md.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
raw = pd.read_csv(ROOT / "data/raw/d2_candidate/vehicles.csv", low_memory=False)
d = raw[(raw.year >= 2015) & (raw.year <= 2026)].copy()
d.to_csv(ROOT / "data/raw/d2_vehicles.csv", index=False)

print(f"source file rows {len(raw):,}, years {raw.year.min()} to {raw.year.max()}")
print(f"2015-2026 subset: {len(d):,} rows, {d.make.nunique()} makes, {d.model.nunique():,} model names, {d.groupby(['make','model']).ngroups:,} make+model pairs")
print("proposal: 15,301 vehicles, 63 makes, 3,079 models")
print("\nrows per year:", d.year.value_counts().sort_index().to_dict())
print("\nprimary fuel type:", d.fuelType1.value_counts().to_dict())
print("vehicle type (atvType):", d.atvType.fillna("conventional").value_counts().to_dict())

print("\nmissing values in the columns Model B would use")
cols = ["year", "fuelType1", "cylinders", "displ", "drive", "trany", "VClass", "comb08", "co2TailpipeGpm"]
for c in cols:
    print(f"  {c:16s} missing {d[c].isna().sum():5d}  ({100*d[c].isna().mean():.1f}%)")

ice = d[d.fuelType1.isin(["Regular Gasoline", "Premium Gasoline", "Midgrade Gasoline"]) & (d.co2TailpipeGpm > 0)]
print(f"\npetrol cars with CO2 > 0: {len(ice):,}; correlation of CO2 g/mile with 1/MPG: {np.corrcoef(1 / ice.comb08, ice.co2TailpipeGpm)[0, 1]:.4f}  (proposal: 0.998)")
print("implied CO2 per gallon of petrol (g) = CO2 g/mile x MPG, median:", round(float((ice.co2TailpipeGpm * ice.comb08).median())))

ev = d[d.fuelType1 == "Electricity"]
print(f"\nelectric cars: {len(ev):,}; tailpipe CO2 always zero: {bool((ev.co2TailpipeGpm == 0).all())}")
print("combined MPGe (comb08) median", ev.comb08.median(), "| kWh per 100 miles (combE) median", ev.combE.median(), "| electric range miles median", ev.range.median() if 'range' in ev else None)
kwh_per_mile_from_mpge = 33.7 / ev.comb08
print("kWh per mile from 33.7 / MPGe, median:", round(float(kwh_per_mile_from_mpge.median()), 3), "| EPA combE / 100, median:", round(float((ev.combE / 100).median()), 3))
dup = d.duplicated(subset=["year", "make", "model", "fuelType1", "cylinders", "displ", "drive", "trany"]).sum()
print(f"\nrows identical on year/make/model/fuel/engine/drive/transmission (variants): {dup:,}")
print("hybrids/plug-ins (atvType):", d.atvType.value_counts().to_dict())
