"""Build the curated emission factor table from the official DESNZ 2026 file.

    python scripts/build_emission_factors.py

Reads data/raw/desnz2026_flat.xlsx (UK Government GHG Conversion Factors 2026, flat format v1.2,
https://www.gov.uk/government/publications/greenhouse-gas-reporting-conversion-factors-2026)
and writes backend/app/data/emission_factors.csv. Every DESNZ lookup must match exactly one
row, so a changed file layout fails loudly instead of silently picking a wrong factor.
The only non-DESNZ rows are diet factors (Scarborough et al. 2014), marked in the source column.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data/raw/desnz2026_flat.xlsx"
OUT = ROOT / "backend/app/data/emission_factors.csv"
DESNZ = "DESNZ 2026 v1.2"

d = pd.read_excel(SRC, sheet_name="Factors by Category", header=5)
d.columns = ["id", "scope", "l1", "l2", "l3", "l4", "coltext", "uom", "unit", "factor"]
d = d.dropna(subset=["id"])

rows = []


def get(unit="kg CO2e", **where):
    m = d[d["unit"] == unit]
    for col, val in where.items():
        m = m[m[col] == val]
    if len(m) != 1 or pd.isna(m.iloc[0]["factor"]):
        raise ValueError(f"expected exactly one valid DESNZ row for {where} [{unit}], found {len(m)}")
    return m.iloc[0]


def add(key, category, description, unit_label, where, unit="kg CO2e"):
    r = get(unit=unit, **where)
    rows.append({"key": key, "category": category, "description": description, "unit": unit_label,
                 "value": float(r["factor"]), "source": DESNZ, "desnz_id": r["id"]})


# ---- electricity (per kWh) ----
add("elec.generation", "electricity", "UK grid electricity, generation", "kg CO2e/kWh",
    dict(l1="UK electricity", l3="Electricity: UK"))
add("elec.td", "electricity", "UK electricity transmission and distribution losses", "kg CO2e/kWh",
    dict(l1="Transmission and distribution", l3="Electricity: UK"))
add("elec.wtt_generation", "electricity", "Well-to-tank, UK electricity generation", "kg CO2e/kWh",
    dict(l1="WTT- UK electricity", l2="WTT- UK electricity (generation)"))
add("elec.wtt_td", "electricity", "Well-to-tank, UK electricity T&D", "kg CO2e/kWh",
    dict(l1="WTT- UK electricity", l2="WTT- UK electricity (T&D)"))

# ---- heating fuels (per kWh, gross calorific value: RECS energy is gross) ----
for fuel, name in [("natural_gas", "Natural gas"), ("lpg", "LPG"), ("oil", "Burning oil"), ("coal", "Coal (domestic)")]:
    add(f"fuel.{fuel}.direct", "fuel", f"{name}, combustion", "kg CO2e/kWh (gross CV)",
        dict(l1="Fuels", l3=name, uom="kWh (Gross CV)"), unit="kg CO2e")
    add(f"fuel.{fuel}.wtt", "fuel", f"{name}, well-to-tank", "kg CO2e/kWh (gross CV)",
        dict(l1="WTT- fuels", l3=name, uom="kWh (Gross CV)"), unit="kg CO2e")
for fuel, name in [("wood_logs", "Wood logs"), ("wood_pellets", "Wood pellets")]:
    add(f"fuel.{fuel}.direct", "fuel", f"{name}, combustion (biogenic CO2 excluded by DESNZ)", "kg CO2e/kWh",
        dict(l1="Bioenergy", l3=name, uom="kWh"))
    add(f"fuel.{fuel}.wtt", "fuel", f"{name}, well-to-tank", "kg CO2e/kWh",
        dict(l1="WTT- bioenergy", l3=name, uom="kWh"))

# ---- cars (tailpipe, per mile and per km) and well-to-tank ----
FUELS = {"diesel": "Diesel", "petrol": "Petrol", "hybrid": "Hybrid", "phev": "Plug-in Hybrid Electric Vehicle",
         "bev": "Battery Electric Vehicle"}
for size, label in [("small", "Small car"), ("medium", "Medium car"), ("large", "Large car"), ("average", "Average car")]:
    for fkey, fname in FUELS.items():
        for uom in ("miles", "km"):
            if fkey == "bev":
                continue  # tailpipe is 0; electricity is costed through kWh below
            add(f"car.{size}.{fkey}.{uom}", "car", f"{label}, {fname}, tailpipe", f"kg CO2e/{uom}",
                dict(l1="Passenger vehicles", l2="Cars (by size)", l3=label, coltext=fname, uom=uom))
            if fkey != "phev":  # the DESNZ plug-in hybrid WTT row mixes fuel and electricity: handled in code
                add(f"car.{size}.{fkey}.{uom}.wtt", "car", f"{label}, {fname}, well-to-tank", f"kg CO2e/{uom}",
                    dict(l1="WTT- pass vehs & travel- land", l2="WTT- cars (by size)", l3=label, coltext=fname, uom=uom))
    # electricity use per mile for electric cars (SECR kWh table)
    for fkey in ("bev", "phev"):
        r = get(unit="kWh (net)", l1="SECR kWh UK electricity for EVs", l2="Cars (by size)", l3=label,
                coltext=FUELS[fkey], uom="miles")
        rows.append({"key": f"car.{size}.{fkey}.kwh_per_mile", "category": "car",
                     "description": f"{label}, {FUELS[fkey]}, electricity used", "unit": "kWh/mile",
                     "value": float(r["factor"]), "source": DESNZ, "desnz_id": r["id"]})
        # DESNZ's own published EV result (generation only), kept to cross-check the kWh route
        add(f"car.{size}.{fkey}.desnz_ev_electricity.miles", "car", f"{label}, {FUELS[fkey]}, DESNZ electricity (generation only)",
            "kg CO2e/mile", dict(l1="UK electricity for EVs", l2="Cars (by size)", l3=label, coltext=FUELS[fkey], uom="miles"))

# ---- flights (passenger.km), with and without radiative forcing ----
for hkey, hname in [("domestic", "Domestic, to/from UK"), ("short", "Short-haul, to/from UK"),
                    ("long", "Long-haul, to/from UK"), ("international", "International, to/from non-UK")]:
    for rf, rfname in [("rf", "With RF"), ("norf", "Without RF")]:
        add(f"flight.{hkey}.{rf}", "flight", f"{hname}, average passenger, {rfname}", "kg CO2e/passenger.km",
            dict(l1="Business travel- air", l2="Flights", l3=hname, l4="Average passenger", coltext=rfname))

# ---- public transport and other road (passenger.km) ----
for key, l2, l3, uom in [
    ("transit.bus_local", "Bus", "Average local bus", "passenger.km"),
    ("transit.coach", "Bus", "Coach", "passenger.km"),
    ("transit.rail", "Rail", "National rail", "passenger.km"),
    ("transit.taxi", "Taxis", "Regular taxi", "passenger.km"),
    ("transit.motorbike", "Motorbike", "Average", "km"),
]:
    add(key, "transit", f"{l3}", f"kg CO2e/{uom}", dict(l1="Business travel- land", l2=l2, l3=l3, uom=uom))

# ---- household waste (per tonne) ----
for route in ("Landfill", "Combustion"):
    add(f"waste.residual.{route.lower()}", "waste", f"Household residual waste, {route.lower()}", "kg CO2e/tonne",
        dict(l1="Waste disposal", l2="Refuse", l3="Household residual waste", coltext=route))

# ---- diet (NOT DESNZ): Scarborough et al. 2014, Climatic Change 125:179-192, kg CO2e per day ----
SC = "Scarborough et al. 2014, Climatic Change 125(2):179-192 (not DESNZ)"
for key, desc, v in [("diet.high_meat", "Meat-eater, high (100 g/day or more)", 7.19),
                     ("diet.medium_meat", "Meat-eater, medium (50 to 99 g/day)", 5.63),
                     ("diet.low_meat", "Meat-eater, low (under 50 g/day)", 4.67),
                     ("diet.fish", "Fish-eater (pescatarian)", 3.91),
                     ("diet.vegetarian", "Vegetarian", 3.81),
                     ("diet.vegan", "Vegan", 2.89)]:
    rows.append({"key": key, "category": "diet", "description": desc, "unit": "kg CO2e/day", "value": v,
                 "source": SC, "desnz_id": ""})

out = pd.DataFrame(rows)
assert out["key"].is_unique, out[out["key"].duplicated()]["key"].tolist()
OUT.parent.mkdir(parents=True, exist_ok=True)
out.to_csv(OUT, index=False)
print(f"wrote {len(out)} factors to {OUT.relative_to(ROOT)}")
print(out.groupby("category").size().to_string())
