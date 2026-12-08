from datetime import date
from contextlib import closing
import json
import sqlite3

from src import database
from explorer.boston_api import build_boston_router
from explorer.schemas import ModelInfo
from src.predictor import REPORT_PATH
from data_pipeline.boston import FEATURES

from fastapi import FastAPI, HTTPException, Path, Query, Response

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
else:
    with closing(database.get_connection()) as connection:
        has_homes = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='boston_homes'").fetchone()
    if not has_homes:
        build_database()
initialize_history()

app = FastAPI(title="Boston House Price API")


# ---------------- P1: price prediction ----------------
@app.get("/predict/options")
def predict_options():
    """Boston ZIP areas from SQLite and the served model metadata."""
    try:
        info = get_info()
        zip_codes = get_zip_codes()
    except (ModelNotFoundError, FileNotFoundError, sqlite3.OperationalError) as e:
        raise HTTPException(status_code=503, detail=str(e))
    return {
        "categories": {"zip_code": zip_codes, "property_type": ["CD", "R1"]},
        "dataset": info["dataset"], "model_id": info["model_id"],
        "limits": info["limits"],
        "test_metrics": info["test"],
        "best_model": info["best_model"],
    }


def _predict_and_save(features: HouseFeatures) -> PredictionResponse:
    try:
        info = get_info()
    except ModelNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))

    data = features.model_dump()
    # Restrict requests to categories in the documented Boston snapshot.
    for col, allowed in info["categories"].items():
        if str(data[col]) not in allowed:
            raise HTTPException(status_code=422, detail=f"Unknown {col}: {data[col]!r}")

    try:
        price = round(predict_price(data), 2)
    except (ModelNotFoundError, ValueError) as error:
        raise HTTPException(503, str(error))
    save_prediction(features, price, info["model_id"])
    return PredictionResponse(prediction=price, model_id=info["model_id"])


@app.post("/predict", response_model=PredictionResponse)
def predict(features: HouseFeatures):
    return _predict_and_save(features)


@app.get("/history", response_model=list[PredictionRecord])
def history(
    zip_code: str | None = Query(None, pattern=r"^0[0-9]{4}$"),
    property_type: str | None = Query(None, pattern="^(CD|R1)$"),
    start_date: date | None = None,
    end_date: date | None = None,
):
    """List predictions, optionally filtered by ZIP code and inclusive UTC dates."""
    if start_date is not None and end_date is not None and start_date > end_date:
        raise HTTPException(status_code=422, detail="Start date must be on or before end date")
    return list_predictions(zip_code, start_date, end_date, property_type)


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


# Boston map and comparables share the prediction application's SQLite database.
app.include_router(build_boston_router(lambda: database.DB_PATH))

@app.get('/model-info', response_model=ModelInfo)
def model_info():
    try:
        report = ModelInfo.model_validate(json.loads(REPORT_PATH.read_text()))
        if report.model_id != get_info()['model_id']:
            raise ValueError('Report and served model do not match')
        return report
    except (OSError, ValueError, ModelNotFoundError) as error:
        raise HTTPException(503, str(error))

@app.get('/comparables')
def comparables(zip_code: str = Query(pattern=r'^0[0-9]{4}$'),
                property_type: str = Query(pattern='^(CD|R1)$'),
                living_area_sqft: float = Query(ge=200, le=15000),
                bedrooms: int = Query(ge=0, le=10),
                size_tolerance: float = Query(.25, ge=0, le=1),
                limit: int = Query(10, ge=1, le=50)):
    with closing(database.get_connection()) as db:
        homes = [dict(r) for r in db.execute(
            'SELECT * FROM boston_homes WHERE zip_code=? AND property_type=? AND bedrooms=? '
            'AND living_area_sqft BETWEEN ? AND ? ORDER BY ABS(living_area_sqft-?), property_id LIMIT ?',
            (zip_code, property_type, bedrooms, living_area_sqft*(1-size_tolerance),
             living_area_sqft*(1+size_tolerance), living_area_sqft, limit))]
    return {'count': len(homes), 'homes': homes,
            'price_basis': 'Recorded historical sale prices, not active listings or model predictions.'}

@app.post('/boston/properties/{property_id}/predict', response_model=PredictionResponse)
def predict_property(property_id: str = Path(pattern=r'^[0-9]{10}$')):
    with closing(database.get_connection()) as db:
        row = db.execute('SELECT * FROM boston_homes WHERE property_id=?', (property_id,)).fetchone()
    if row is None:
        raise HTTPException(404, 'Property not found')
    return _predict_and_save(HouseFeatures(**{key: row[key] for key in FEATURES}))
