"""Build small Boston SQLite databases for tests through the real import path."""
import pandas as pd
from scripts.import_boston import import_boston

DEFAULTS = dict(zip_code="02114", property_type="CD", sale_date="2024-06-01", sale_year=2024,
                sale_price=700000, living_area_sqft=1000, bedrooms=2, full_baths=1, half_baths=0,
                year_built=1990, latitude=42.36, longitude=-71.06, review_flag="False")


def pid(number):
    return f"{number:010d}"


def make_homes_db(tmp_path, homes, name="homes.db"):
    """`homes` maps a number to field overrides, e.g. {1: {"living_area_sqft": 1200}}."""
    rows = [dict(DEFAULTS, property_id=pid(n), address=f"{n} Test ST, BOSTON, MA", **fields)
            for n, fields in homes.items()]
    csv = tmp_path / "homes.csv"
    pd.DataFrame(rows).to_csv(csv, index=False)
    db = tmp_path / name
    import_boston(csv, db)
    return db
