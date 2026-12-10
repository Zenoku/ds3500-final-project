import os
import sqlite3
from pathlib import Path
from data_pipeline.boston import CSV_PATH, load_boston
from scripts.import_boston import import_boston

ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("BOSTON_DB_PATH", ROOT / "data/boston.db"))

def build_database():
    """Rebuild the Boston homes table from the checked-in CSV; prediction history is preserved."""
    load_boston()
    import_boston(CSV_PATH, DB_PATH)

def get_connection():
    if not DB_PATH.exists():
        raise FileNotFoundError("Boston database missing. Start the API to build it.")
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn
