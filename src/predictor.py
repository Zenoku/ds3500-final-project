import json
import math
import joblib
import pandas as pd

from model.artifacts import MODEL_PATH, METRICS_PATH, REPORT_PATH
from data_pipeline.boston import FEATURES, DATASET
_cache = {}

class ModelNotFoundError(Exception):
    """Boston model missing or model/report versions do not agree."""

def _load():
    try:
        signature = (str(MODEL_PATH), MODEL_PATH.stat().st_mtime_ns,
                     str(METRICS_PATH), METRICS_PATH.stat().st_mtime_ns)
        if _cache.get("signature") != signature:
            bundle = joblib.load(MODEL_PATH)
            info = json.loads(METRICS_PATH.read_text())
            if (bundle["model_id"] != info["model_id"] or bundle["dataset"] != info["dataset"]
                    or bundle["features"] != info["features"] or info["features"] != FEATURES
                    or info["dataset"] != DATASET
                    or list(bundle["model"].feature_names_in_) != FEATURES
                    or not info["model_id"].startswith("boston-")):
                raise ValueError("Boston model and metadata do not match.")
            _cache.clear()
            _cache.update(model=bundle["model"], info=info, signature=signature)
        return _cache["model"], _cache["info"]
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        raise ModelNotFoundError("Boston model unavailable or inconsistent. Run python -m model.train.") from error

def get_info():
    return _load()[1]

def predict(features):
    model, info = _load()
    row = pd.DataFrame([features])[info["features"]]
    price = float(model.predict(row)[0])
    if not math.isfinite(price) or price <= 0:
        raise ValueError("These features did not produce a valid price.")
    return price
