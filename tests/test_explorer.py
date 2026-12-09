"""Model report and comparable-home routes, the Boston import, and the report export."""
import json
import sqlite3
import numpy as np
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from explorer.export import export_model_info
from explorer.router import build_insights_router
from scripts.import_boston import import_boston
from tests.helpers import DEFAULTS, make_homes_db, pid


@pytest.fixture
def resources(tmp_path):
    # Boundary rows, a mismatching bedroom count, a mismatching ZIP and tied-area rows.
    db = make_homes_db(tmp_path, {
        1: dict(living_area_sqft=1200, sale_price=150000),
        2: dict(living_area_sqft=1500, sale_price=200000),
        3: dict(living_area_sqft=1800, sale_price=210000),
        4: dict(living_area_sqft=1199),
        5: dict(living_area_sqft=1801),
        6: dict(living_area_sqft=1500, bedrooms=3),
        7: dict(living_area_sqft=1500, zip_code="02116"),
        8: dict(living_area_sqft=1500, sale_price=190000),
        9: dict(living_area_sqft=1500, property_type="R1")})
    # A genuine fitted estimator with distinct training and evaluation rows.
    train = pd.DataFrame({"area": [700, 900, 1100, 1300, 1500], "quality": [3, 5, 4, 7, 6]})
    model = LinearRegression().fit(train, train.area * 100 + train.quality * 5000)
    held_out = pd.DataFrame({"area": [800, 1000, 1200, 1400], "quality": [4, 3, 6, 8]})
    actual = held_out.area * 100 + held_out.quality * 5000 + np.array([500, -500, 1000, -1000])
    report = tmp_path / "report.json"
    export_model_info(model, held_out, actual, report, model_id="test-linear-v1",
                      model_name="Linear regression", split_description="Disjoint fixed synthetic test rows")
    return db, report, model, held_out, actual


@pytest.fixture
def client(resources):
    app = FastAPI()
    app.include_router(build_insights_router(resources[0], resources[1]))
    with TestClient(app) as c:
        yield c


PARAMS = {"zip_code": "02114", "property_type": "CD", "living_area_sqft": 1500, "bedrooms": 2, "size_tolerance": 0.2}


def test_comparables_filters_inclusive_boundaries_and_order(client):
    response = client.get("/comparables", params=PARAMS)
    assert response.status_code == 200
    result = response.json()
    # Closest area first, ties broken by property ID; 1199 and 1801 sq ft fall outside the band.
    assert [h["property_id"] for h in result["homes"]] == [pid(2), pid(8), pid(1), pid(3)]
    assert result["min_area"] == 1200 and result["max_area"] == 1800
    for home in result["homes"]:
        assert home["zip_code"] == "02114" and home["property_type"] == "CD" and home["bedrooms"] == 2
        assert 1200 <= home["living_area_sqft"] <= 1800
    assert result["homes"][0]["sale_price"] == 200000
    assert "not active listings" in result["price_basis"]


def test_exact_area_limit_and_empty_results(client):
    exact = client.get("/comparables", params={**PARAMS, "size_tolerance": 0, "limit": 1}).json()
    assert exact["count"] == 1 and exact["homes"][0]["property_id"] == pid(2)
    empty = client.get("/comparables", params={**PARAMS, "zip_code": "00000"})
    assert empty.status_code == 200 and empty.json()["homes"] == []


@pytest.mark.parametrize("update", [{"living_area_sqft": 5}, {"living_area_sqft": "nan"},
    {"living_area_sqft": "inf"}, {"bedrooms": -1}, {"bedrooms": 2.5}, {"limit": 51}, {"limit": 0},
    {"size_tolerance": -0.1}, {"size_tolerance": 1.1}, {"size_tolerance": "nan"},
    {"zip_code": "' OR 1=1 --"}, {"zip_code": "2114"}, {"property_type": "COM"}])
def test_invalid_comparable_filters(client, update):
    assert client.get("/comparables", params={**PARAMS, **update}).status_code == 422


