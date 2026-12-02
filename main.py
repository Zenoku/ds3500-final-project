import sqlite3

from fastapi import FastAPI, HTTPException

from src import (
    DB_PATH, HouseFeatures, ModelNotFoundError, PredictionResponse,
    build_database, get_info, get_zip_codes, predict_price,
)

# Build the SQLite database from the CSV the first time the API starts.
if not DB_PATH.exists():
    build_database()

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


@app.post("/predict", response_model=PredictionResponse)
def predict(features: HouseFeatures):
    try:
        info = get_info()
    except ModelNotFoundError as e:
        raise HTTPException(status_code=503, detail=str(e))

    data = features.model_dump()
    # Reject category values the model never saw (clearer than a silent bad prediction).
    for col, allowed in info["categories"].items():
        if data[col] not in allowed:
            raise HTTPException(status_code=422, detail=f"Unknown {col}: {data[col]}")

    price = predict_price(data)
    return PredictionResponse(prediction=round(price, 2))


# ---------------- P2: house charts (add routes below) ----------------


# ---------------- P3: budget search (add routes below) ----------------
