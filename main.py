from datetime import date
import sqlite3

from fastapi import FastAPI, HTTPException, Path, Response

from src import (
    DB_PATH, HouseFeatures, ModelNotFoundError, PredictionResponse,
    build_database, get_info, get_zip_codes, predict_price,
)

from src.history import (
    delete_prediction, get_prediction, initialize_history, list_predictions, save_prediction,
)
from src.models import PredictionRecord

# Build the SQLite database from the CSV the first time the API starts.
if not DB_PATH.exists():
    build_database()
initialize_history()

app = FastAPI(title="Boston House Price API")


# ---------------- P1: price prediction ----------------
@app.get("/predict/options")
def predict_options():
    """Neighborhoods (from SQLite) and model metrics, for the Streamlit form."""
    try:
        info = get_info()
    except (ModelNotFoundError, FileNotFoundError, sqlite3.OperationalError) as e:
        raise HTTPException(status_code=503, detail=str(e))
    return {
        "zip_codes": get_zip_codes(),
        "property_types": info["categories"]["property_type"],
        "test_metrics": info["test"],
        "best_model": info["best_model"],
    }


def _predict_and_save(features: HouseFeatures) -> PredictionResponse:
    try:
        info = get_info()
    except ModelNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))

    data = features.model_dump()
    # Reject category values the model never saw (clearer than a silent bad prediction).
    for col, allowed in info["categories"].items():
        if data[col] not in allowed:
            raise HTTPException(status_code=422, detail=f"Unknown {col}: {data[col]}")

    price = round(predict_price(data), 2)
    save_prediction(features, price)
    return PredictionResponse(prediction=price)


@app.post("/predict", response_model=PredictionResponse)
def predict(features: HouseFeatures):
    return _predict_and_save(features)


@app.get("/history", response_model=list[PredictionRecord])
def history(
    neighborhood: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
):
    """List predictions, optionally filtered by neighborhood and inclusive UTC dates."""
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(status_code=422, detail="Start date must be on or before end date")
    return list_predictions(neighborhood, start_date, end_date)


def _require_history_record(record_id: int) -> PredictionRecord:
    record = get_prediction(record_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Prediction record not found")
    return record


@app.get("/history/{record_id}", response_model=PredictionRecord)
def history_record(record_id: int = Path(ge=1, le=2**63 - 1)):
    return _require_history_record(record_id)


@app.post("/history/{record_id}/predict", response_model=PredictionResponse)
def predict_saved_listing(record_id: int = Path(ge=1, le=2**63 - 1)):
    """Predict from stored inputs and save the result as a new record."""
    return _predict_and_save(_require_history_record(record_id).features)


@app.delete("/history/{record_id}", status_code=204, response_class=Response)
def remove_history_record(record_id: int = Path(ge=1, le=2**63 - 1)):
    if not delete_prediction(record_id):
        raise HTTPException(status_code=404, detail="Prediction record not found")
    return Response(status_code=204)
