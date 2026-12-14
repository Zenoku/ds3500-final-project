# Boston Housing Explorer

**DS3500 Final Project — Option 1: ML Model Integration**

Explore recorded Boston home sales, estimate a historical sale price, compare saved estimates, and find similar homes on an interactive map. The application combines a Streamlit interface, a FastAPI server, a trained scikit-learn model and persistent SQLite storage.

## Open the application

**[Open the live Boston Housing Explorer demo](https://trucks-norman-biz-partition.trycloudflare.com/)**

The demo opens the updated **Overview** page with the house illustration and “Every home. A little more perspective.” heading. Use its navigation to visit Estimate, History, Insights, Comparables and Explore map. No installation or Google API key is needed to open the demo.

**Availability:** this is a temporary Cloudflare Tunnel, checked on December 14, 2026. It works only while the host computer, Streamlit and FastAPI are running and connected; it is not permanent hosting. If the link is unavailable, use the [Setup and run](#setup-and-run) instructions below to run the same interface from this repository. A GitHub repository displays source code and does not itself run this Python application. `localhost` links below work only after starting the application on your own computer.

For hosting independent of a developer’s computer, the repository includes a [Render deployment configuration](docs/DEPLOYMENT.md) with a supervised API/UI launcher and persistent SQLite storage. Cloud provisioning requires the account owner to sign in and approve paid resources; the temporary link above has not yet been replaced by a verified cloud URL.

For an existing checkout, pull the latest `main` and restart both application processes. In the second terminal, activate the same environment **and remain in the repository root** before starting Streamlit. Confirm you are running `app/streamlit_app.py` from this checkout, rather than an older project copy.

## How the application works

```text
Streamlit pages → HTTP requests → FastAPI
                                  ├── Trained model: price estimates and evaluation report
                                  └── SQLite: recorded properties and prediction history
```

The interface obtains application data through HTTP requests. The API validates inputs, queries stored properties, runs predictions and saves results. A selected map property can be estimated directly from its stored SQLite inputs, so the database is part of the prediction workflow.

## Team contributions

Each member's feature is available in the combined application. The links below identify the corresponding feature branches, pull requests and tests; the Boston integration also includes shared schema and model-report compatibility work.

| Team member | Implemented feature and user action | Related tests | Feature PRs |
| --- | --- | --- | --- |
| **Neil** (`Zenoku`) | **Model and price-prediction feature owner:** baseline model training and evaluation, `POST /predict`, and the Streamlit input/result page; subsequent Boston model and data preparation updates. Boston adaptation and final integration were completed collaboratively. | [test_predict.py](tests/test_predict.py): valid inputs return a sensible price; invalid or missing inputs return 422. | [#7: Prediction](https://github.com/Zenoku/ds3500-final-project/pull/7), [#10: Boston prediction update](https://github.com/Zenoku/ds3500-final-project/pull/10) — `feature/prediction` |
| **Jiayuan Yang** (`Jiayuan-Yang`) | Prediction history: save, retrieve, filter, replay and delete estimates; select two saved estimates to compare prices and changed inputs. | [test_history.py](tests/test_history.py): persistence, filtering, replay and deletion. [test_history_comparison.py](tests/test_history_comparison.py): two-record comparison and filter behavior. | [#5: Prediction history](https://github.com/Zenoku/ds3500-final-project/pull/5), [#9: Boston saved-estimate comparison](https://github.com/Zenoku/ds3500-final-project/pull/9) — `feature/prediction-history`, `feature/jiayuan-updates` |
| **Ruichen Yang** (`vincentyang518`) | Model insights and comparable homes: inspect held-out metrics, feature importance and prediction plots; query similar sales; select a home and two recommendations on a map with linked imagery. Boston cleaning and combined-app integration connect these features to the served model and SQLite. | [test_explorer.py](tests/test_explorer.py): report export and comparable-query behavior. [test_property_map.py](tests/test_property_map.py): recommendation ranking and map behavior. [test_boston.py](tests/test_boston.py): Boston cleaning, recommendations and imagery URL handling. [test_boston_production.py](tests/test_boston_production.py): served-model/report agreement, disjoint evaluation groups and stored-property predictions. | [#2: Insights/comparables](https://github.com/Zenoku/ds3500-final-project/pull/2), [#3: Property map](https://github.com/Zenoku/ds3500-final-project/pull/3), [#8: Boston data/imagery](https://github.com/Zenoku/ds3500-final-project/pull/8) — `feature/model-insights-comparables`, `feature/property-recommendation-map`, `feature/boston-data-streetview` |

The insights and map tests cover the Boston modules and fixtures; `test_boston.py` and `test_boston_production.py` additionally check data preparation and integration with the combined API. PR discussions, reviews and commit history are available through the linked GitHub records.

## Setup and run

Use **Python 3.12**. Clone the repository and run these commands from its root:

```bash
git clone https://github.com/Zenoku/ds3500-final-project.git
cd ds3500-final-project
python -m venv .venv
```

Activate the environment:

```bash
# macOS / Linux
source .venv/bin/activate
```

```powershell
# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install the combined application's dependencies:

```bash
python -m pip install -r requirements.txt
```

Start FastAPI:

```bash
python -m uvicorn main:app --reload
```

Wait until the API terminal displays **“Application startup complete”**. Open **http://127.0.0.1:8000/predict/options** and confirm that JSON loads; the first request may take longer while the model loads. Leave the API running.

In a second terminal, change into the same repository root, activate the same environment and start Streamlit:

```bash
python -m streamlit run app/streamlit_app.py
```

Open **http://localhost:8501**. API documentation is available at **http://127.0.0.1:8000/docs**.

The cleaned dataset and active trained model are checked into the repository; no initial download or training is necessary. On first API startup, the application imports `data/BostonHousing.csv` into `data/boston.db` and initializes prediction history. Re-importing the property table preserves history.

| Optional environment variable | Purpose |
| --- | --- |
| `API_URL` | API address used by Streamlit; default `http://127.0.0.1:8000`. |
| `BOSTON_DB_PATH` | Override the SQLite file; default `data/boston.db`. |
| `GOOGLE_MAPS_EMBED_API_KEY` | Enable the optional embedded Street View panel with a Maps Embed API key. Set this in the Streamlit process's environment; do not commit credentials. |

An internet connection is needed for map tiles and imagery. Core prediction, history and analysis run locally without a Google key. Street View can also be opened through the external Google Maps link.

## Pages and demo workflow

Use the top navigation to move between Overview, Estimate, History, Insights, Comparables and Explore map. Overview introduces the workflow with direct links to the feature pages.

1. **Estimate:** choose a property type, ZIP code and recorded address. The selected parcel supplies its location and initial attributes. Edit living area, bedrooms, full/half baths or construction year, then estimate and save.
2. **History:** view saved estimates and their model IDs, filter by ZIP/date, look up a record, predict again or delete it. Under **Compare saved predictions**, select two records; the first is the baseline and the displayed price difference is the second minus the first.
3. **Insights:** inspect MAE, RMSE, R², permutation importance and the predicted-versus-actual plot exported from the exact served model. Hover over chart points and zoom/pan the prediction plot.
4. **Comparables:** query recorded sales with the same ZIP, property type and bedroom count within a chosen area tolerance.
5. **Explore map:** select a home from the list or a map pin, inspect two similar historical sales, and zoom/pan the street-labelled map. The linked panel provides aerial imagery and Street View access. **Estimate selected home and save to history** uses that property's stored database inputs.

For a short demonstration, save two estimates, compare them in history, inspect the model's error metrics, then select a home and its recommendations on the map.

## Data sources and preparation

The active snapshot contains **11,358 properties**: **9,298 condominiums (`CD`)** and **2,060 single-family homes (`R1`)**. Latest recorded sales range from **2023-01-03 to 2025-10-30**; 2025 coverage is partial. Physical attributes are from **FY2026**.

Public City of Boston ArcGIS sources:

- [Latest-sale table](https://gisportal.boston.gov/arcgis/rest/services/Assessing/properties_boston_gov/FeatureServer/11): property ID, latest sale date and sale price.
- [Property layer](https://gisportal.boston.gov/arcgis/rest/services/Assessing/properties_boston_gov/FeatureServer/0): property attributes and parcel geometry used for location.

[prepare_boston.py](scripts/prepare_boston.py) joins records by property ID, checks types and bounds, and separates excluded or review-flagged records. The checked-in model-ready snapshot excludes pending-review records. [boston_snapshot.json](data/boston_snapshot.json) records source URLs, retrieval time, row counts and the SHA-256 checksum verified when loading `data/BostonHousing.csv`. See [Boston data preparation](docs/BOSTON_DATA.md) for collection and cleaning details.

All public data-loader and preprocessing entry points use this same snapshot and nine-input schema, including latitude and longitude. `data/BostonHousing.csv` is the single checked-in training and application dataset.

## Active model and evaluation

**Feature owner: Neil.** Model training, evaluation and price prediction are Neil's project responsibility. His baseline model and prediction workflow form the foundation of this feature. Boston model adaptation, the shared input schema, and alignment of the served model with its analysis report were completed as team integration work.

The combined API loads the following matching artifacts through [src/predictor.py](src/predictor.py):

| Artifact | Purpose |
| --- | --- |
| `model/boston/model.joblib` | Fitted pipeline, ordered inputs, dataset label and model ID. |
| `model/boston/metrics.json` | Validation results, held-out metrics, sample counts and metadata. |
| `model/boston/model_info.json` | Metrics, permutation importance and sampled prediction points returned by `/model-info`. |
| `model/boston/split_manifest.csv` | Auditable year/building-group split and final-fit membership. |

The nine inputs are living area, bedrooms, full baths, half baths, construction year, latitude, longitude, ZIP code and property type. Property ID, address, sale date, sale price and price-derived fields are excluded from the model inputs. ZIP codes stay strings with leading zeros.

A linear regression and a random forest are compared using 2024 validation MAE. The selected random forest is refit on eligible 2023–2024 data and evaluated on all **3,217 held-out 2025 properties**. Earlier rows sharing a test parcel centroid are excluded from fitting; validation centroid groups are also excluded from model-selection training. The final fit contains **5,134 rows**.

| Held-out metric | Active model result |
| --- | --- |
| MAE | $226,264 |
| RMSE | $477,442 |
| R² | 0.761 |

Regenerate the **active** model, report and split manifest with:

```bash
python -m model.train
```

**One model for the whole application:** training, prediction, saved-estimate replay and model insights use the artifact set above. Shared paths are defined in `model/artifacts.py`. Only the selected model is saved; linear regression remains a training-time baseline. Superseded root-level model files and the unsupported Ames training script have been removed from the active tree; their history remains in Git.

The API caches the loaded model and metadata in process memory. On each load request it checks both artifact paths and modification timestamps; a changed signature reloads them. This avoids deserializing the same model for every prediction. This server-side model cache has no TTL and does not cache predictions, history or comparable-query responses. The Streamlit interface separately caches the recorded property catalog for 300 seconds, keyed by API URL and property type, to avoid repeated full-catalog downloads when selecting homes. The UI catalog cache expires after that TTL; predictions, history and model reports remain live HTTP requests.

## API overview

| Endpoint | User-facing result |
| --- | --- |
| `GET /predict/options` | Available ZIP codes, property types, model ID, metrics and limitations. |
| `POST /predict` | Validate nine Boston inputs, estimate a price and save a history record. |
| `GET /history` | Retrieve saved estimates; optional ZIP, property-type and inclusive date filters. |
| `GET /history/{id}` | Retrieve one stored estimate and its inputs. |
| `POST /history/{id}/predict` | Reuse stored inputs with the current model and save a new record. |
| `DELETE /history/{id}` | Delete the selected record. |
| `GET /model-info` | Retrieve evaluation results tied to the served model ID. |
| `GET /comparables` | Query similar recorded sales from SQLite. |
| `GET /boston/properties` | Retrieve stored Boston property records for selectors and the map. |
| `GET /boston/properties/{pid}/recommendations` | Retrieve the selected home and two ranked same-type recommendations, preferring the same ZIP. |
| `POST /boston/properties/{pid}/predict` | Estimate directly from the selected property's stored inputs and save history. |

See [Boston integration](docs/BOSTON_INTEGRATION.md) for request fields, validation and response contracts.

## Tests

Run the complete suite from the repository root:

```bash
python -m pytest -q
```

Tests cover prediction validation, database persistence, saved-estimate comparison, data cleaning, recommendation filters and ranking, and agreement between the fitted model and its evaluation report. [test_model_contract.py](tests/test_model_contract.py) additionally checks that public loaders retain all nine inputs, training and serving share one artifact set, and incompatible model schemas are rejected. Database tests use temporary SQLite files.

For the live HTTP Streamlit smoke test, start a separate API against a temporary database, then run the UI check in another terminal:

```bash
# Terminal 1: macOS / Linux; use a disposable database path.
BOSTON_DB_PATH=/tmp/ds3500-boston-smoke.db python -m uvicorn main:app --port 8016
```

```bash
# Terminal 2: macOS / Linux.
API_URL=http://127.0.0.1:8016 python -m scripts.smoke_boston_production
```

This check exercises all six pages, both property types, form/map predictions and history over real HTTP. It saves estimates, so use a disposable database. It does not verify third-party imagery availability or optional Google iframe coverage.

## Limitations

- Estimates concern **historical nominal sale prices**, not current market appraisals or active listings.
- FY2026 attributes can postdate sales. A temporal split does not by itself establish strictly point-in-time forecasting.
- The data contains the latest sale per property, not a complete transaction history. Cleaning heuristics do not certify arms-length transfers or a representative market sample.
- MAE and RMSE describe aggregate held-out error, not an individual confidence interval. Feature importance describes model reliance, not causation.
- ZIP codes are geographic areas, not neighborhood names. Coordinates are parcel centroids; condo units can share locations. Rounded centroid groups reduce leakage but do not perfectly identify every physical building.
- Map recommendations are similar **recorded sales**. Sale price is excluded from ranking. Nearby pins may be offset in screen pixels for visibility without changing coordinates.
- Aerial imagery is attributed to Esri and its imagery contributors. Its date varies; it is not a verified facade photo. Street View coverage depends on the provider. No AI-generated house imagery is used.

## Repository guide

- `main.py`, `src/`: combined API, input validation, model loading and history storage.
- `app/`: combined Streamlit application and feature pages.
- `explorer/`: Boston property and comparable-home queries, recommendation logic, model-report routes and export, map layers, imagery panel and shared page design.
- `data_pipeline/`, `scripts/`: data loading, validation, preparation and smoke checks.
- `model/train.py`, `model/boston/`: active training workflow and versioned artifacts.
- `tests/`: unit and integration tests.
- `docs/BOSTON_INTEGRATION.md`: current combined-app contract.


## Interface and motion

The combined interface uses a shared light theme, top navigation, responsive layouts and CSS transitions. The Overview includes a local architectural SVG illustration, floating details and scroll-reveal feature cards; all charts and controls remain native Streamlit components. There is no scroll interception or additional animation JavaScript. Browsers without CSS scroll-timeline support show the content normally. The interface respects the operating system's reduced-motion setting and retains visible keyboard focus indicators.
