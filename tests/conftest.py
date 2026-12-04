import pytest

from src import database
from src.history import initialize_history


@pytest.fixture(autouse=True)
def isolated_boston_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "boston.db")
    database.build_database()
    initialize_history()
