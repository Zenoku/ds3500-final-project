# Boston migration contract

The default API and all five feature pages now share `data/boston.db`, with `boston_homes` for historical properties and `predictions` for user estimates. Importing homes preserves predictions. Ames history in `data/ames.db` is retained separately because its input schema and model differ. Do not copy Ames prediction rows into the Boston table.

## Prediction payload

```json
{
  "living_area_sqft": 1500,
  "bedrooms": 3,
  "full_baths": 2,
  "half_baths": 0,
  "year_built": 1975,
  "latitude": 42.35,
  "longitude": -71.08,
  "zip_code": "02118",
  "property_type": "CD"
}
```

`CD` means condominium; `R1` means single-family. ZIP codes remain strings with their leading zero. Coordinates come from the selected stored property's parcel centroid. ZIP is not a neighborhood name. ID, address, sale price/date, price per square foot and assessed value are excluded from model features. The UI does not invent Ames basement/garage/quality attributes.

`POST /predict` returns `prediction`, `model_id`, `dataset` and saves those inputs in SQLite. Missing, extra, out-of-bounds or unknown categorical values return 422.

| Route | Contract |
| --- | --- |
| `GET /predict/options` | ZIP values from SQLite; categories, model ID, test metrics and limitations |
| `GET /history` | Optional exact `zip_code`, `property_type`, inclusive `start_date`, `end_date`; newest first |
| `GET /history/{id}` | Stored inputs, estimate, UTC timestamp and model ID |
| `POST /history/{id}/predict` | Reuse stored inputs, save a new estimate under the currently served model |
| `DELETE /history/{id}` | Remove one record, HTTP 204 |
| `GET /model-info` | Strict exported metrics/importance/scatter schema; model ID must match served artifact |
| `GET /comparables` | Required ZIP, type, `living_area_sqft`, bedrooms; optional size_tolerance (default .25), limit (default 10) |
| `GET /boston/properties` | Optional property_type (default CD), zip_code; real stored home rows |
| `GET /boston/properties/{pid}/recommendations` | Selected home and two ranked same-type homes, preferring same ZIP; actual sale price excluded from ranking |
| `POST /boston/properties/{pid}/predict` | Read the property's model inputs directly from SQLite, predict and save history |

For a saved-prediction comparison feature, compare the nine new `features` keys and show `model_id`. Old Ames `neighborhood`, `gr_liv_area`, quality and garage keys are no longer accepted by the default API. No edits have been made to teammates' fork branches.

## Artifacts and provenance

The application retains one fitted model under `model/boston/`. Shared training/serving paths live in `model/artifacts.py`; all public data-loader and preprocessing exports use the same nine-feature schema and `data/BostonHousing.csv`. Superseded root-level model files and the old Ames training script have been removed. Linear regression is evaluated as a baseline during training, but only the selected model is persisted.

`model/boston/model.joblib` bundles the pipeline, ordered features, dataset and model ID. `metrics.json` contains selection results, per-type test errors, dataset checksum and counts. `model_info.json` is exported from the exact fitted artifact's pipeline and held-out data; `split_manifest.csv` makes the year/building partition auditable. A checksum mismatch prevents loading the CSV. `data/boston_snapshot.json` records the two public City of Boston ArcGIS source layers. Owners and assessment values are not included.

Sale coverage: 2023-01-03 through 2025-10-30, partial 2025. Attributes: FY2026. Parcel centroids rounded to six decimals define building groups; this is a practical leakage control, not a guarantee that every physical building is perfectly identified. Earlier groups overlapping 2025 are purged; model selection uses disjoint 2023/2024 groups. Historical attribute timing and sample selection remain limitations even with these controls.

## Checks

```bash
python -m pytest -q
```

For the live HTTP UI smoke, start the API against a temporary database in one terminal:

```bash
BOSTON_DB_PATH=/tmp/ds3500-boston-smoke.db python -m uvicorn main:app --port 8016
```

Then run (the smoke saves predictions, so use the temporary database above):

```bash
API_URL=http://127.0.0.1:8016 python -m scripts.smoke_boston_production
```

This covers all combined pages, both property types, form/map prediction and history. It does not validate optional paid Google iframe coverage, aerial image recency or third-party map availability.
