import sqlite3
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from explorer.database import DDL
from explorer.property_map import build_property_map_router, haversine_km
from explorer.map_ui import build_deck
from scripts.import_coordinates import import_coordinates


@pytest.fixture
def map_resources(tmp_path):
    path = tmp_path / "map.sqlite3"
    with sqlite3.connect(path) as db:
        db.execute(DDL)
        db.executemany("INSERT INTO comparable_homes VALUES (?,?,?,?,?,?,?,?,?)", [
            ("100", "NAmes", 1500, 3, 2, 1990, 6, 2008, 200000),
            ("200", "NAmes", 1510, 3, 2, 1992, 6, 2009, 210000),
            ("300", "NAmes", 1490, 3, 2, 1993, 6, 2007, 190000),
            ("400", "Other", 1500, 3, 2, 1990, 6, 2008, 180000),
            ("500", "NAmes", 3000, 6, 4, 1910, 10, 2008, 500000),
            ("600", "Other", 1510, 3, 2, 1990, 6, 2008, 195000),
            ("700", "NAmes", 1500, 3, 2, 1990, 6, 2008, 200000)])
    geo = pd.DataFrame({"PID": ["0000000100", "0000000200", "0000000300", "0000000400", "0000000500", "0000000600"],
                        "Latitude": [42.03,42.0301,42.0302,42.04,42.0303,42.0401],
                        "Longitude": [-93.62,-93.6201,-93.6202,-93.64,-93.6203,-93.6401]})
    coverage = import_coordinates(path, geo)
    app = FastAPI()
    app.include_router(build_property_map_router(path))
    return path, geo, coverage, app


@pytest.fixture
def map_client(map_resources):
    with TestClient(map_resources[3]) as client:
        yield client


def test_coordinate_join_preserves_pid_and_excludes_missing(map_resources, map_client):
    assert map_resources[2]["mapped_homes"] == 6
    assert map_resources[2]["unmatched_ids"] == ["700"]
    data = map_client.get("/properties").json()
    assert data["total_homes"] == 7 and data["mapped_homes"] == 6
    assert {h["source_id"] for h in data["homes"]} == {"100","200","300","400","500","600"}
    assert data["homes"][0]["latitude"] == 42.03


def test_exactly_two_other_properties_ranked_by_features(map_client):
    result = map_client.get("/properties/100/recommendations").json()
    assert result["selected"]["source_id"] == "100"
    assert [h["source_id"] for h in result["recommendations"]] == ["200", "300"]
    assert not result["expanded_search"]
    assert len({h["source_id"] for h in result["recommendations"]}) == 2
    assert all(h["match_reason"] and h["distance_km"] >= 0 for h in result["recommendations"])


def test_price_is_not_a_ranking_input(map_client,map_resources):
    before = map_client.get("/properties/100/recommendations").json()
    with sqlite3.connect(map_resources[0]) as db:
        db.execute("UPDATE comparable_homes SET sale_price=9999999 WHERE source_id='200'")
    after = map_client.get("/properties/100/recommendations").json()
    assert [h["source_id"] for h in before["recommendations"]] == [h["source_id"] for h in after["recommendations"]]


def test_sparse_neighborhood_falls_back_and_tiny_dataset_returns_available(map_client,map_resources):
    path=map_resources[0]
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM property_locations WHERE source_id IN ('300','500')")
    result=map_client.get("/properties/100/recommendations").json()
    assert result["expanded_search"] and len(result["recommendations"]) == 2
    with sqlite3.connect(path) as db:
        db.execute("DELETE FROM property_locations WHERE source_id NOT IN ('100','200')")
    result=map_client.get("/properties/100/recommendations").json()
    assert [h["source_id"] for h in result["recommendations"]] == ["200"]


def test_map_filters_missing_property_and_sql_safety(map_client):
    assert map_client.get("/properties", params={"neighborhood":"Other"}).json()["count"] == 2
    assert map_client.get("/properties", params={"neighborhood":"' OR 1=1 --"}).json()["count"] == 0
    assert map_client.get("/properties/700/recommendations").status_code == 404
    assert map_client.get("/properties/unknown/recommendations").status_code == 422


def test_pin_layer_and_labelled_street_basemap(map_client):
    data=map_client.get("/properties").json()
    result=map_client.get("/properties/100/recommendations").json()
    deck=build_deck(data["homes"],result)
    pins=deck.layers[1]
    assert pins.type == "IconLayer" and len(pins.data) == 3
    assert {h["role"] for h in pins.data} == {"Selected home", "Similar home 1", "Similar home 2"}
    assert all(h["icon"]["url"].startswith("data:image/svg+xml;base64,") for h in pins.data)
    assert "voyager" in deck.map_style and "nolabels" not in deck.map_style
    assert pins.pickable


def test_invalid_coordinates_do_not_replace_data(map_resources):
    path,geo,*_=map_resources
    for bad in [geo.assign(Latitude=0),geo.assign(Longitude=float('nan')),pd.concat([geo,geo.iloc[:1]])]:
        with pytest.raises(ValueError):
            import_coordinates(path,bad)
    with sqlite3.connect(path) as db:
        assert db.execute("SELECT COUNT(*) FROM property_locations").fetchone()[0] == 6


def test_missing_location_table_returns_503(tmp_path):
    app=FastAPI();app.include_router(build_property_map_router(tmp_path/"absent.db"))
    with TestClient(app) as client:
        assert client.get("/properties").status_code == 503
        assert client.get("/properties/100/recommendations").status_code == 503


def test_haversine_distance():
    a={"latitude":42.03,"longitude":-93.62}
    b={"latitude":42.04,"longitude":-93.62}
    assert haversine_km(a,a)==0
    assert haversine_km(a,b)==pytest.approx(1.11195,rel=.001)


def test_click_event_sets_next_selected_home(monkeypatch):
    from types import SimpleNamespace
    import explorer.map_ui as ui
    state={"explorer_street_map":{"selection":{"objects":{"property-pins":[{"source_id":"200"}]}}}}
    monkeypatch.setattr(ui,"st",SimpleNamespace(session_state=state))
    ui._handle_map_selection()
    assert state["explorer_map_pending"] == "200"
