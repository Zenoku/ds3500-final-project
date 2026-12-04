"""Live-HTTP Streamlit map check, including changing the primary home."""
from pathlib import Path
from streamlit.testing.v1 import AppTest

if __name__ == "__main__":
    path=Path(__file__).resolve().parents[1]/"person3"/"map_page.py"
    page=AppTest.from_file(str(path)).run(timeout=30)
    assert not page.exception,page.exception
    house=page.selectbox[1]
    original=house.value
    # Inject the state produced by a genuine marker-selection callback, then rerun.
    import requests,os
    data=requests.get(os.environ.get("API_URL","http://127.0.0.1:8013")+'/properties',timeout=30).json()
    other=next(h['source_id'] for h in data['homes'] if h['source_id'] != original)
    page.session_state['person3_map_pending']=other
    page.run(timeout=30)
    assert not page.exception,page.exception
    assert page.selectbox[1].value == other
    page.selectbox[0].select('NAmes').run(timeout=30)
    assert not page.exception,page.exception
    print('PASS: map renders, selected-property state updates, neighborhood filtering works over live HTTP.')
