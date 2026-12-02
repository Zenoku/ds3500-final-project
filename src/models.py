from datetime import datetime

from pydantic import BaseModel, Field

# ---- feature/prediction ----
class HouseFeatures(BaseModel):
    living_area_sqft: float = Field(ge=200, le=10000)
    bedrooms: int = Field(ge=0, le=10)
    full_baths: int = Field(ge=0, le=8)
    half_baths: int = Field(ge=0, le=5)
    year_built: int = Field(ge=1800, le=2026)
    zip_code: str = Field(min_length=1)
    property_type: str = Field(min_length=1)


class PredictionResponse(BaseModel):
    prediction: float


class PredictionRecord(BaseModel):
    id: int
    features: HouseFeatures
    predicted_price: float
    created_at: datetime
