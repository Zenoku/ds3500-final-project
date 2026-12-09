"""Run against the Boston API on localhost:8015; no external credentials required."""
from pathlib import Path
import os
import requests
from streamlit.testing.v1 import AppTest


if __name__ == '__main__':
    page = AppTest.from_file(str(Path(__file__).resolve().parents[1]/'explorer/boston_page.py')).run(timeout=35)
    assert not page.exception, page.exception
    original = page.selectbox[2].value
    base = os.environ.get('BOSTON_API_URL', 'http://127.0.0.1:8015')
    homes = requests.get(base+'/boston/properties', timeout=20).json()['homes']
    other = next(h['property_id'] for h in homes if h['property_id'] != original)
    page.session_state['boston_pending'] = other
    page.run(timeout=35)
    assert not page.exception, page.exception
    assert page.selectbox[2].value == other
    page.selectbox[0].select('R1').run(timeout=35)
    assert not page.exception, page.exception
    assert page.selectbox[0].value == 'R1'
    print('PASS: live HTTP Boston map, selection-state callback and property-type switch.')
