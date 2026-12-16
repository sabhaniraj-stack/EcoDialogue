"""Regression tests for five pipeline bugs. None of them needs trained models or downloaded data."""
import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.ml import real_data as rd
from app.services import emissions as em, scenario_engine as se
from conftest import FULL

client = TestClient(app)


def test_household_waste_is_shared_between_the_people_in_the_home():
    one, two = (em.monthly_footprint(em.FootprintInputs(0, 0, household_size=n, waste_kg_week=10))["breakdown"]["waste"]
                for n in (1, 2))
    assert two["kg_co2e_month"] == pytest.approx(one["kg_co2e_month"] / 2, abs=0.01)


def test_blanked_answer_is_forgotten_but_an_omitted_one_is_kept():
    first = client.post("/profile", json={"answers": {**FULL, "insulation": "poorly insulated", "tenure": "own"}}).json()
    again = client.post("/profile", json={"session_id": first["session_id"], "answers": {"insulation": None}}).json()
    assert "insulation" not in again["profile"]
    assert again["profile"]["tenure"] == "own"


def test_blanking_a_required_answer_makes_the_profile_incomplete():
    first = client.post("/profile", json={"answers": FULL}).json()
    again = client.post("/profile", json={"session_id": first["session_id"], "answers": {"bedrooms": None}}).json()
    assert again["complete"] is False and "bedrooms" in again["missing_required"]


@pytest.mark.parametrize("name, expected", [("home_electricity", "2"), ("vehicle_miles", "missing")])
def test_unanswered_choice_is_filled_as_intended(name, expected):
    task = rd.TASKS[name]
    frame = pd.DataFrame({**{c: ["2", "2", "1"] for c in task.categorical}, **{c: [1.0, 2.0, 3.0] for c in task.numeric}})
    encoder = rd.build_preprocessor(task).fit(frame)
    row = frame.iloc[[0]].copy()
    column = task.categorical[0]
    row[column] = np.nan
    out = encoder.transform(row)
    # home tasks: the most common code is switched on; vehicle_miles: no seen category is
    assert out.get(f"{column}_2", pd.Series([0.0])).iloc[0] == (1.0 if expected == "2" else 0.0)


def test_income_is_never_shown_as_a_driver():
    by_var = {"MONEYPY": 900.0, "TOTSQFT_EN": 500.0, "BA_climate": -100.0}
    assert [d["survey_variable"] for d in se.top_drivers(by_var, {}, 5)] == ["TOTSQFT_EN", "BA_climate"]
