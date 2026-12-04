"""Supplement the chosen Kaggle rows with documented approximate property locations."""
import argparse
from contextlib import closing
from io import BytesIO
import json
from pathlib import Path
import sqlite3
import warnings
import pandas as pd
import requests
import rdata

SOURCE_URL = "https://raw.githubusercontent.com/topepo/AmesHousing/4fe17239bf753268defc8c2fa7c055a10e97fe2d/data/ames_geo.rda"


def import_coordinates(db_path, geo):
    required = {"PID", "Longitude", "Latitude"}
    if not required.issubset(geo.columns):
        raise ValueError("Coordinate data needs PID, Longitude and Latitude.")
    geo = geo.copy()
    geo["PID"] = geo.PID.astype(str).str.zfill(10)
    if geo.PID.duplicated().any():
        raise ValueError("Coordinate PIDs must be unique.")
    for field, low, high in [("Latitude", 41.9, 42.2), ("Longitude", -93.8, -93.4)]:
        geo[field] = pd.to_numeric(geo[field], errors="raise")
        if not geo[field].between(low, high).all():
            raise ValueError("Coordinates are missing or outside the Ames area.")
    lookup = geo.set_index("PID")
    with closing(sqlite3.connect(db_path)) as db, db:
        ids = [row[0] for row in db.execute("SELECT source_id FROM comparable_homes")]
        records = []
        unmatched = []
        for original_id in ids:
            normalized = original_id.zfill(10)
            if normalized in lookup.index:
                row = lookup.loc[normalized]
                records.append((original_id, float(row.Latitude), float(row.Longitude), SOURCE_URL))
            else:
                unmatched.append(original_id)
        if not records:
            raise ValueError("No source PIDs matched; existing coordinate data was not changed.")
        db.execute("""CREATE TABLE IF NOT EXISTS property_locations (
            source_id TEXT PRIMARY KEY, latitude REAL NOT NULL,
            longitude REAL NOT NULL, source_url TEXT NOT NULL)""")
        db.execute("DELETE FROM property_locations")
        db.executemany("INSERT INTO property_locations VALUES (?, ?, ?, ?)", records)
    return {"total_homes": len(ids), "mapped_homes": len(records), "unmatched_ids": unmatched, "source_url": SOURCE_URL}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", default="data/housing.sqlite3")
    args = parser.parse_args()
    response = requests.get(SOURCE_URL, timeout=60)
    response.raise_for_status()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        geo = rdata.conversion.convert(rdata.parser.parse_data(response.content))["ames_geo"]
    result = import_coordinates(args.db, geo)
    Path("data/coordinate_coverage.json").write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
