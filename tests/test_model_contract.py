"""Guard against reintroducing separate training and serving model contracts."""
import copy
import json
from types import SimpleNamespace

import pytest
from data_pipeline import FEATURES as PUBLIC_FEATURES, load_housing, clean_housing
from data_pipeline.boston import CSV_PATH, FEATURES, load_boston
from model import artifacts, train
from src import predictor
from src.models import HouseFeatures


def test_public_loaders_and_preprocessing_preserve_the_served_inputs(tmp_path):
    expected = load_boston()
    public = clean_housing(load_housing())
    assert PUBLIC_FEATURES == FEATURES == list(HouseFeatures.model_fields)
    assert public[FEATURES].equals(expected[FEATURES])
    assert public.property_id.equals(expected.property_id)
    assert public.zip_code.str.startswith('0').all()
    # A caller-supplied snapshot must also keep the same schema and ZIP strings.
    path = tmp_path/'snapshot.csv'
    expected.head(2).to_csv(path, index=False)
    assert load_housing(path)[FEATURES].equals(expected.head(2)[FEATURES])
    incomplete = expected.head(2).drop(columns=['latitude'])
    with pytest.raises(ValueError, match='missing required columns'):
        clean_housing(incomplete)


def test_training_and_api_share_one_artifact_set():
    assert train.MODEL_PATH == predictor.MODEL_PATH == artifacts.MODEL_PATH
    assert train.METRICS_PATH == predictor.METRICS_PATH == artifacts.METRICS_PATH
    assert train.REPORT_PATH == predictor.REPORT_PATH == artifacts.REPORT_PATH
    assert train.OUTPUT == artifacts.ARTIFACT_DIR
    assert train.CSV_PATH == CSV_PATH
    assert set(artifacts.ROOT.joinpath('model').rglob('*.joblib')) == {artifacts.MODEL_PATH}


@pytest.mark.parametrize('mismatch', ['seven-input-metadata', 'seven-input-estimator'])
def test_serving_rejects_models_with_a_different_feature_contract(tmp_path, monkeypatch, mismatch):
    model, current = predictor._load()
    info = copy.deepcopy(current)
    bundle = dict(model=model, model_id=info['model_id'], dataset=info['dataset'], features=FEATURES[:])
    seven = [key for key in FEATURES if key not in ['latitude', 'longitude']]
    if mismatch == 'seven-input-metadata':
        bundle['features'] = info['features'] = seven
    else:
        bundle['model'] = SimpleNamespace(feature_names_in_=seven)
    path = tmp_path/'model.joblib'
    path.touch()
    metrics = tmp_path/'metrics.json'
    metrics.write_text(json.dumps(info))
    monkeypatch.setattr(predictor, 'MODEL_PATH', path)
    monkeypatch.setattr(predictor, 'METRICS_PATH', metrics)
    monkeypatch.setattr(predictor.joblib, 'load', lambda _: bundle)
    with pytest.raises(predictor.ModelNotFoundError):
        predictor.get_info()
