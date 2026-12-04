# Boston data and linked imagery preview

This work is on `feature/boston-data-streetview`, based on the existing map branch. The team's Ames API and model remain available. No Person 1 code was changed or monitored.

## Prepare a reproducible snapshot

```bash
python -m scripts.prepare_boston --output /absolute/path/to/boston-housing
python -m scripts.import_boston /absolute/path/to/boston-housing/boston_housing_model_ready.csv
python -m uvicorn person3.boston_api:app --host 127.0.0.1 --port 8015
```

In another terminal:

```bash
python -m streamlit run person3/boston_page.py --server.port 8515
```

For the combined repository, use Python 3.12 and install `requirements.txt`. The earlier `requirements-person3.txt` pins a standalone environment and should only be installed in a separate virtual environment. Optional environment variables: `BOSTON_DB_PATH` for the separate database and `BOSTON_API_URL` for the preview backend. SQLite reads and parameterized filters drive property selection and recommendations.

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

`person3.street_view.render_street_view` also integrates into the existing Ames map. A selected map point drives the right-hand imagery panel.

- Aerial image: live Esri World Imagery export, with attribution. No local copy or generated facade photo is supplied. Location is the image center and imagery dates vary. [Source and terms](https://goto.arcgisonline.com/maps/World_Imagery).
- Panorama: official Google Maps Embed Street View URL when the app's environment has `GOOGLE_MAPS_EMBED_API_KEY`; otherwise a working official keyless Maps URL opens Google Street View in another tab. The keyless link does not claim to be an inline panorama.
- [Maps Embed setup](https://developers.google.com/maps/documentation/embed/get-api-key): enable Maps Embed API in an existing Google Cloud project, configure a browser key restricted to this API and intended HTTP referrers (for example localhost on the selected port and the eventual deployed origin), and set it in the launch environment. Do not commit keys. Browser Embed keys are visible to page users by design; restrictions are required.
- Google may show no panorama, an adjacent street, or a different frontage; the centroid is not a camera or front-door position. Unconfigured keys, disabled API, missing coverage and quota failures are shown by the provider iframe. Do not claim end-to-end panorama validation until a configured key and actual location have been tested.
- This is a 360-degree photo panorama integration, not a reconstructed 3D model or AI-generated real estate image.

The preview does not enroll in a paid service, create API credentials, scrape listing photos, or train Person 1's replacement model.
