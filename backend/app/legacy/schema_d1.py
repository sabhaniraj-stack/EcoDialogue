"""Strict extraction schema for Model A (the 19 D1 fields plus optional car details).

Allowed values come from the D1 audit (docs/data_audit_d1.md). Numeric ranges are
provisional plausibility bounds, wider than D1's observed ranges, to be tuned in phase 2.
"""
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

Sex = Literal["female", "male"]
BodyType = Literal["underweight", "normal", "overweight", "obese"]
Diet = Literal["omnivore", "pescatarian", "vegetarian", "vegan"]
Shower = Literal["less frequently", "daily", "twice a day", "more frequently"]
Heating = Literal["electricity", "natural gas", "coal", "wood"]
Transport = Literal["walk/bicycle", "public", "private"]
VehicleType = Literal["none", "petrol", "diesel", "hybrid", "lpg", "electric"]
SocialActivity = Literal["never", "sometimes", "often"]
AirTravel = Literal["never", "rarely", "frequently", "very frequently"]
WasteBag = Literal["small", "medium", "large", "extra large"]
EnergyEfficiency = Literal["No", "Sometimes", "Yes"]
RecyclingItem = Literal["Paper", "Plastic", "Glass", "Metal"]
CookingItem = Literal["Stove", "Oven", "Microwave", "Grill", "Airfryer"]

# D1 column name for each field, used by the feature builder.
D1_COLUMNS = {
    "sex": "Sex",
    "body_type": "Body Type",
    "diet": "Diet",
    "how_often_shower": "How Often Shower",
    "heating_energy_source": "Heating Energy Source",
    "transport": "Transport",
    "vehicle_type": "Vehicle Type",
    "social_activity": "Social Activity",
    "monthly_grocery_bill": "Monthly Grocery Bill",
    "air_travel_frequency": "Frequency of Traveling by Air",
    "vehicle_monthly_distance_km": "Vehicle Monthly Distance Km",
    "waste_bag_size": "Waste Bag Size",
    "waste_bag_weekly_count": "Waste Bag Weekly Count",
    "tv_pc_daily_hours": "How Long TV PC Daily Hour",
    "new_clothes_monthly": "How Many New Clothes Monthly",
    "internet_daily_hours": "How Long Internet Daily Hour",
    "energy_efficiency": "Energy efficiency",
    "recycling": "Recycling",
    "cooking_with": "Cooking_With",
}


class ExtractedProfile(BaseModel):
    """What the LLM extractor returns. Every field may be missing; nothing is guessed."""

    model_config = ConfigDict(extra="forbid")

    sex: Optional[Sex] = None
    body_type: Optional[BodyType] = None
    diet: Optional[Diet] = None
    how_often_shower: Optional[Shower] = None
    heating_energy_source: Optional[Heating] = None
    transport: Optional[Transport] = None
    vehicle_type: Optional[VehicleType] = None
    social_activity: Optional[SocialActivity] = None
    monthly_grocery_bill: Optional[float] = Field(None, ge=0, le=1000)
    air_travel_frequency: Optional[AirTravel] = None
    vehicle_monthly_distance_km: Optional[float] = Field(None, ge=0, le=10000)
    waste_bag_size: Optional[WasteBag] = None
    waste_bag_weekly_count: Optional[int] = Field(None, ge=0, le=14)
    tv_pc_daily_hours: Optional[float] = Field(None, ge=0, le=24)
    new_clothes_monthly: Optional[int] = Field(None, ge=0, le=50)
    internet_daily_hours: Optional[float] = Field(None, ge=0, le=24)
    energy_efficiency: Optional[EnergyEfficiency] = None
    recycling: Optional[list[RecyclingItem]] = None
    cooking_with: Optional[list[CookingItem]] = None

    # optional car details for the vehicle engine (not Model A inputs)
    car_make: Optional[str] = None
    car_model: Optional[str] = None
    car_year: Optional[int] = Field(None, ge=1990, le=2027)

    def required_fields(self) -> list[str]:
        """Fields Model A needs, given this profile.

        In D1, vehicle_type is blank ("none") unless transport is private, so a
        non-private user needs no vehicle question. Distance is always required.
        """
        return list(D1_COLUMNS)

    def missing(self) -> list[str]:
        """Fields still to ask the user about. [] means ready for confirmation."""
        out = []
        for f in self.required_fields():
            if getattr(self, f) is None:
                if f == "vehicle_type" and self.transport in ("public", "walk/bicycle"):
                    continue  # implied "none"
                out.append(f)
        return out

    def to_model_row(self) -> dict:
        """D1-column dict for the feature builder. Only call once missing() is empty."""
        if self.missing():
            raise ValueError(f"profile incomplete: {self.missing()}")
        row = {D1_COLUMNS[f]: getattr(self, f) for f in D1_COLUMNS}
        if row["Vehicle Type"] is None:
            row["Vehicle Type"] = "none"
        return row
