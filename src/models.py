from datetime import datetime
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class HouseFeatures(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    living_area_sqft: float = Field(ge=200, le=15000)
    bedrooms: int = Field(ge=0, le=10)
    full_baths: int = Field(ge=1, le=10)
    half_baths: int = Field(ge=0, le=10)
    year_built: int = Field(ge=1600, le=2026)
    latitude: float = Field(ge=42.20, le=42.45)
    longitude: float = Field(ge=-71.22, le=-70.90)
    zip_code: str = Field(pattern=r"^0[0-9]{4}$")
    property_type: Literal["CD", "R1"]

class PredictionResponse(BaseModel):
    prediction: float = Field(gt=0)
    model_id: str
    dataset: str = "Boston"

class PredictionRecord(BaseModel):
    id: int
    features: HouseFeatures
    predicted_price: float
    created_at: datetime
    model_id: str
    dataset: str = "Boston"
