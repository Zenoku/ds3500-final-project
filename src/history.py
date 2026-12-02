"""SQLite persistence for prediction history and saved listing inputs."""

from contextlib import closing
from datetime import date, datetime, timezone
import json

from src.database import get_connection
from src.models import HouseFeatures, PredictionRecord


def initialize_history():
    """Add the history table to both new and existing Ames databases."""
    with closing(get_connection()) as conn, conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS predictions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                features TEXT NOT NULL,
                predicted_price REAL NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS predictions_created_at
            ON predictions (created_at DESC, id DESC)
        """)


def save_prediction(features: HouseFeatures, price: float):
    timestamp = datetime.now(timezone.utc).isoformat(timespec="microseconds")
    with closing(get_connection()) as conn, conn:
        conn.execute(
            "INSERT INTO predictions (features, predicted_price, created_at) VALUES (?, ?, ?)",
            (features.model_dump_json(), price, timestamp),
        )


def _record(row) -> PredictionRecord:
    return PredictionRecord(
        id=row["id"],
        features=json.loads(row["features"]),
        predicted_price=row["predicted_price"],
        created_at=row["created_at"],
    )


def list_predictions(
    neighborhood: str | None = None,
    start_date: date | None = None,
    end_date: date | None = None,
) -> list[PredictionRecord]:
    query = "SELECT * FROM predictions WHERE 1 = 1"
    params = []
    if neighborhood is not None:
        query += " AND json_extract(features, '$.neighborhood') = ? COLLATE NOCASE"
        params.append(neighborhood)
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
