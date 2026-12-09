"""Read-only SQLite queries over the stored Boston homes (`boston_homes` table)."""
from contextlib import contextmanager
from pathlib import Path
import sqlite3


@contextmanager
def connect_readonly(path):
    # mode=ro avoids accidentally creating an empty DB when configuration is wrong.
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    try:
        yield db
    finally:
        db.close()


def query_comparables(path, zip_code, property_type, living_area_sqft, bedrooms, size_tolerance, limit):
    """Recorded sales in the same ZIP, property type and bedroom count within an area band."""
    lower = living_area_sqft * (1 - size_tolerance)
    upper = living_area_sqft * (1 + size_tolerance)
    with connect_readonly(path) as db:
        rows = db.execute("""SELECT *, ABS(living_area_sqft - ?) AS size_difference_sqft
            FROM boston_homes WHERE zip_code = ? AND property_type = ? AND bedrooms = ?
            AND living_area_sqft BETWEEN ? AND ?
            ORDER BY size_difference_sqft ASC, property_id ASC LIMIT ?""",
            (living_area_sqft, zip_code, property_type, bedrooms, lower, upper, limit)).fetchall()
    homes = [dict(row) for row in rows]
    return {"zip_code": zip_code, "property_type": property_type,
            "living_area_sqft": living_area_sqft, "bedrooms": bedrooms,
            "size_tolerance": size_tolerance, "min_area": lower, "max_area": upper,
            "count": len(homes), "homes": homes}
