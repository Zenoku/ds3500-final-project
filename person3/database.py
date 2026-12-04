"""Independent read-only comparable-home queries; no prediction-history ownership."""
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3
import pandas as pd

COLUMNS = {"PID": "source_id", "Neighborhood": "neighborhood", "Gr Liv Area": "living_area",
           "Bedroom AbvGr": "bedrooms", "Full Bath": "bathrooms", "Year Built": "year_built",
           "Overall Qual": "overall_quality", "Yr Sold": "sale_year", "SalePrice": "sale_price"}
DDL = """CREATE TABLE IF NOT EXISTS comparable_homes (
    source_id TEXT PRIMARY KEY, neighborhood TEXT NOT NULL,
    living_area REAL NOT NULL CHECK(living_area > 0), bedrooms INTEGER NOT NULL,
    bathrooms INTEGER NOT NULL, year_built INTEGER NOT NULL,
    overall_quality INTEGER NOT NULL, sale_year INTEGER NOT NULL,
    sale_price REAL NOT NULL CHECK(sale_price > 0))"""


def import_ames(csv_path, db_path, *, replace=False):
    """Import selected real sale fields. Reject malformed rows instead of inventing values."""
    frame = pd.read_csv(csv_path, dtype={"PID": "string"})
    missing = set(COLUMNS) - set(frame.columns)
    if missing:
        raise ValueError(f"Missing Ames columns: {sorted(missing)}")
    frame = frame[list(COLUMNS)].rename(columns=COLUMNS)
    if frame.isna().any().any():
        raise ValueError("Selected comparable columns contain missing values; clean the source first.")
    for column in list(COLUMNS.values())[2:]:
        frame[column] = pd.to_numeric(frame[column], errors="raise")
        if not frame[column].map(lambda v: float('-inf') < v < float('inf')).all():
            raise ValueError(f"Nonfinite values in {column}")
    for column in ["bedrooms", "bathrooms", "year_built", "overall_quality", "sale_year"]:
        if not (frame[column] % 1 == 0).all():
            raise ValueError(f"Expected integers in {column}")
        frame[column] = frame[column].astype(int)
    if (frame.living_area <= 0).any() or (frame.sale_price <= 0).any():
        raise ValueError("Area and sale price must be positive.")
    if frame.source_id.duplicated().any():
        raise ValueError("Duplicate PID values; do not silently discard distinct records.")
    frame.neighborhood = frame.neighborhood.str.strip()
    if (frame.neighborhood == "").any():
        raise ValueError("Neighborhood cannot be empty.")
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(path)) as db, db:
        db.execute(DDL)
        if db.execute("SELECT COUNT(*) FROM comparable_homes").fetchone()[0] and not replace:
            raise ValueError("Comparable table already has data; use --replace explicitly to rebuild it.")
        if replace:
            db.execute("DELETE FROM comparable_homes")
        db.executemany("INSERT INTO comparable_homes VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                       frame.itertuples(index=False, name=None))
        db.execute("CREATE INDEX IF NOT EXISTS idx_comparable_filters ON comparable_homes(neighborhood, bedrooms, living_area)")
    return len(frame)


@contextmanager
def connect_readonly(path):
    # mode=ro avoids accidentally creating an empty DB when configuration is wrong.
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        yield db
    finally:
        db.close()


def query_comparables(path, neighborhood, living_area, bedrooms, size_tolerance, limit):
    lower, upper = living_area * (1 - size_tolerance), living_area * (1 + size_tolerance)
    with connect_readonly(path) as db:
        rows = db.execute("""SELECT *, ABS(living_area - ?) AS size_difference_sqft
            FROM comparable_homes WHERE neighborhood = ? AND bedrooms = ?
            AND living_area BETWEEN ? AND ?
            ORDER BY size_difference_sqft ASC, source_id ASC LIMIT ?""",
            (living_area, neighborhood, bedrooms, lower, upper, limit)).fetchall()
    homes = [dict(row) for row in rows]
    return {"neighborhood": neighborhood, "living_area": living_area, "bedrooms": bedrooms,
            "size_tolerance": size_tolerance, "min_area": lower, "max_area": upper,
            "count": len(homes), "homes": homes}


def list_neighborhoods(path):
    with connect_readonly(path) as db:
        return [row[0] for row in db.execute("SELECT DISTINCT neighborhood FROM comparable_homes ORDER BY neighborhood")]
