"""Run with API_URL pointing at a running main:app (uses an isolated test DB)."""
from pathlib import Path
import requests
import os
from streamlit.testing.v1 import AppTest

ROOT=Path(__file__).resolve().parents[1]
BASE=os.environ.get('API_URL','http://127.0.0.1:8000')

def page(name):
    result=AppTest.from_file(str(ROOT/'app'/name)).run(timeout=40)
    assert not result.exception, result.exception
    assert not result.error, result.error
    return result

if __name__=='__main__':
    page('streamlit_app.py')
    form=page('pages/1_Predict_Price.py')
    form.button[0].click().run(timeout=40)
    assert not form.exception and not form.error
    assert form.metric and form.success
    form.selectbox[0].select('R1').run(timeout=40)
    form.button[0].click().run(timeout=40)
    assert not form.exception and not form.error
    page('pages/2_Prediction_History.py')
    page('pages/3_Model_Insights.py')
    page('pages/4_Comparable_Homes.py')
    map_page=page('pages/5_Property_Map.py')
    map_page.button[0].click().run(timeout=40)
    assert not map_page.exception and not map_page.error
    assert map_page.success
    records=requests.get(BASE+'/history',timeout=15).json()
    assert len(records)>=3
    print('PASS: all six Boston pages, both property types, form prediction, map prediction and history via live HTTP.')
