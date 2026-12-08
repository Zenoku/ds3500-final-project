"""Public loader for the same Boston snapshot used by training and the API."""
from pathlib import Path
import pandas as pd
from data_pipeline.boston import CSV_PATH, load_boston, validate_boston


def load_housing(path: Path = CSV_PATH) -> pd.DataFrame:
    if Path(path).resolve() == CSV_PATH.resolve():
        return load_boston()
    return validate_boston(pd.read_csv(path, dtype={'property_id': 'string', 'zip_code': 'string'}))
