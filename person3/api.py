"""Standalone development host; production integration needs only include_router."""
import os
from pathlib import Path
from fastapi import FastAPI
from person3.router import build_insights_router

ROOT = Path(__file__).resolve().parents[1]
app = FastAPI(title="DS3500 Person 3: Model Insights & Comparable Homes")
app.include_router(build_insights_router(
    os.environ.get("HOUSE_DB_PATH", ROOT / "data" / "housing.sqlite3"),
    os.environ.get("MODEL_INFO_PATH", ROOT / "models" / "model_info.json")))

from person3.property_map import build_property_map_router
app.include_router(build_property_map_router(
    os.environ.get("HOUSE_DB_PATH", ROOT / "data" / "housing.sqlite3")))
