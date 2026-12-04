import json
import numpy as np
from fastapi.testclient import TestClient
from main import app
from data_pipeline.boston import FEATURES, TARGET, load_boston, building_groups
from model.train import temporal_splits, evaluate
from src.predictor import _load, REPORT_PATH

client = TestClient(app)

def test_saved_model_report_and_test_partition_agree():
    frame = load_boston()
    train, val, test, refit = temporal_splits(frame)
    groups = building_groups(frame)
    assert set(groups.loc[train.index]).isdisjoint(groups.loc[val.index])
    assert set(groups.loc[refit.index]).isdisjoint(groups.loc[test.index])
    assert test.sale_year.eq(2025).all()
    assert refit.sale_year.lt(2025).all()
    model, info = _load()
    report = json.loads(REPORT_PATH.read_text())
    actual = evaluate(model, test)
    assert report['model_id'] == info['model_id']
    for key in ['mae','rmse','r2']:
        assert np.isclose(actual[key], info['test'][key])
        assert np.isclose(actual[key], report['metrics'][key])
    response = client.get('/model-info')
    assert response.status_code == 200
    assert response.json()['model_id'] == info['model_id']

def test_stored_map_home_prediction_and_comparables_share_data():
    home = client.get('/boston/properties').json()['homes'][0]
    response = client.post(f"/boston/properties/{home['property_id']}/predict")
    assert response.status_code == 200, response.text
    record, = client.get('/history').json()
    assert record['features'] == {key: home[key] for key in FEATURES}
    assert record['model_id'] == response.json()['model_id']
    params = dict(zip_code=home['zip_code'],property_type=home['property_type'],
                  living_area_sqft=home['living_area_sqft'],bedrooms=home['bedrooms'])
    results = client.get('/comparables',params=params)
    assert results.status_code == 200
    assert results.json()['count'] > 0
    for item in results.json()['homes']:
        assert item['zip_code'] == home['zip_code']
        assert item['property_type'] == home['property_type']
        assert item['bedrooms'] == home['bedrooms']
        assert .75*home['living_area_sqft'] <= item['living_area_sqft'] <= 1.25*home['living_area_sqft']
    assert client.post('/predict',json={'gr_liv_area':1500,'neighborhood':'NAmes'}).status_code==422
    assert client.post('/boston/properties/invalid/predict').status_code==422
    assert client.get('/history',params={'zip_code':'invalid'}).status_code==422

def test_report_version_mismatch_returns_503(tmp_path, monkeypatch):
    import main
    report = json.loads(REPORT_PATH.read_text())
    report['model_id'] = 'boston-wrong-model'
    path = tmp_path/'report.json'
    path.write_text(json.dumps(report))
    monkeypatch.setattr(main,'REPORT_PATH',path)
    assert client.get('/model-info').status_code == 503
