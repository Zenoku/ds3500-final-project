"""Download a minimal public Boston snapshot and produce auditable ML CSVs.

No owner names, mailing addresses or assessed values are requested.
Run: python -m scripts.prepare_boston --output /absolute/output/directory
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import time
import requests
import pandas as pd

BASE = 'https://gisportal.boston.gov/arcgis/rest/services/Assessing/properties_boston_gov/FeatureServer/'
FIELDS = 'pid,lu,lu_desc,full_address,zip_code,living_area,bed_rms,full_bth,hlf_bth,yr_built,overall_cond,num_parking'
RENAME = dict(pid='property_id', lu='property_type', lu_desc='property_type_description',
              full_address='address', zip_code='zip_code', living_area='living_area_sqft',
              bed_rms='bedrooms', full_bth='full_baths', hlf_bth='half_baths',
              yr_built='year_built', overall_cond='condition', num_parking='parking_spaces')


def query(layer, params):
    for attempt in range(5):
        try:
            r = requests.get(BASE + str(layer) + '/query', params={'f': 'json', **params}, timeout=60)
            r.raise_for_status()
            data = r.json()
            if 'error' in data:
                raise RuntimeError(data['error'])
            return data
        except (requests.RequestException, ValueError, RuntimeError):
            if attempt == 4:
                raise
            time.sleep(1 + attempt)


def download(out):
    raw = out / 'raw'
    raw.mkdir(parents=True, exist_ok=True)
    sales_path = raw / 'sales_2023_2025.json'
    if sales_path.exists():
        sales = json.loads(sales_path.read_text())
    else:
        sales = []
        where = "latest_sales_date >= DATE '2023-01-01' AND latest_sales_date < DATE '2026-01-01'"
        expected = query(11, {'where': where, 'returnCountOnly': 'true'})['count']
        for offset in range(0, expected, 2000):
            result = query(11, {'where': where, 'outFields': 'objectid,parcel_id,latest_sales_date,latest_sales_price',
                               'orderByFields': 'objectid', 'resultOffset': offset, 'resultRecordCount': 2000,
                               'returnGeometry': 'false'})
            sales.extend(f['attributes'] for f in result['features'])
            print(f'Sales downloaded: {len(sales)}/{expected}', flush=True)
        if len(sales) != expected or len({s['objectid'] for s in sales}) != expected:
            raise ValueError('Sales pagination count/unique ID check failed; retry a fresh snapshot.')
        sales_path.write_text(json.dumps(sales))
    ids = sorted({s['parcel_id'] for s in sales if s.get('parcel_id')})
    chunks = [ids[i:i+80] for i in range(0, len(ids), 80)]

    def fetch_chunk(item):
        index, chunk = item
        path = raw / f'properties_{index:04d}.json'
        if path.exists():
            return json.loads(path.read_text())
        where = 'pid IN (' + ','.join("'" + x.replace("'", "''") + "'" for x in chunk) + ')'
        result = query(0, {'where': where, 'outFields': FIELDS, 'returnGeometry': 'false',
                           'returnCentroid': 'true', 'outSR': 4326, 'resultRecordCount': 2000})
        if result.get('exceededTransferLimit'):
            raise ValueError('Property chunk exceeded server limit; reduce chunk size.')
        path.write_text(json.dumps(result['features']))
        return result['features']

    features = []
    with ThreadPoolExecutor(max_workers=4) as pool:
        for index, result in enumerate(pool.map(fetch_chunk, enumerate(chunks)), 1):
            features.extend(result)
            if index % 25 == 0 or index == len(chunks):
                print(f'Property batches: {index}/{len(chunks)}', flush=True)
    return sales, features


def clean(sales, features, out):
    sales = pd.DataFrame(sales).rename(columns={'parcel_id': 'property_id', 'latest_sales_date': 'sale_date',
                                               'latest_sales_price': 'sale_price'})
    sales['property_id'] = sales.property_id.astype('string').str.strip()
    rows = []
    for feature in features:
        row = {RENAME[k]: feature['attributes'].get(k) for k in RENAME}
        row.update(latitude=feature.get('centroid', {}).get('y'), longitude=feature.get('centroid', {}).get('x'))
        rows.append(row)
    props = pd.DataFrame(rows).drop_duplicates()
    # A condominium/unit can share a parcel polygon. Never randomly choose conflicting records.
    ambiguous = set(props.loc[props.property_id.duplicated(keep=False), 'property_id'])
    props = props[~props.property_id.isin(ambiguous)]
    sales_duplicates = set(sales.loc[sales.property_id.duplicated(keep=False), 'property_id'])
    merged = sales.merge(props, on='property_id', how='left', validate='many_to_one', indicator=True)
    numeric = ['sale_price', 'living_area_sqft', 'bedrooms', 'full_baths', 'half_baths', 'year_built',
               'latitude', 'longitude', 'parking_spaces']
    for column in numeric:
        merged[column] = pd.to_numeric(merged[column], errors='coerce')
    merged['sale_date'] = pd.to_datetime(merged.sale_date, errors='coerce')
    merged['exclusion_reason'] = ''
    def reject(mask, reason):
        merged.loc[mask & merged.exclusion_reason.eq(''), 'exclusion_reason'] = reason
    reject(~merged.property_id.str.fullmatch(r'\d{10}', na=False), 'invalid_property_id')
    reject(merged.property_id.isin(sales_duplicates), 'duplicate_sales_property_id')
    reject(merged.property_id.isin(ambiguous), 'conflicting_property_records')
    reject(merged['_merge'].ne('both'), 'property_not_matched')
    reject(~merged.property_type.isin(['R1', 'CD']), 'outside_single_family_or_condo_scope')
    reject(~merged.sale_date.between('2023-01-01', '2025-12-31'), 'invalid_sale_date')
    reject(~merged.sale_price.between(150000, 20000000), 'price_outside_project_scope')
    reject(~merged.living_area_sqft.between(200, 15000), 'invalid_or_out_of_scope_area')
    reject(~merged.bedrooms.between(0, 10) | merged.bedrooms.mod(1).ne(0), 'invalid_bedrooms')
    reject(~merged.full_baths.between(1, 10) | merged.full_baths.mod(1).ne(0), 'invalid_full_baths')
    reject(~merged.half_baths.between(0, 10) | merged.half_baths.mod(1).ne(0), 'invalid_half_baths')
    reject(~merged.year_built.between(1600, 2026) | merged.year_built.mod(1).ne(0), 'invalid_year_built')
    reject(~merged.latitude.between(42.20, 42.45) | ~merged.longitude.between(-71.22, -70.90), 'invalid_boston_coordinates')
    # Detect possibly bundled transfers without labelling every same-price sale invalid.
    merged['same_date_price_count'] = merged.groupby(['sale_date', 'sale_price'])['property_id'].transform('size')
    merged['review_same_date_price'] = merged.same_date_price_count.gt(1)
    merged['review_extreme_price_per_sqft'] = ~(merged.sale_price / merged.living_area_sqft).between(100, 3000)
    merged['review_future_construction'] = merged.year_built.gt(merged.sale_date.dt.year)
    merged['review_flag'] = merged[['review_same_date_price', 'review_extreme_price_per_sqft', 'review_future_construction']].any(axis=1)
    merged['sale_year'] = merged.sale_date.dt.year.astype('Int64')
    merged['assessment_fiscal_year'] = 2026
    merged['coordinate_source'] = 'Boston FY26 parcel polygon centroid (not entrance or surveyed house position)'
    clean = merged[merged.exclusion_reason.eq('')].copy()
    clean['zip_code'] = clean.zip_code.fillna('').astype(str).str.extract(r'(\d{5})', expand=False).fillna('Unknown')
    clean['condition'] = clean.condition.fillna('Unknown').astype(str).str.strip().replace('', 'Unknown')
    clean['split'] = clean.sale_year.map({2023: 'train', 2024: 'validation', 2025: 'test'})
    cols = ['property_id', 'address', 'zip_code', 'property_type', 'property_type_description', 'sale_date',
            'sale_year', 'sale_price', 'living_area_sqft', 'bedrooms', 'full_baths', 'half_baths', 'year_built',
            'condition', 'parking_spaces', 'latitude', 'longitude', 'assessment_fiscal_year', 'coordinate_source',
            'same_date_price_count', 'review_same_date_price', 'review_extreme_price_per_sqft', 'review_future_construction',
            'review_flag', 'split']
    clean = clean[cols].sort_values(['sale_date', 'property_id']).reset_index(drop=True)
    clean.sale_date = clean.sale_date.dt.strftime('%Y-%m-%d')
    clean.to_csv(out / 'boston_housing_clean.csv', index=False)
    ready = clean[~clean.review_flag].copy()
    ready.to_csv(out / 'boston_housing_model_ready.csv', index=False)
    for kind, label in [('CD', 'condos'), ('R1', 'single_family')]:
        ready[ready.property_type.eq(kind)].to_csv(out / f'boston_{label}_model_ready.csv', index=False)
    merged[merged.exclusion_reason.ne('')].drop(columns=['_merge']).to_csv(out / 'excluded_records.csv', index=False)
    clean[clean.review_flag].to_csv(out / 'review_records.csv', index=False)
    required = ['property_id', 'sale_price', 'living_area_sqft', 'bedrooms', 'full_baths', 'half_baths', 'year_built', 'latitude', 'longitude']
    assert len(clean) > 0 and not clean.property_id.duplicated().any()
    assert not clean[required].isna().any().any()
    assert len(clean) + merged.exclusion_reason.ne('').sum() == len(sales)
    report = {'retrieved_at_utc': datetime.now(timezone.utc).isoformat(), 'sources': [BASE+'11', BASE+'0'],
              'raw_sales_rows': len(sales), 'raw_property_geometry_rows': len(features),
              'conflicting_property_ids': len(ambiguous), 'matched_sales_rows': int(merged['_merge'].eq('both').sum()),
              'clean_rows': len(clean), 'model_ready_rows': len(ready),
              'review_rows': int(clean.review_flag.sum()),
              'exclusions': merged.loc[merged.exclusion_reason.ne(''), 'exclusion_reason'].value_counts().to_dict(),
              'clean_type_counts': clean.property_type.value_counts().to_dict(),
              'model_ready_type_counts': ready.property_type.value_counts().to_dict(),
              'model_ready_year_counts': {str(k): int(v) for k, v in ready.sale_year.value_counts().sort_index().items()},
              'date_range': [clean.sale_date.min(), clean.sale_date.max()],
              'model_ready_missing': ready.isna().sum().to_dict(),
              'price_summary': ready.sale_price.describe().to_dict(),
              'checks': {'unique_10_digit_id': True, 'required_values_complete': True, 'row_reconciliation': True},
              'limitations': ['Latest sale per property, not full transaction history.',
                  'FY26 attributes may postdate sale: retrospective estimation, not proven time-correct forecasting.',
                  'Price/area bounds and review flags are project heuristics, not certified arms-length sale validation.',
                  'Same date and price may be legitimate: flagged rows retained separately.',
                  'No assessment values, IDs, address or price-derived columns should be model features.',
                  'Coordinates are parcel centroids; condos may share locations. Not active listings.']}
    report['files_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(out.glob('*.csv'))}
    raw_files = sorted((out / 'raw').glob('*.json'))
    report['raw_files_sha256'] = {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in raw_files}
    if raw_files:
        report['download_window_utc'] = [datetime.fromtimestamp(t, timezone.utc).isoformat() for t in
                                        [min(p.stat().st_mtime for p in raw_files), max(p.stat().st_mtime for p in raw_files)]]
    (out / 'quality_report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False)+'\n')
    feature_spec = {
        'target': 'sale_price', 'target_units': 'USD (nominal at sale date)',
        'numeric_features': ['living_area_sqft', 'bedrooms', 'full_baths', 'half_baths', 'year_built', 'latitude', 'longitude'],
        'categorical_features': ['zip_code', 'property_type'],
        'optional_categorical_feature': 'condition (FY26 snapshot; exclude for stronger temporal caution)',
        'optional_numeric_feature': 'sale_year (only for sale-year-conditioned estimation; do not extrapolate a current price claim)',
        'excluded_from_features': ['property_id', 'address', 'sale_date', 'sale_price', 'same_date_price_count',
                                  'review_same_date_price', 'review_extreme_price_per_sqft', 'review_future_construction',
                                  'review_flag', 'split', 'assessment_fiscal_year', 'coordinate_source',
                                  'property_type_description', 'parking_spaces'],
        'time_split': {'train': 2023, 'validation': 2024, 'test': 2025},
        'evaluation_notes': 'Split before fitting preprocessors. Keep co-located condo units in one spatial group for a stricter supplementary evaluation. No price-based imputation or features. 2025 coverage is partial. FY26 attributes may postdate sales.'}
    (out / 'model_features.json').write_text(json.dumps(feature_spec, indent=2)+'\n')
    notes = f'''Boston Housing — cleaned public-data snapshot
Prepared from Boston official public GIS services. This is a project dataset, not a certified transaction registry.

START HERE
boston_condos_model_ready.csv: {report['model_ready_type_counts'].get('CD', 0):,} condos; recommended focused starting dataset.
boston_single_family_model_ready.csv: {report['model_ready_type_counts'].get('R1', 0):,} single-family homes.
boston_housing_model_ready.csv: {len(ready):,} combined homes; include property_type as a categorical feature.
boston_housing_clean.csv: {len(clean):,} scope-valid homes, including {report['review_rows']:,} pending-review records.
review_records.csv: scope-valid rows withheld by conservative review flags. Do not automatically call them bad sales.
excluded_records.csv: all other raw sales, with the FIRST applicable exclusion reason (exclusive counts).
quality_report.json: row reconciliation, missingness, type/year counts, source URLs and SHA256 checksums.
model_features.json: explicit training-feature allowlist, target and suggested temporal splits.
raw/: reproducible minimal public API snapshot. No owner names or mailing addresses were downloaded.

DATES AND SCOPE
Original date filter: 2023-01-01 through 2025-12-31; actual clean coverage {clean.sale_date.min()} through {clean.sale_date.max()}.
Snapshot: FY2026 property attributes. FY is the assessment fiscal year, NOT the sale year.
Source stores latest sale per property, not a complete history; 2025 is partial, and this is not a representative census of every sale.
Scope: property_type CD (condominium) and R1 (single-family), USD 150,000–20,000,000,
living_area_sqft 200–15,000, bedrooms integer 0–10, full baths integer 1–10,
half baths integer 0–10, year_built integer 1600–2026, coordinates within a broad Boston bounding box.
These are declared project bounds: valid lower-priced/large properties may be excluded; they are not proven data errors.
No price winsorization, label imputation, invented coordinates or inferred Ames quality scores.
No missing core inputs in model-ready CSV. parking_spaces remains optional with {int(ready.parking_spaces.isna().sum())} missing values and is excluded from the default model features.
condition missing/blank -> Unknown; ZIP missing/unparseable -> Unknown. Other missing core values are excluded.
10-digit property_id and 5-digit zip_code MUST be read as strings to preserve leading zeroes.

REVIEW FLAGS
Same sale date and exact price across multiple raw properties: possible bundle/transfer, but may be coincidence.
Price per square foot outside USD 100–3,000: review heuristic, not a market rule.
Construction year after sale year: possible snapshot mismatch/new construction.
Default model-ready export excludes ANY flagged row. Review file retains original prices for inspection.
This screening cannot prove transfers are arms-length; low/high-price filters change sample composition.

MODEL HANDOFF
Target is sale_price, an actual recorded latest-sale price. Assessed values were not downloaded or used.
Use model_features.json. IDs, address, review fields, same-date price counts and price-derived columns are NOT predictors.
Suggested train 2023 / validation 2024 / test 2025; fit encoding/scaling only on train, then evaluate untouched test.
Report MAE, RMSE, R2 and per-property-type performance. Do not report new-model metrics until retraining.
FY26 physical attributes may postdate sales; describe the task as retrospective estimation, not proven real-time forecasting.
Multiple condo units can share a building centroid; a building/location-group split is a useful stricter evaluation.

MAP AND IMAGERY
latitude/longitude are EPSG:4326 parcel polygon centroids returned by Boston, NOT surveyed entrances.
Addresses label parcels/units; units may share coordinates. These are historical sold homes, not available listings.
Esri aerial imagery and Google Street View are external services; imagery date need not equal sale date.
Google inline panorama requires GOOGLE_MAPS_EMBED_API_KEY with Maps Embed API enabled; no key was created or bundled.

SOURCES
{BASE}11
{BASE}0
https://content.boston.gov/departments/assessing/property-data-and-information
'''
    (out / 'DATA_README.txt').write_text(notes)
    print(json.dumps({k: report[k] for k in ['raw_sales_rows', 'clean_rows', 'model_ready_rows', 'review_rows', 'exclusions', 'model_ready_type_counts', 'date_range']}, indent=2), flush=True)
    return report


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    clean(*download(args.output), args.output)
