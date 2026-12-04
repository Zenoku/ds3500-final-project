"""Import the conservative Boston CSV into its own SQLite table/database."""
import argparse
from pathlib import Path
import sqlite3
from contextlib import closing
import pandas as pd


def import_boston(csv_path, db_path):
    frame = pd.read_csv(csv_path, dtype={'property_id': str, 'zip_code': str})
    if frame.empty or frame.property_id.duplicated().any() or not frame.property_id.str.fullmatch(r'\d{10}').all():
        raise ValueError('Expected nonempty unique 10-digit property IDs.')
    if frame.review_flag.astype(str).str.lower().ne('false').any():
        raise ValueError('Use the model_ready file, without pending review flags.')
    columns = ['property_id', 'address', 'zip_code', 'property_type', 'sale_date', 'sale_year', 'sale_price',
               'living_area_sqft', 'bedrooms', 'full_baths', 'half_baths', 'year_built', 'latitude', 'longitude']
    if frame[columns].isna().any().any():
        raise ValueError('Missing core map fields.')
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(db_path)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS boston_homes (property_id TEXT PRIMARY KEY, address TEXT, zip_code TEXT, property_type TEXT, sale_date TEXT, sale_year INTEGER, sale_price REAL, living_area_sqft REAL, bedrooms INTEGER, full_baths INTEGER, half_baths INTEGER, year_built INTEGER, latitude REAL, longitude REAL)')
        db.execute('DELETE FROM boston_homes')
        db.executemany('INSERT INTO boston_homes VALUES ('+','.join('?' for _ in columns)+')', frame[columns].itertuples(index=False, name=None))
        db.execute('CREATE INDEX IF NOT EXISTS idx_boston_type_zip ON boston_homes(property_type, zip_code)')
    return len(frame)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('csv', type=Path)
    parser.add_argument('--db', type=Path, default=Path('data/boston.sqlite3'))
    args = parser.parse_args()
    print(f'Imported {import_boston(args.csv, args.db)} Boston homes into {args.db}')
