"""Mount build_insights_router(...) on the team's existing FastAPI application."""
import logging
from pathlib import Path
import sqlite3
from fastapi import APIRouter, HTTPException, Query
from pydantic import ValidationError
from explorer.database import query_comparables, list_neighborhoods
from explorer.schemas import ModelInfo, ComparableResults

logger = logging.getLogger(__name__)


def build_insights_router(db_path, model_info_path):
    router = APIRouter(tags=["Model insights & comparable homes"])
    # No response caching: fresh report and database reads on each request.
    @router.get("/model-info", response_model=ModelInfo)
    def model_info():
        try:
            return ModelInfo.model_validate_json(Path(model_info_path).read_text(encoding="utf-8"))
        except (OSError, ValueError, ValidationError):
            logger.exception("Model evaluation report unavailable")
            raise HTTPException(503, "Model report unavailable. Export held-out results with explorer.export.export_model_info.")

    @router.get("/comparables/neighborhoods", response_model=list[str])
    def neighborhoods():
        try:
            return list_neighborhoods(db_path)
        except sqlite3.Error:
            logger.exception("Comparable data unavailable")
            raise HTTPException(503, "Comparable data unavailable. Run scripts.import_comparables first.")

    @router.get("/comparables", response_model=ComparableResults)
    def comparables(
        neighborhood: str = Query(min_length=1, max_length=40),
        living_area: float = Query(gt=0, le=10000, allow_inf_nan=False),
        bedrooms: int = Query(ge=0, le=10),
        size_tolerance: float = Query(0.2, ge=0, le=0.5, allow_inf_nan=False),
        limit: int = Query(10, ge=1, le=50),
    ):
        try:
            return query_comparables(db_path, neighborhood, living_area, bedrooms, size_tolerance, limit)
        except sqlite3.Error:
            logger.exception("Could not query comparable homes")
            raise HTTPException(503, "Comparable data unavailable. Run scripts.import_comparables first.")
    return router
