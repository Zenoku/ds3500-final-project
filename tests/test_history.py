from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

import main
from src.database import build_database
from src.history import initialize_history

client = TestClient(main.app)
FEATURES = {
    "gr_liv_area": 1500,
    "overall_qual": 6,
    "year_built": 1975,
    "total_bsmt_sf": 800,
    "garage_cars": 2,
    "full_bath": 2,
    "bedroom_abvgr": 3,
    "neighborhood": "CollgCr",
}


def test_prediction_round_trip():
    assert client.get("/history").json() == []

    before = datetime.now(timezone.utc)
    result = client.post("/predict", json=FEATURES)
    assert result.status_code == 200, result.text

    # Reinitializing the schema and rebuilding the houses table preserve history.
    build_database()
    initialize_history()

    response = client.get("/history")
    assert response.status_code == 200
    record, = response.json()
    assert record["features"] == FEATURES
    assert record["predicted_price"] == result.json()["prediction"]
    timestamp = datetime.fromisoformat(record["created_at"])
    assert timestamp.utcoffset() == timedelta(0)
    assert before <= timestamp <= datetime.now(timezone.utc)
    lookup = client.get(f"/history/{record['id']}")
    assert lookup.status_code == 200
    assert lookup.json() == record


def test_history_filters_and_invalid_dates():
    for neighborhood in ("CollgCr", "NAmes"):
        response = client.post("/predict", json={**FEATURES, "neighborhood": neighborhood})
        assert response.status_code == 200, response.text

    records = client.get("/history").json()
    assert len(records) == 2
    newest, oldest = records
    assert newest["id"] > oldest["id"]

    saved_day = datetime.fromisoformat(oldest["created_at"]).date()
    response = client.get(
        "/history",
        params={"neighborhood": "collgcr", "start_date": saved_day, "end_date": saved_day},
    )
    assert response.status_code == 200
    assert response.json() == [oldest]

    previous_day = saved_day - timedelta(days=1)
    assert client.get("/history", params={"end_date": previous_day}).json() == []
    assert client.get(
        "/history", params={"start_date": saved_day, "end_date": previous_day},
    ).status_code == 422
    assert client.post("/predict", json={**FEATURES, "neighborhood": "Unknown"}).status_code == 422
    assert client.get("/history").json() == records


def test_repredict_uses_saved_features_and_delete_removes_only_selected_record(monkeypatch):
    original = client.post("/predict", json=FEATURES)
    assert original.status_code == 200
    saved, = client.get("/history").json()

    def predict_from_saved_features(features):
        assert features == FEATURES
        return 234_567.895

    monkeypatch.setattr(main, "predict_price", predict_from_saved_features)
    record_url = f"/history/{saved['id']}"
    replay = client.post(f"{record_url}/predict")
    assert replay.status_code == 200
    new, previous = client.get("/history").json()
    assert previous == saved
    assert new["id"] != saved["id"]
    assert new["features"] == FEATURES
    assert new["predicted_price"] == replay.json()["prediction"]
    assert new["predicted_price"] == round(234_567.895, 2)

    deleted = client.delete(record_url)
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert client.get("/history").json() == [new]
    assert client.get(record_url).status_code == 404
    assert client.post(f"{record_url}/predict").status_code == 404
    assert client.delete(record_url).status_code == 404
