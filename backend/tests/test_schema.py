import ast
import sys
from pathlib import Path

import pandas as pd
import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.legacy.schema_d1 import D1_COLUMNS, ExtractedProfile  # noqa: E402

D1 = Path(__file__).resolve().parents[2] / "data/raw/d1_carbon_emission.csv"


def test_empty_profile_is_missing_everything_but_vehicle_logic():
    assert len(ExtractedProfile().missing()) == 19


def test_public_transport_needs_no_vehicle_type():
    p = ExtractedProfile(transport="public")
    assert "vehicle_type" not in p.missing()
    p = ExtractedProfile(transport="private")
    assert "vehicle_type" in p.missing()


def test_rejects_unknown_value_and_extra_field():
    with pytest.raises(ValidationError):
        ExtractedProfile(diet="carnivore")
    with pytest.raises(ValidationError):
        ExtractedProfile(favourite_colour="green")


def test_rejects_out_of_range():
    with pytest.raises(ValidationError):
        ExtractedProfile(tv_pc_daily_hours=30)


@pytest.mark.skipif(not D1.exists(), reason="run scripts/download_d1.py first")
def test_every_d1_row_validates_and_round_trips():
    df = pd.read_csv(D1)
    assert set(D1_COLUMNS.values()) == set(df.columns) - {"CarbonEmission"}
    inv = {v: k for k, v in D1_COLUMNS.items()}
    for rec in df.head(500).to_dict("records"):
        rec.pop("CarbonEmission")
        kw = {inv[k]: v for k, v in rec.items() if pd.notna(v)}
        kw["recycling"] = ast.literal_eval(rec["Recycling"])
        kw["cooking_with"] = ast.literal_eval(rec["Cooking_With"])
        p = ExtractedProfile(**kw)
        assert p.missing() == []
        p.to_model_row()
