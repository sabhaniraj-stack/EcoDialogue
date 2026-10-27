import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.services import emissions as em  # noqa: E402


def test_electricity_matches_desnz_by_hand():
    direct, up = em.electricity_kg(10_000)
    assert direct == pytest.approx(1309.6, abs=0.01)  # 0.13096 per kWh
    assert up == pytest.approx(10_000 * (0.01299 + 0.03682 + 0.00359), abs=0.01)  # T&D + WTT
    assert em.electricity_kg(10_000, upstream=False)[1] == 0


def test_gas_uses_gross_cv_factor_with_wtt():
    direct, up = em.fuel_kg(10_000, "natural_gas")
    assert direct == pytest.approx(1823.1, abs=0.01) and up == pytest.approx(302.1, abs=0.01)


def test_petrol_car_per_mile():
    direct, _ = em.car_kg(10_000, "petrol")
    assert direct == pytest.approx(10_000 * 0.25993, rel=1e-3)


def test_electric_car_is_not_zero_and_matches_desnz_published_value():
    direct, up = em.car_kg(10_000, "bev")
    assert direct > 0 and up > 0
    # DESNZ publishes 0.04322 kg/mile (generation only) for the average BEV; our kWh route is within 2%
    assert direct == pytest.approx(10_000 * 0.04322, rel=0.02)
    assert direct + up < sum(em.car_kg(10_000, "petrol"))


def test_plugin_hybrid_sits_between_petrol_and_electric():
    petrol, bev, phev = (sum(em.car_kg(10_000, f)) for f in ("petrol", "bev", "phev"))
    assert bev < phev < petrol


def test_diet_ordering_and_values():
    assert em.diet_kg_year("vegan") == pytest.approx(2.89 * 365)
    order = [em.diet_kg_year(d) for d in ("vegan", "vegetarian", "pescatarian", "omnivore")]
    assert order == sorted(order)
    assert em.diet_kg_year("omnivore", "high") > em.diet_kg_year("omnivore", "low")


def test_flights_rf_increases_and_waste_route():
    assert em.flights_kg({"long": 1000}, True)[0] > em.flights_kg({"long": 1000}, False)[0]
    assert em.waste_kg(7, "landfill")[0] > em.waste_kg(7, "combustion")[0] > 0
    assert em.waste_kg(7, "landfill")[0] == pytest.approx(7 * 52 / 1000 * 497.28993)


@pytest.mark.parametrize("call", [
    lambda: em.electricity_kg(-1),
    lambda: em.fuel_kg(1, "uranium"),
    lambda: em.car_kg(1, "hydrogen"),
    lambda: em.flights_kg({"orbital": 10}),
    lambda: em.diet_kg_year("carnivore"),
    lambda: em.monthly_footprint(em.FootprintInputs(1, 1, household_size=0)),
])
def test_bad_inputs_are_rejected(call):
    with pytest.raises(ValueError):
        call()


def test_monthly_footprint_adds_up_and_divides_home_energy_by_household():
    x = em.FootprintInputs(electricity_kwh_year=8000, other_fuel_kwh_year=12000, household_size=2,
                           car_miles_year=6000, car_fuel="petrol", flights_km_year={"short": 2000},
                           transit_km_year={"rail": 1000}, waste_kg_week=5, diet="vegetarian")
    r = em.monthly_footprint(x)
    parts = sum(v["kg_co2e_month"] for v in r["breakdown"].values())
    assert r["kg_co2e_month"] == pytest.approx(parts, abs=0.011)
    assert r["kg_co2e_year"] == pytest.approx(r["kg_co2e_month"] * 12, abs=0.01)
    one = em.monthly_footprint(em.FootprintInputs(8000, 12000, household_size=1))
    two = em.monthly_footprint(em.FootprintInputs(8000, 12000, household_size=2))
    assert two["breakdown"]["home_electricity"]["kg_co2e_month"] == pytest.approx(
        one["breakdown"]["home_electricity"]["kg_co2e_month"] / 2, abs=0.01)
    for line in r["breakdown"].values():
        assert line["kg_co2e_month"] == pytest.approx(line["direct_kg_co2e_month"] + line["upstream_kg_co2e_month"], abs=0.011)
    assert "shopping and goods" in r["not_modelled"] and r["factor_set"].startswith("DESNZ 2026")


def test_every_factor_row_has_a_source():
    import pandas as pd

    df = pd.read_csv(em.FACTORS_CSV)
    assert df["value"].notna().all() and (df["value"] >= 0).all()
    assert (df["source"].str.startswith("DESNZ") | df["source"].str.startswith("Scarborough")).all()
    assert df[df.category != "diet"]["desnz_id"].notna().all()


def test_assumption_text_reflects_uk_calibration_flag():
    on = em.monthly_footprint(em.FootprintInputs(5000, 10000, uk_calibrated=True))["assumptions"]
    off = em.monthly_footprint(em.FootprintInputs(5000, 10000, uk_calibrated=False))["assumptions"]
    assert any("scaled to typical UK use" in a for a in on)
    assert any("NOT adjusted for the UK" in a for a in off)
