import pytest
from fastapi.testclient import TestClient

from main import app

client = TestClient(app)

def valid_payload():
    return {
    "living_area_sqft": 1500, "bedrooms": 3, "full_baths": 2, "half_baths": 0,
    "year_built": 1975, "latitude": 42.35, "longitude": -71.08,
    "zip_code": "02118", "property_type": "CD",
}


def test_valid_input_returns_sensible_price():
    r = client.post("/predict", json=valid_payload())
    assert r.status_code == 200
    price = r.json()["prediction"]
    assert isinstance(price, float)
    assert 20_000 < price < 20_000_000


@pytest.mark.parametrize("field,bad_value", [
    ("living_area_sqft", -5),
    ("bedrooms", 99),
    ("year_built", 1200),
    ("full_baths", 20),
])
def test_invalid_input_returns_422(field, bad_value):
    payload = valid_payload()
    payload[field] = bad_value
    assert client.post("/predict", json=payload).status_code == 422


def test_missing_field_returns_422():
    payload = valid_payload()
    del payload["living_area_sqft"]
    assert client.post("/predict", json=payload).status_code == 422


def test_unknown_zip_code_returns_422():
    payload = valid_payload()
    payload["zip_code"] = "Nowhere"
    assert client.post("/predict", json=payload).status_code == 422
