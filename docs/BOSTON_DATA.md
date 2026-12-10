# Boston data, recommendations and imagery

This document covers how the Boston snapshot is built and checked, the property recommendation logic, and the imagery panel on the Property Map page. For the combined application's API contract and model artifacts, see [BOSTON_INTEGRATION.md](BOSTON_INTEGRATION.md). To run the full app, follow the root [README](../README.md).

## Prepare a reproducible snapshot (optional)

The checked-in `data/BostonHousing.csv` and `data/boston_snapshot.json` are enough to run the app. Rebuilding the snapshot downloads public City of Boston data and writes to a directory you choose. If you replace the checked-in CSV, update the checksum in `data/boston_snapshot.json` deliberately, because loading fails on a mismatch.

```bash
python -m scripts.prepare_boston --output /absolute/path/to/boston-housing
python -m scripts.import_boston /absolute/path/to/boston-housing/boston_housing_model_ready.csv
```

A standalone map preview is also available without the full app. It reads `data/boston.db`, which does not exist in a fresh clone (the main API creates it on first start). Create it from the checked-in CSV first, then start the property API and, in a second terminal, the page. Run all commands from the repository root with the virtual environment active:

```bash
python -m scripts.import_boston data/BostonHousing.csv
python -m uvicorn explorer.boston_api:app --host 127.0.0.1 --port 8015
```

```bash
BOSTON_API_URL=http://127.0.0.1:8015 python -m streamlit run explorer/boston_page.py --server.port 8515
```

On Windows PowerShell, set the variable first with `$env:BOSTON_API_URL = "http://127.0.0.1:8015"` (the default is the same address, so it can be omitted). Without the import step the API returns `503 Boston database unavailable`.

Use Python 3.12 and the root `requirements.txt`. Optional environment variables: `BOSTON_DB_PATH` for the SQLite file (default `data/boston.db`) and `BOSTON_API_URL` for the preview page's backend. SQLite reads and parameterized filters drive property selection and recommendations.

Boston API:

- `GET /boston/properties?property_type=CD&zip_code=02114` — `CD` or `R1`; ZIP optional.
- `GET /boston/properties/{10-digit-property-id}/recommendations` — selected home plus up to two others.

Same property type is mandatory. Prefer same ZIP when there are at least two candidates; otherwise expand. Score relative area, bedroom, bath and construction-year differences plus distance. No sale price in ranking. Condo units can share buildings and are labelled by their full unit address.

## Data semantics and checks

Source: [Boston public GIS service](https://gisportal.boston.gov/arcgis/rest/services/Assessing/properties_boston_gov/FeatureServer). Table 11 provides latest recorded sale per parcel; layer 0 provides FY26 physical attributes and parcel geometry. The pipeline requests no owner names, mailing addresses or assessment values.

Raw 2023–2025 sales are matched on exact string property ID. Conflicting duplicate property records are excluded. Centroids requested in EPSG:4326 are preserved, not geocoded or invented. CSVs preserve price, source date and original scope-valid numeric values. Missing core values are rejected; condition missingness is labelled Unknown, optional parking is retained missing and excluded from default model inputs.

Every excluded row receives its first applicable reason. Scope-valid records with suspicious price-per-area, same-date/same-price transfers, or post-sale construction years are retained for review and excluded from the conservative model-ready export. These are heuristics, not verified sale-validity codes. Some legitimate sales will be excluded. Read the generated `DATA_README.txt`, `quality_report.json` and `model_features.json` before training.

Predict actual recorded `sale_price`, not assessment. No report is fabricated for this replacement dataset. FY26 attributes may postdate transactions; these snapshots cannot establish strictly time-correct historical features. Suggested temporal splits are 2023/2024/2025; 2025 coverage is partial. Repeated condo buildings can leak across splits: report an additional building/location-group evaluation if feasible. Fit all learned preprocessing on training only.

## Real imagery panel

`explorer.street_view.render_street_view` powers the imagery panel on the Property Map page. The selected home's location drives the right-hand panel.

- Aerial image: live Esri World Imagery export, with attribution. No local copy or generated facade photo is supplied. Location is the image center and imagery dates vary. [Source and terms](https://goto.arcgisonline.com/maps/World_Imagery).
- Panorama: official Google Maps Embed Street View URL when the app's environment has `GOOGLE_MAPS_EMBED_API_KEY`; otherwise a working official keyless Maps URL opens Google Street View in another tab. The keyless link does not claim to be an inline panorama.
- [Maps Embed setup](https://developers.google.com/maps/documentation/embed/get-api-key): enable Maps Embed API in an existing Google Cloud project, configure a browser key restricted to this API and intended HTTP referrers (for example localhost on the selected port and the eventual deployed origin), and set it in the launch environment. Do not commit keys. Browser Embed keys are visible to page users by design; restrictions are required.
- Google may show no panorama, an adjacent street, or a different frontage; the centroid is not a camera or front-door position. Unconfigured keys, disabled API, missing coverage and quota failures are shown by the provider iframe. Do not claim end-to-end panorama validation until a configured key and actual location have been tested.
- This is a 360-degree photo panorama integration, not a reconstructed 3D model or AI-generated real estate image.

The imagery panel does not enroll in a paid service, create API credentials or scrape listing photos.
