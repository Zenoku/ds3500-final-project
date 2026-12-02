import os

import requests

API_URL = os.getenv("API_URL", "http://127.0.0.1:8000")


def get_predict_options() -> dict:
    r = requests.get(f"{API_URL}/predict/options", timeout=10)
    r.raise_for_status()
    return r.json()


def post_predict(payload: dict) -> float:
    r = requests.post(f"{API_URL}/predict", json=payload, timeout=10)
    if r.status_code == 422:
        raise ValueError(f"Invalid input: {r.json().get('detail')}")
    r.raise_for_status()
    return r.json()["prediction"]


def get_history(params: dict) -> list[dict]:
    response = requests.get(f"{API_URL}/history", params=params, timeout=10)
    response.raise_for_status()
    return response.json()


def get_history_record(record_id: int) -> dict:
    response = requests.get(f"{API_URL}/history/{record_id}", timeout=10)
    response.raise_for_status()
    return response.json()


def predict_saved_listing(record_id: int) -> float:
    response = requests.post(f"{API_URL}/history/{record_id}/predict", timeout=10)
    response.raise_for_status()
    return response.json()["prediction"]


def delete_history_record(record_id: int):
    response = requests.delete(f"{API_URL}/history/{record_id}", timeout=10)
    response.raise_for_status()
