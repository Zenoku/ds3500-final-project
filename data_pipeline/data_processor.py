import pandas as pd

TARGET = "sale_price"
NUMERIC_FEATURES = ["living_area_sqft", "bedrooms", "full_baths", "half_baths", "year_built"]
CATEGORICAL_FEATURES = ["zip_code", "property_type"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def clean_housing(df: pd.DataFrame):
    """Keep only the columns we use and drop rows with missing values."""
    keep = ["property_id", "split"] + FEATURES + [TARGET]
    return df[keep].dropna().reset_index(drop=True)
