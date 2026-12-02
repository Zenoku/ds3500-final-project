from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "boston_housing_model_ready.csv"


def load_housing(path: Path = CSV_PATH) -> pd.DataFrame:
    return pd.read_csv(path, dtype={"property_id": str, "zip_code": str})
