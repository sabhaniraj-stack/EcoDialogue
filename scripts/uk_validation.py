"""UK validation and calibration of the home-energy models. Run from the repo root:

    python scripts/uk_validation.py

The models are trained on US households (RECS 2020), so their level is US-like. This script
estimates ONE multiplicative factor per target (electricity, other fuel) that maps the model's output
for a typical UK-like home onto official UK statistics, and tests the result against figures that
were NOT used to fit it.

Declared before looking at any result (do not change after seeing numbers):
  proxy homes  = RECS homes that are gas-heated, have no air conditioning, 500-2000 sq ft, are not
                 mobile homes, and are in the Marine or Cold climate zones
  fit targets  = DESNZ 2024 Great Britain MEDIAN domestic use: 2,471 kWh electricity, 9,859 kWh gas
  independent  = Ofgem 2026 typical (medium) values 2,500 / 9,500 kWh; DESNZ GB MEAN 3,323 / 11,359 kWh;
                 DESNZ share of meters inside a band (70% of electricity meters 500-4,000 kWh;
                 69% of gas meters 3,000-15,000 kWh)
Sources: DESNZ Subnational electricity and gas consumption summary report 2024 (gov.uk, 18 Dec 2025);
Ofgem price cap summary, October to December 2026 (TDCV effective 1 July 2026).
Writes backend/app/data/uk_calibration.json and eval/uk_validation/results.md.
"""
import json
import sys
from pathlib import Path

import joblib
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from app.ml import real_data as rd  # noqa: E402

UK = {
    "electricity": {"median": 2471.0, "mean": 3323.0, "ofgem_medium": 2500.0, "band": (500.0, 4000.0), "band_share": 0.70},
    "other_fuel": {"median": 9859.0, "mean": 11359.0, "ofgem_medium": 9500.0, "band": (3000.0, 15000.0), "band_share": 0.69},
}
TARGETS = {"electricity": "home_electricity", "other_fuel": "home_other_fuel"}
RNG = np.random.default_rng(42)
N_BOOT = 2000

df = rd.load_recs()
X = rd.to_features(df, rd.TASKS["home_electricity"])


def proxy_mask(climates=("Marine", "Cold"), sqft=(500, 2000), no_ac=True, gas=True, no_mobile=True):
    m = df["BA_climate"].isin(climates) & df["TOTSQFT_EN"].between(*sqft)
    if gas:
        m &= df["FUELHEAT"] == 1
    if no_ac:
        m &= df["AIRCOND"] == 0
    if no_mobile:
        m &= df["TYPEHUQ"] != 1
    return m.values


PRIMARY = dict(climates=("Marine", "Cold"), sqft=(500, 2000), no_ac=True, gas=True, no_mobile=True)
SENS = {
    "primary (Marine+Cold, gas, no AC, 500-2000 sq ft)": PRIMARY,
    "Marine only": {**PRIMARY, "climates": ("Marine",)},
    "Marine+Cold+Mixed-Humid": {**PRIMARY, "climates": ("Marine", "Cold", "Mixed-Humid")},
    "smaller homes 600-1400 sq ft": {**PRIMARY, "sqft": (600, 1400)},
    "allow air conditioning": {**PRIMARY, "no_ac": False},
    "all climates": {**PRIMARY, "climates": tuple(df["BA_climate"].unique())},
}

preds, actual, test_mask = {}, {}, {}
for key, task in TARGETS.items():
    bundle = joblib.load(ROOT / f"models/model_a/{task}.joblib")
    cols = bundle["categorical"] + bundle["numeric"]
    preds[key] = bundle["pipeline"].predict(X[cols])
    actual[key] = df[rd.TASKS[task].target].values
    sp = json.loads((ROOT / f"data/processed/real_split_{task}.json").read_text())
    tm = np.zeros(len(df), bool)
    tm[sp["test"]] = True
    test_mask[key] = tm


def ratio_ci(sample, ref):
    boots = [ref / np.median(RNG.choice(sample, len(sample))) for _ in range(N_BOOT)]
    return float(ref / np.median(sample)), [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]


out = {"declared_method": "see script docstring", "sources": {
    "fit": "DESNZ Subnational electricity and gas consumption summary report 2024 (GB median domestic use)",
    "independent": "Ofgem TDCV 2026 medium; DESNZ GB mean; DESNZ share of meters in a band"},
    "uk_reference": {k: {a: b for a, b in v.items()} for k, v in UK.items()}}
L = ["# UK validation of the home-energy models", "",
     "US-trained models scaled to typical UK use with one factor per target. See `scripts/uk_validation.py` for the method declared in advance.", ""]
fac, summary = {}, {}