def test_required_query_parameters(client):
    assert client.get("/comparables").status_code == 422


def test_metrics_are_from_real_held_out_predictions(client, resources):
    report = client.get("/model-info").json()
    _, _, model, X, actual = resources
    predicted = model.predict(X)
    assert report["metrics"]["mae"] == pytest.approx(mean_absolute_error(actual, predicted))
    assert report["metrics"]["rmse"] == pytest.approx(np.sqrt(mean_squared_error(actual, predicted)))
    assert report["metrics"]["r2"] == pytest.approx(r2_score(actual, predicted))
    assert [point["actual"] for point in report["evaluation_points"]] == actual.tolist()
    assert [point["predicted"] for point in report["evaluation_points"]] == pytest.approx(predicted)
    assert {f["feature"] for f in report["feature_importances"]} == {"area", "quality"}
    assert all(np.isfinite(f["importance"]) for f in report["feature_importances"])
    assert "Boston" in report["dataset"]


def test_report_refreshes_and_corrupt_or_missing_report_is_503(client, resources):
    path = resources[1]
    report = json.loads(path.read_text())
    report["model_id"] = "updated-model"
    path.write_text(json.dumps(report))
    assert client.get("/model-info").json()["model_id"] == "updated-model"
    path.write_text('{"incomplete": true}')
    assert client.get("/model-info").status_code == 503
    path.unlink()
    assert client.get("/model-info").status_code == 503


def test_report_for_another_model_is_refused(resources):
    db, report, *_ = resources
    for served, expected in [("test-linear-v1", 200), ("some-other-model", 503)]:
        app = FastAPI()
        app.include_router(build_insights_router(db, report, lambda served=served: served))
        with TestClient(app) as c:
            assert c.get("/model-info").status_code == expected


def test_missing_database_does_not_create_file(tmp_path):
    db = tmp_path / "absent.db"
    app = FastAPI()
    app.include_router(build_insights_router(db, tmp_path / "absent.json"))
    with TestClient(app) as c:
        assert c.get("/comparables", params=PARAMS).status_code == 503
        assert c.get("/model-info").status_code == 503
    assert not db.exists()


def test_import_replaces_homes_but_preserves_other_tables(tmp_path):
    db = make_homes_db(tmp_path, {1: {}, 2: {}})
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE predictions (id INTEGER PRIMARY KEY, price REAL)")
        con.execute("INSERT INTO predictions VALUES (1, 123456)")
    make_homes_db(tmp_path, {3: {}})
    with sqlite3.connect(db) as con:
        assert [r[0] for r in con.execute("SELECT property_id FROM boston_homes")] == [pid(3)]
        assert con.execute("SELECT price FROM predictions").fetchone()[0] == 123456


def test_import_rejects_bad_input_without_changing_previous_data(tmp_path):
    db = make_homes_db(tmp_path, {1: {}})
    good = pd.DataFrame([dict(DEFAULTS, property_id=pid(5), address="5 Test ST")])
    bad_frames = {
        "unique": pd.concat([good, good]),
        "10-digit": good.assign(property_id="123"),
        "review": good.assign(review_flag="True"),
        "Missing core": good.assign(bedrooms=np.nan)}
    for match, frame in bad_frames.items():
        csv = tmp_path / "bad.csv"
        frame.to_csv(csv, index=False)
        with pytest.raises(ValueError, match=match):
            import_boston(csv, db)
    with sqlite3.connect(db) as con:
        assert [r[0] for r in con.execute("SELECT property_id FROM boston_homes")] == [pid(1)]


def test_export_rejects_misaligned_or_constant_targets(resources, tmp_path):
    _, _, model, X, y = resources
    for target in [y[:1], [100] * len(X), [np.nan] * len(X)]:
        with pytest.raises(ValueError):
            export_model_info(model, X, target, tmp_path / "bad.json", model_id="bad", model_name="bad", split_description="bad")
    assert not (tmp_path / "bad.json").exists()
