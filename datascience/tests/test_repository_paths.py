import os

from app import repository


def test_farm_data_defaults_to_synthetic_data(monkeypatch):
    monkeypatch.delenv("FARM_DATA_DIR", raising=False)
    repository._DATA_CACHE.clear()
    monkeypatch.chdir(os.path.join(os.path.dirname(__file__), ".."))

    repository.initialise_data()
    farms = repository._DATA_CACHE["farms_df"]

    assert len(farms) == 300
    assert farms["external_id"].min() >= 900_001
    repository._DATA_CACHE.clear()
