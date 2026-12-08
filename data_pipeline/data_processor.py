"""Compatibility entry point for the canonical nine-input Boston schema."""
import pandas as pd
from data_pipeline.boston import (
    TARGET, NUMERIC_FEATURES, CATEGORICAL_FEATURES, FEATURES, validate_boston,
)


def clean_housing(df: pd.DataFrame) -> pd.DataFrame:
    """Validate complete Boston records; retain coordinates and provenance columns."""
    return validate_boston(df)
