"""SQLite persistence for prediction history and saved listing inputs."""

from contextlib import closing
from datetime import date, datetime, timezone
import json

from src.database import get_connection
from src.models import HouseFeatures, PredictionRecord


def initialize_history():
    """Add the history table to both new and existing Boston databases."""
    with closing(get_connection()) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                features TEXT NOT NULL,
                predicted_price REAL NOT NULL,
                created_at TEXT NOT NULL,
                model_id TEXT NOT NULL DEFAULT 'boston-unversioned'
            )
        """)
        columns = {row[1] for row in conn.execute("PRAGMA table_info(predictions)")}
        if "model_id" not in columns:
            conn.execute("ALTER TABLE predictions ADD COLUMN model_id TEXT NOT NULL DEFAULT 'boston-unversioned'")
        conn.execute("""
            CREATE INDEX IF NOT EXISTS predictions_created_at
            ON predictions (created_at DESC, id DESC)
        """)


def save_prediction(features: HouseFeatures, price: float, model_id: str):
    timestamp = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    with closing(get_connection()) as conn, conn:
        conn.execute(
            "INSERT INTO predictions (features, predicted_price, created_at, model_id) VALUES (?, ?, ?, ?)",
            (features.model_dump_json(), price, timestamp, model_id),
        )


def _record(row) -> PredictionRecord:
    return PredictionRecord(
        id=row["id"],
        features=json.loads(row["features"]),
        predicted_price=row["predicted_price"],
        created_at=row["created_at"],
        model_id=row["model_id"],
    )


def list_predictions(
    zip_code: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
    property_type: str | None = None,
) -> list[PredictionRecord]:
    query = "SELECT * FROM predictions WHERE 1 = 1"
    params = []
    if zip_code is not None:
        query += " AND json_extract(features, '$.zip_code') = ?"
        params.append(zip_code)
    if property_type is not None:
        query += " AND json_extract(features, '$.property_type') = ?"
        params.append(property_type)
    if start_date is not None:
        query += " AND created_at >= ?"
        params.append(start_date.isoformat())
    if end_date is not None:
        query += " AND created_at <= ?"
        params.append(f"{end_date.isoformat()}T23:59:59.999999+00:00")
    query += " ORDER BY created_at DESC, id DESC"
    with closing(get_connection()) as conn:
        return [_record(row) for row in conn.execute(query, params)]


def get_prediction(record_id: int) -> PredictionRecord | None:
    with closing(get_connection()) as conn:
        row = conn.execute("SELECT * FROM predictions WHERE id = ?", (record_id,)).fetchone()
    return _record(row) if row is not None else None


def delete_prediction(record_id: int) -> bool:
    with closing(get_connection()) as conn, conn:
        result = conn.execute("DELETE FROM predictions WHERE id = ?", (record_id,))
        return result.rowcount == 1
