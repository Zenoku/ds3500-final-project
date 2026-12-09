"""Model report and comparable-home routes, mounted on the main FastAPI application."""
import logging
import sqlite3
from pathlib import Path
from fastapi import APIRouter, HTTPException, Query
from pydantic import ValidationError
from explorer.database import query_comparables
from explorer.schemas import ModelInfo, ComparableResults

logger = logging.getLogger(__name__)


def _value(setting):
    """Settings may be fixed values or callables, so tests and config can change them at request time."""
    return setting() if callable(setting) else setting


def build_insights_router(db_path, report_path, served_model_id=None):
    """`served_model_id`, when given, must return the served model's ID; a report for another model is refused."""
    router = APIRouter(tags=["Model insights & comparable homes"])
    # No response caching: fresh report and database reads on each request.

    @router.get("/model-info", response_model=ModelInfo)
    def model_info():
        try:
            report = ModelInfo.model_validate_json(Path(_value(report_path)).read_text(encoding="utf-8"))
            if served_model_id is not None and report.model_id != served_model_id():
                raise ValueError("Report and served model do not match")
            return report
        except (OSError, ValueError, ValidationError) as error:
            logger.exception("Model evaluation report unavailable")
            raise HTTPException(503, f"Model report unavailable: {error}")

    @router.get("/comparables", response_model=ComparableResults)
    def comparables(
        zip_code: str = Query(pattern=r"^0[0-9]{4}$"),
        property_type: str = Query(pattern="^(CD|R1)$"),
        living_area_sqft: float = Query(ge=200, le=15000, allow_inf_nan=False),
        bedrooms: int = Query(ge=0, le=10),
        size_tolerance: float = Query(0.25, ge=0, le=1, allow_inf_nan=False),
        limit: int = Query(10, ge=1, le=50),
    ):
        try:
            return query_comparables(_value(db_path), zip_code, property_type,
                                     living_area_sqft, bedrooms, size_tolerance, limit)
        except sqlite3.Error:
            logger.exception("Could not query comparable homes")
            raise HTTPException(503, "Boston database unavailable; start the API to build it or run scripts.import_boston.")
    return router
