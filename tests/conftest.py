import pytest

from src import database
from src.history import initialize_history


@pytest.fixture(autouse=True)
def isolated_ames_database(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "ames.db")
    database.build_database()
    initialize_history()
