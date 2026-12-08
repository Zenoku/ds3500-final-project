"""Public response contracts shared by export and API validation."""
from typing import List
from pydantic import BaseModel, ConfigDict, Field

class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

class Metrics(StrictModel):
    mae: float = Field(ge=0)
    rmse: float = Field(ge=0)
    r2: float

class FeatureImportance(StrictModel):
    feature: str
    importance: float
    std: float = Field(ge=0)

class EvaluationPoint(StrictModel):
    actual: float = Field(gt=0)
    predicted: float

class ModelInfo(StrictModel):
    schema_version: int = Field(ge=1, le=1)
    model_id: str = Field(min_length=1)
    model_name: str = Field(min_length=1)
    generated_at: str
    dataset: str
    split_description: str = Field(min_length=1)
    test_rows: int = Field(ge=2)
    metrics: Metrics
    importance_method: str
    feature_importances: List[FeatureImportance] = Field(min_length=1)
    evaluation_points: List[EvaluationPoint] = Field(min_length=2, max_length=2000)
    notes: List[str]

class ComparableHome(StrictModel):
    source_id: str
    neighborhood: str
    living_area: float
    bedrooms: int
    bathrooms: int
    year_built: int
    overall_quality: int
    sale_year: int
    sale_price: float
    size_difference_sqft: float

class ComparableResults(StrictModel):
    neighborhood: str
    living_area: float
    bedrooms: int
    size_tolerance: float
    min_area: float
    max_area: float
    count: int
    homes: List[ComparableHome]
    price_basis: str = "Actual historical sale price in USD, not a model prediction."
