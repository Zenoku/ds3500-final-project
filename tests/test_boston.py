"""Boston cleaning edge cases, recommendation boundaries, and imagery URL checks."""
import json
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from scripts.prepare_boston import clean
from scripts.import_boston import import_boston
from explorer.street_view import imagery_urls
from explorer import boston_api


def feature(pid, **updates):
    attrs = dict(pid=pid, lu='CD', lu_desc='RESIDENTIAL CONDO', full_address=f'{pid} Test ST, BOSTON',
                 zip_code='02114', living_area=1000, bed_rms=2, full_bth=1, hlf_bth=0, yr_built=1900,
                 overall_cond='Average', num_parking=None)
    attrs.update(updates)
    return {'attributes': attrs, 'centroid': {'x': -71.06, 'y': 42.36}}


def sale(pid, price=750000, date='2024-06-01'):
    return dict(objectid=int(pid), parcel_id=pid, latest_sales_date=date, latest_sales_price=price)


def test_clean_reconciles_and_separates_review(tmp_path):
    ids = [f'{i:010d}' for i in range(1, 8)]
    sales = [sale(ids[0]), sale(ids[1], 1), sale(ids[2], 800000), sale(ids[3], 810000),
             sale(ids[4], 820000), sale(ids[5], 820000), sale(ids[6], 830000)]
    features = [feature(ids[0]), feature(ids[1]), feature(ids[2], bed_rms=None),
                feature(ids[3], lu='COM'), feature(ids[4]), feature(ids[5])]
    report = clean(sales, features, tmp_path)
    assert report['raw_sales_rows'] == 7
    assert report['clean_rows'] == 3
    assert report['model_ready_rows'] == 1
    assert report['review_rows'] == 2
    frame = pd.read_csv(tmp_path/'boston_housing_model_ready.csv', dtype={'property_id': str, 'zip_code': str})
    assert frame.property_id.tolist() == [ids[0]]
    assert frame.zip_code.tolist() == ['02114']
    assert frame['split'].tolist() == ['validation']
    assert json.loads((tmp_path/'quality_report.json').read_text())['checks']['row_reconciliation']


def test_conflicting_attributes_not_arbitrarily_selected(tmp_path):
    ids = ['0000000001', '0000000002']
    report = clean([sale(ids[0]), sale(ids[1], 900000)],
                   [feature(ids[0]), feature(ids[0], living_area=3000), feature(ids[1])], tmp_path)
    assert report['exclusions']['conflicting_property_records'] == 1


def test_api_same_type_no_self_and_order(tmp_path, monkeypatch):
    ids = [f'{i:010d}' for i in range(1, 6)]
    clean([sale(pid, 700000+i*25000, f'2024-06-{i+1:02d}') for i, pid in enumerate(ids)],
          [feature(pid, lu='R1' if i == 4 else 'CD', living_area=1000+i*100) for i, pid in enumerate(ids)], tmp_path)
    path = tmp_path/'boston.sqlite3'
    import_boston(tmp_path/'boston_housing_model_ready.csv', path)
    monkeypatch.setattr(boston_api, 'DB_PATH', path)
    client = TestClient(boston_api.app)
    assert client.get('/boston/properties', params={'property_type': 'COM'}).status_code == 422
    assert client.get('/boston/properties', params={'property_type': 'R1'}).json()['count'] == 1
    assert client.get('/boston/properties', params={'zip_code': "' OR"}).status_code == 422
    assert client.get('/boston/properties', params={'zip_code': '00000'}).json()['count'] == 0
    result = client.get(f'/boston/properties/{ids[0]}/recommendations').json()
    assert len(result['recommendations']) == 2
    assert [h['property_id'] for h in result['recommendations']] == ids[1:3]
    assert all(h['property_type'] == 'CD' for h in result['recommendations'])
    assert client.get('/boston/properties/bad/recommendations').status_code == 422
    assert client.get('/boston/properties/9999999999/recommendations').status_code == 404


def test_panorama_requires_key_and_encodes_parameters():
    urls = imagery_urls(42.36, -71.06)
    assert 'embed' not in urls
    assert 'map_action=pano' in urls['streetview']
    assert '42.3600000%2C-71.0600000' in urls['streetview']
    urls = imagery_urls(42.36, -71.06, 'test&key')
    assert 'key=test%26key' in urls['embed']
    with pytest.raises(ValueError):
        imagery_urls(float('nan'), -71.06)
    with pytest.raises(ValueError):
        imagery_urls(200, -71.06)
