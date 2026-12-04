"""Versioned Boston snapshot and the shared model input schema."""
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
CSV_PATH = ROOT / 'data/BostonHousing.csv'
DATASET = 'Boston official residential sales, 2023–2025 (partial 2025); FY2026 attributes'
NUMERIC_FEATURES = ['living_area_sqft', 'bedrooms', 'full_baths', 'half_baths', 'year_built', 'latitude', 'longitude']
CATEGORICAL_FEATURES = ['zip_code', 'property_type']
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES
TARGET = 'sale_price'
LIMITATIONS = [
    'Recorded historical sale prices in nominal USD, not current listings or a current-market appraisal.',
    'FY2026 physical attributes may postdate sales; strict point-in-time forecasting is not established.',
    'Latest sale per property, not complete transaction history. 2025 coverage is partial.',
    'Cleaning and review heuristics do not certify arms-length transfers or a representative market sample.',
    'ZIP codes are geographic areas, not neighborhood names. Parcel centroids are approximate; condo units may share them.',
    'MAE and RMSE measure aggregate held-out error; neither is an individual prediction interval.',
]


def validate_boston(frame):
    required = FEATURES + [TARGET, 'property_id', 'sale_date', 'sale_year', 'latitude', 'longitude', 'address', 'review_flag']
    if not set(required).issubset(frame.columns) or frame.empty:
        raise ValueError('Boston snapshot is empty or missing required columns.')
    frame = frame.copy()
    frame['property_id'] = frame.property_id.astype('string')
    frame['zip_code'] = frame.zip_code.astype('string')
    if not frame.property_id.str.fullmatch(r'\d{10}', na=False).all() or frame.property_id.duplicated().any():
        raise ValueError('Boston property IDs must be unique 10-digit strings.')
    if not frame.zip_code.str.fullmatch(r'\d{5}', na=False).all() or not frame.property_type.isin(['CD', 'R1']).all():
        raise ValueError('Expected Boston ZIP codes and CD/R1 residential types.')
    bounds = dict(living_area_sqft=(200,15000), bedrooms=(0,10), full_baths=(1,10),
                  half_baths=(0,10), year_built=(1600,2026), sale_price=(150000,20000000),
                  latitude=(42.20,42.45), longitude=(-71.22,-70.90))
    for column, (lower,upper) in bounds.items():
        frame[column] = pd.to_numeric(frame[column], errors='raise')
        if not np.isfinite(frame[column]).all() or not frame[column].between(lower,upper).all():
            raise ValueError(f'Invalid Boston {column}.')
    for column in ['bedrooms','full_baths','half_baths','year_built','sale_year']:
        if frame[column].isna().any() or frame[column].mod(1).ne(0).any():
            raise ValueError(f'Expected integral {column}.')
        frame[column] = frame[column].astype(int)
    dates = pd.to_datetime(frame.sale_date, errors='raise')
    if not dates.between('2023-01-01','2025-12-31').all() or not dates.dt.year.eq(frame.sale_year).all():
        raise ValueError('Sale dates and years must agree within the 2023–2025 snapshot.')
    if frame.review_flag.astype(str).str.lower().ne('false').any() or frame[required].isna().any().any():
        raise ValueError('Use the model-ready snapshot with complete core fields.')
    return frame


def load_boston():
    expected = json.loads((ROOT/'data/boston_snapshot.json').read_text())['sha256']
    if hashlib.sha256(CSV_PATH.read_bytes()).hexdigest() != expected:
        raise ValueError('Boston snapshot checksum mismatch; update provenance explicitly.')
    return validate_boston(pd.read_csv(CSV_PATH, dtype={'property_id':'string','zip_code':'string'}))


def building_groups(frame):
    """Group shared parcel centroids to avoid condo-location leakage into holdout."""
    return frame.apply(lambda row: f'{row.latitude:.6f},{row.longitude:.6f}', axis=1)
