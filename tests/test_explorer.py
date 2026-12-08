import json
import sqlite3
import numpy as np
import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from explorer.database import DDL, import_ames
from explorer.export import export_model_info
from explorer.router import build_insights_router


@pytest.fixture
def resources(tmp_path):
    db = tmp_path / "homes.sqlite3"
    # Distinguishable boundary, mismatching neighborhood/bedroom and tied-area rows.
    rows = [
        ("a", "NAmes", 1200, 3, 2, 1990, 6, 2008, 150000),
        ("b", "NAmes", 1500, 3, 2, 1995, 7, 2009, 200000),
        ("c", "NAmes", 1800, 3, 2, 1992, 6, 2010, 210000),
        ("d", "NAmes", 1199, 3, 2, 1990, 6, 2008, 140000),
        ("e", "NAmes", 1801, 3, 2, 1990, 6, 2008, 230000),
        ("f", "NAmes", 1500, 4, 2, 1990, 6, 2008, 240000),
        ("g", "CollgCr", 1500, 3, 2, 1990, 6, 2008, 250000),
        ("h", "NAmes", 1500, 3, 2, 1990, 6, 2008, 190000)]
    with sqlite3.connect(db) as con:
        con.execute(DDL)
        con.executemany("INSERT INTO comparable_homes VALUES (?,?,?,?,?,?,?,?,?)", rows)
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


PARAMS = {"neighborhood": "NAmes", "living_area": 1500, "bedrooms": 3, "size_tolerance": 0.2}


def test_comparables_filters_inclusive_boundaries_and_order(client):
    response = client.get("/comparables", params=PARAMS)
    assert response.status_code == 200
    result = response.json()
    assert [h["source_id"] for h in result["homes"]] == ["b", "h", "a", "c"]
    assert result["min_area"] == 1200 and result["max_area"] == 1800
    for home in result["homes"]:
        assert home["neighborhood"] == "NAmes" and home["bedrooms"] == 3
        assert 1200 <= home["living_area"] <= 1800
    assert result["homes"][0]["sale_price"] == 200000


def test_exact_area_limit_empty_and_safe_sql(client):
    exact = client.get("/comparables", params={**PARAMS, "size_tolerance": 0, "limit": 1}).json()
    assert exact["count"] == 1 and exact["homes"][0]["source_id"] == "b"
    for neighborhood in ["NotAPlace", "' OR 1=1 --"]:
        result = client.get("/comparables", params={**PARAMS, "neighborhood": neighborhood})
        assert result.status_code == 200 and result.json()["homes"] == []


@pytest.mark.parametrize("update", [{"living_area": 0}, {"living_area": "nan"},
    {"living_area": "inf"}, {"bedrooms": -1}, {"bedrooms": 2.5}, {"limit": 51},
    {"limit": 0}, {"size_tolerance": -0.1}, {"size_tolerance": 0.6},
    {"size_tolerance": "nan"}, {"neighborhood": ""}])
def test_invalid_comparable_filters(client, update):
    assert client.get("/comparables", params={**PARAMS, **update}).status_code == 422


def test_required_query_and_neighborhood_choices(client):
    assert client.get("/comparables").status_code == 422
    assert client.get("/comparables/neighborhoods").json() == ["CollgCr", "NAmes"]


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


def test_missing_database_does_not_create_file(tmp_path):
    db = tmp_path / "absent.sqlite3"
    app = FastAPI()
    app.include_router(build_insights_router(db, tmp_path / "absent.json"))
    with TestClient(app) as c:
        assert c.get("/comparables", params=PARAMS).status_code == 503
        assert c.get("/comparables/neighborhoods").status_code == 503
    assert not db.exists()


def source_csv(path, duplicate=False):
    rows = [{"PID": "000123", "Neighborhood": "NAmes", "Gr Liv Area": 1500,
             "Bedroom AbvGr": 3, "Full Bath": 2, "Year Built": 1995,
             "Overall Qual": 6, "Yr Sold": 2009, "SalePrice": 200000}]
    if duplicate:
        rows.append(rows[0].copy())
    pd.DataFrame(rows).to_csv(path, index=False)


def test_import_preserves_ids_and_prediction_table_and_guards_replacement(tmp_path):
    csv, db = tmp_path / "homes.csv", tmp_path / "shared.sqlite3"
    source_csv(csv)
    with sqlite3.connect(db) as con:
        con.execute("CREATE TABLE predictions (id INTEGER PRIMARY KEY, price REAL)")
        con.execute("INSERT INTO predictions VALUES (1, 123456)")
    assert import_ames(csv, db) == 1
    with pytest.raises(ValueError, match="already has data"):
        import_ames(csv, db)
    assert import_ames(csv, db, replace=True) == 1
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT source_id FROM comparable_homes").fetchone()[0] == "000123"
        assert con.execute("SELECT price FROM predictions").fetchone()[0] == 123456


def test_import_rejects_duplicates_without_changing_previous_data(tmp_path):
    csv, db = tmp_path / "homes.csv", tmp_path / "shared.sqlite3"
    source_csv(csv)
    import_ames(csv, db)
    source_csv(csv, duplicate=True)
    with pytest.raises(ValueError, match="Duplicate"):
        import_ames(csv, db, replace=True)
    with sqlite3.connect(db) as con:
        assert con.execute("SELECT COUNT(*) FROM comparable_homes").fetchone()[0] == 1


def test_export_rejects_misaligned_or_constant_targets(resources, tmp_path):
    _, _, model, X, y = resources
    for target in [y[:1], [100] * len(X), [np.nan] * len(X)]:
        with pytest.raises(ValueError):
            export_model_info(model, X, target, tmp_path / "bad.json", model_id="bad", model_name="bad", split_description="bad")
    assert not (tmp_path / "bad.json").exists()