for key in TARGETS:
    uk = UK[key]
    m = proxy_mask(**PRIMARY)
    a_all, p_all = actual[key][m], preds[key][m]
    mt = m & test_mask[key]
    factor, ci = ratio_ci(a_all, uk["median"])           # fitted on RECS ACTUAL values, no model involved
    fac[key] = factor
    # does the model reproduce the US actual level on held-out proxy homes? (so the factor transfers to model output)
    model_vs_actual = float(np.median(preds[key][mt]) / np.median(actual[key][mt])) if mt.sum() else float("nan")
    cal = p_all * factor
    cal_test = preds[key][mt] * factor
    lo, hi = uk["band"]
    share = float(((cal >= lo) & (cal <= hi)).mean())
    res = {
        "n_proxy_homes": int(m.sum()), "n_proxy_test_homes": int(mt.sum()),
        "recs_actual_median": round(float(np.median(a_all))), "recs_actual_mean": round(float(a_all.mean())),
        "model_median_on_proxy": round(float(np.median(p_all))),
        "model_vs_actual_median_ratio_heldout": round(model_vs_actual, 3),
        "factor": round(factor, 4), "factor_95ci": [round(ci[0], 4), round(ci[1], 4)],
        "calibrated_median": round(float(np.median(cal))), "calibrated_mean": round(float(cal.mean())),
        "independent_checks": {
            "ofgem_medium_kwh": uk["ofgem_medium"],
            "calibrated_median_vs_ofgem_pct": round(100 * (float(np.median(cal)) / uk["ofgem_medium"] - 1), 1),
            "desnz_gb_mean_kwh": uk["mean"],
            "calibrated_mean_vs_desnz_mean_pct": round(100 * (float(cal.mean()) / uk["mean"] - 1), 1),
            "share_in_uk_band": round(share, 3), "uk_share_in_band": uk["band_share"], "band_kwh": list(uk["band"]),
        },
        "held_out_proxy_calibrated_median": round(float(np.median(cal_test))) if mt.sum() else None,
    }
    sens = {}
    for name, kw in SENS.items():
        s = proxy_mask(**kw)
        if s.sum() >= 30:
            sens[name] = {"n": int(s.sum()), "factor": round(float(uk["median"] / np.median(actual[key][s])), 4)}
    res["sensitivity"] = sens
    fs = [v["factor"] for v in sens.values()]
    res["sensitivity_range"] = [min(fs), max(fs)]
    out[key] = res
    summary[key] = {"factor": res["factor"], "ci": res["factor_95ci"], "n": res["n_proxy_homes"],
                    "ofgem_gap_pct": res["independent_checks"]["calibrated_median_vs_ofgem_pct"],
                    "mean_gap_pct": res["independent_checks"]["calibrated_mean_vs_desnz_mean_pct"]}
    L += [f"## {key}", "",
          f"- Proxy UK-like homes: {res['n_proxy_homes']} ({res['n_proxy_test_homes']} held-out by the model)",
          f"- US survey actual use on these homes: median {res['recs_actual_median']:,} kWh, mean {res['recs_actual_mean']:,} kWh",
          f"- Model median on these homes: {res['model_median_on_proxy']:,} kWh (held-out model / actual median = {res['model_vs_actual_median_ratio_heldout']})",
          f"- UK target (DESNZ 2024 GB median): {uk['median']:,.0f} kWh",
          f"- **Calibration factor = {res['factor']}** (95% bootstrap CI {res['factor_95ci'][0]} to {res['factor_95ci'][1]}); sensitivity range across alternative home definitions {res['sensitivity_range'][0]} to {res['sensitivity_range'][1]}",
          "", "Independent checks (not used to fit):",
          f"- Calibrated median {res['calibrated_median']:,} kWh vs Ofgem 2026 typical {uk['ofgem_medium']:,.0f} kWh: {res['independent_checks']['calibrated_median_vs_ofgem_pct']:+}%",
          f"- Held-out proxy homes only (n={res['n_proxy_test_homes']}, small and noisy): calibrated median {res['held_out_proxy_calibrated_median']:,} kWh vs DESNZ median {uk['median']:,.0f} kWh",
          f"- Calibrated mean {res['calibrated_mean']:,} kWh vs DESNZ GB mean {uk['mean']:,.0f} kWh: {res['independent_checks']['calibrated_mean_vs_desnz_mean_pct']:+}%",
          f"- Share of calibrated homes inside {lo:,.0f}-{hi:,.0f} kWh: {share:.0%} (DESNZ: {uk['band_share']:.0%} of GB meters)",
          "", "| Alternative home definition | n | factor |", "|---|---|---|"]
    L += [f"| {n} | {v['n']} | {v['factor']} |" for n, v in sens.items()]
    L.append("")

out["factors"] = {k: round(v, 4) for k, v in fac.items()}
out["summary"] = summary
out["limits"] = [
    "One multiplicative factor per fuel corrects the typical LEVEL only; it cannot fix UK-specific differences in how use changes with house size, insulation or occupancy.",
    "The proxy sample is chosen by rules; the sensitivity range shows how much that choice matters.",
    "The other-fuel factor comes from gas-heated homes and is also applied to LPG and oil, which is an approximation.",
    "UK reference values are medians over all GB meters; electrically heated UK homes use more electricity than the calibrated typical home.",
    "No UK household-level data is used, so the spread around the typical home is not validated beyond the band-share check.",
]
(ROOT / "backend/app/data").mkdir(parents=True, exist_ok=True)
(ROOT / "backend/app/data/uk_calibration.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
(ROOT / "eval/uk_validation").mkdir(parents=True, exist_ok=True)
(ROOT / "eval/uk_validation/results.md").write_text("\n".join(L + ["## Limits", ""] + [f"- {x}" for x in out["limits"]]) + "\n", encoding="utf-8")
print("\n".join(L))
