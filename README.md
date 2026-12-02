# Ames House Price Estimator

Estimate a sale price from home characteristics and review saved predictions.

Member | Feature | What users can do
--- | --- | ---
Neil | todo | todo
Jiayuan | todo | todo
Ruichen | todo | todo

## Run locally

From the repository root, use Python 3.12 and install the dependencies:

```bash
python -m pip install -r requirements.txt
```

The Ames dataset is in `data/AmesHousing.csv`. The repository includes the
trained model and metrics in `model/`. To regenerate both, run `python -m model.train`.

Start FastAPI and Streamlit in separate terminals:

```bash
python -m uvicorn main:app --reload
```

```bash
python -m streamlit run app/streamlit_app.py
```

The API creates `data/ames.db` on first run and initializes the history table
on both new and existing databases. Run the tests with `python -m pytest`.

## Prediction history (Person 2)

1. Use **Predict Price** to estimate a sale price. Each successful prediction
   saves the model inputs, price, and UTC timestamp in SQLite.
2. Open **Prediction History** to see the table and price chart. Filter by Ames
   neighborhood code (case-insensitive) or by an inclusive UTC date range.
3. Enter a listing ID from the table. **Look up** displays the saved inputs,
   **Predict again** runs the current model on those inputs and saves a new row,
   and **Delete record** removes the selected row.

| Endpoint | Behavior |
| --- | --- |
| `GET /history` | List newest first. Optional parameters are `neighborhood`, `start_date`, and `end_date` (dates use `YYYY-MM-DD`). |
| `GET /history/{id}` | Retrieve the price, input fields, and timestamp for a saved prediction. |
| `POST /history/{id}/predict` | Predict from the saved inputs using only the ID and return the usual `prediction` field. |
| `DELETE /history/{id}` | Delete a record and return HTTP 204. |

`tests/test_history.py` checks the SQLite save/retrieve round trip, filters,
invalid inputs, prediction from stored inputs, and deletion.
