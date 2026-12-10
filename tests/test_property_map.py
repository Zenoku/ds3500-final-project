"""Property list, two-home recommendations and map layers over stored Boston properties."""
import sqlite3
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from explorer.boston_api import build_boston_router
from explorer.map_ui import build_deck, selected_property_id
from explorer.property_map import haversine_km, recommend_homes
from tests.helpers import make_homes_db, pid


@pytest.fixture
def map_resources(tmp_path):
    db = make_homes_db(tmp_path, {
        100: dict(living_area_sqft=1500, year_built=1990),
        200: dict(living_area_sqft=1510, year_built=1992, latitude=42.3601, longitude=-71.0601),
        300: dict(living_area_sqft=1490, year_built=1993, latitude=42.3602, longitude=-71.0602),
        400: dict(zip_code="02116", latitude=42.35, longitude=-71.08, living_area_sqft=1500),
        500: dict(living_area_sqft=3000, bedrooms=5, full_baths=3, year_built=1910, latitude=42.3603, longitude=-71.0603),
        600: dict(zip_code="02116", latitude=42.3501, longitude=-71.0801, living_area_sqft=1510),
        700: dict(property_type="R1", living_area_sqft=1500)})
    app = FastAPI()
    app.include_router(build_boston_router(db))
    return db, app


@pytest.fixture
def map_client(map_resources):
    with TestClient(map_resources[1]) as client:
        yield client


def test_property_list_filters_by_type_and_zip(map_client):
    all_cd = map_client.get("/boston/properties", params={"property_type": "CD"}).json()
    assert all_cd["count"] == 6
    assert {h["property_id"] for h in all_cd["homes"]} == {pid(n) for n in (100, 200, 300, 400, 500, 600)}
    assert all_cd["homes"][0]["latitude"] == 42.36
    assert map_client.get("/boston/properties", params={"property_type": "R1"}).json()["count"] == 1
    assert map_client.get("/boston/properties", params={"zip_code": "02116"}).json()["count"] == 2


def test_exactly_two_other_properties_ranked_by_features(map_client):
    result = map_client.get(f"/boston/properties/{pid(100)}/recommendations").json()
    assert result["selected"]["property_id"] == pid(100)
    assert [h["property_id"] for h in result["recommendations"]] == [pid(200), pid(300)]
    assert not result["expanded_search"]
    assert all(h["property_type"] == "CD" for h in result["recommendations"])
    assert all(h["match_reason"] and h["distance_km"] >= 0 for h in result["recommendations"])


def test_price_is_not_a_ranking_input(map_client, map_resources):
    url = f"/boston/properties/{pid(100)}/recommendations"
    before = map_client.get(url).json()
    with sqlite3.connect(map_resources[0]) as db:
        db.execute("UPDATE boston_homes SET sale_price=9999999 WHERE property_id=?", (pid(200),))
    after = map_client.get(url).json()
    assert [h["property_id"] for h in before["recommendations"]] == [h["property_id"] for h in after["recommendations"]]


def test_sparse_zip_falls_back_and_tiny_dataset_returns_available(map_resources):
    path = map_resources[0]
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM boston_homes WHERE property_id IN (?, ?)", (pid(300), pid(500)))
    result = recommend_homes(path, pid(100))
    assert result["expanded_search"] and len(result["recommendations"]) == 2
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM boston_homes WHERE property_id NOT IN (?, ?)", (pid(100), pid(200)))
    result = recommend_homes(path, pid(100))
    assert [h["property_id"] for h in result["recommendations"]] == [pid(200)]


def test_invalid_filters_and_unknown_property(map_client):
    assert map_client.get("/boston/properties", params={"zip_code": "' OR 1=1 --"}).status_code == 422
    assert map_client.get("/boston/properties", params={"property_type": "COM"}).status_code == 422
    assert map_client.get("/boston/properties", params={"zip_code": "00000"}).json()["count"] == 0
    assert map_client.get(f"/boston/properties/{pid(999)}/recommendations").status_code == 404
    assert map_client.get("/boston/properties/unknown/recommendations").status_code == 422


def test_pin_layer_and_labelled_street_basemap(map_client):
    homes = map_client.get("/boston/properties").json()["homes"]
    result = map_client.get(f"/boston/properties/{pid(100)}/recommendations").json()
    deck = build_deck(homes, result)
    pins = deck.layers[1]
    assert pins.type == "IconLayer" and len(pins.data) == 3
    assert {h["role"] for h in pins.data} == {"Selected home", "Similar home 1", "Similar home 2"}
    assert all(h["icon"]["url"].startswith("data:image/svg+xml;base64,") for h in pins.data)
    assert "voyager" in deck.map_style and "nolabels" not in deck.map_style
    assert pins.pickable


def test_missing_database_returns_503_without_creating_it(tmp_path):
    db = tmp_path / "absent.db"
    app = FastAPI()
    app.include_router(build_boston_router(db))
    with TestClient(app) as client:
        assert client.get("/boston/properties").status_code == 503
        assert client.get(f"/boston/properties/{pid(100)}/recommendations").status_code == 503
    assert not db.exists()


def test_haversine_distance():
    a = {"latitude": 42.36, "longitude": -71.06}
    b = {"latitude": 42.37, "longitude": -71.06}
    assert haversine_km(a, a) == 0
    assert haversine_km(a, b) == pytest.approx(1.11195, rel=.001)


def test_click_event_selects_next_home():
    event = {"selection": {"objects": {"property-pins": [{"property_id": pid(200)}]}}}
    assert selected_property_id(event) == pid(200)
    assert selected_property_id({"selection": {"objects": {"property-pins": []}}}) is None
    assert selected_property_id(None) is None
