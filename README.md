# Boston Housing Explorer

DS3500 Option 1: a Streamlit application backed by FastAPI, SQLite and a trained price model.
The team has switched from Ames to **Boston official housing data**. The default application, saved predictions, model report, comparable sales and map now use the same Boston snapshot.

## Run locally

Use Python 3.12 from the repository root:

```bash
python -m pip install -r requirements.txt
python -m uvicorn main:app --reload
```

In a second terminal:

```bash
python -m streamlit run app/streamlit_app.py
```

The API imports the checked-in `data/BostonHousing.csv` into `data/boston.db` on first start. No data download or mapping API key is required to run the core app. Override the DB with `BOSTON_DB_PATH`; set `API_URL` for Streamlit if the API is not on `http://127.0.0.1:8000`.

## Pages

- **Predict Price:** choose an actual Boston address to locate the property, edit area, bedrooms, full/half baths and construction year, then estimate and save.
- **Prediction History:** retrieve, filter by ZIP/date, replay or delete saved inputs. Select two saved estimates to see the price difference and changed inputs. Each row records the model ID. Existing Ames history stays in its separate database.
- **Model Insights:** held-out MAE, RMSE, R², permutation importance and predicted-versus-actual plot from the exact served model.
- **Comparable Homes:** SQLite queries for same ZIP, property type and bedrooms within an area tolerance. Prices shown are recorded sales.
- **Property Map:** select a home and see two similar historical sales as pins, street labels, zoom/pan, an aerial panel and Street View link. Estimate the selected home directly from its stored SQLite inputs.

The map uses parcel centroids; condo units may share a building location. Aerial images and external Street View are real third-party imagery, not AI reconstructions or verified house-front photos. Inline Street View is optional with `GOOGLE_MAPS_EMBED_API_KEY` (enable the Maps Embed API). Without a key, the ordinary Street View link remains available. See [Boston integration](docs/BOSTON_INTEGRATION.md).

## Data and evaluation

11,358 cleaned properties: 9,298 condos and 2,060 single-family homes, with latest recorded sales between January 2023 and October 2025. Physical attributes are from FY2026. Sources, retrieval time and CSV checksum are in `data/boston_snapshot.json`; collection and cleaning are implemented in `scripts/prepare_boston.py`. This is a latest-sale snapshot, not complete transaction history or active listings. Project review rules exclude suspicious records without certifying arms-length transactions.

The random forest is selected on 2024 validation MAE against a linear regression baseline, then refit on 2023–2024. All 3,217 2025 rows are held out, and earlier rows sharing test building centroids are excluded from fitting. Validation building groups are also excluded from model-selection training. The final fit has 5,134 rows.

The checked-in model has **MAE $226,264, RMSE $477,442, R² 0.761** on the 2025 test set. These are retrospective historical estimates: FY26 attributes can postdate sales, and this evaluation does not establish strictly point-in-time forecasting or current market value. MAE is aggregate error, not a confidence interval for a particular home.

Regenerate the Boston artifact, report and split manifest:

```bash
python -m model.train
python -m pytest -q
```

The original Ames CSV, model and training script (`model/train_ames.py`) remain for reference. Earlier standalone `person3.api`, `person3.ui` and `docs/PERSON3.md` describe the legacy Ames prototype; the current combined app is **`main:app` plus `app/streamlit_app.py`**. Do not mix dependencies from `requirements-person3.txt` with the combined application's root requirements.

## Prediction history contribution

Jiayuan Yang implemented prediction history and saved estimate comparison. The tests are in `tests/test_history.py` and `tests/test_history_comparison.py`.
