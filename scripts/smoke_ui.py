"""Run after starting person3.api on port 8013 (or setting API_URL)."""
import os
from pathlib import Path
import requests
from streamlit.testing.v1 import AppTest

if __name__ == "__main__":
    base_url = os.environ.get("API_URL", "http://127.0.0.1:8013").rstrip("/")
    response = requests.get(base_url + "/model-info", timeout=30)
    response.raise_for_status()
    path = Path(__file__).resolve().parents[1] / "person3" / "ui.py"
    page = AppTest.from_file(str(path)).run(timeout=30)
    assert not page.exception, page.exception
    assert len(page.metric) == 3
    assert {"Model insights", "Comparable homes", "Explore map"}.issubset({tab.label for tab in page.tabs})
    page.button[0].click().run(timeout=30)
    assert not page.exception, page.exception
    assert len(page.dataframe) == 1 and len(page.dataframe[0].value) > 0
    print("PASS: metrics, charts and comparable search through the live HTTP API.")
