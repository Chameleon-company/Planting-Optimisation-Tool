from src.scripts.farm_data import SYNTHETIC_DATA_DIR, farm_data_path


def test_synthetic_data_is_the_default(monkeypatch):
    monkeypatch.delenv("FARM_DATA_DIR", raising=False)

    assert farm_data_path("farm_master.csv") == SYNTHETIC_DATA_DIR / "farm_master.csv"
    assert farm_data_path("farm_master.csv").exists()
    assert farm_data_path("farm_boundaries_master.csv").exists()


def test_empty_setting_still_uses_synthetic_data(monkeypatch):
    monkeypatch.setenv("FARM_DATA_DIR", "")

    assert farm_data_path("farm_master.csv") == SYNTHETIC_DATA_DIR / "farm_master.csv"


def test_another_folder_can_be_used(monkeypatch, tmp_path):
    monkeypatch.setenv("FARM_DATA_DIR", str(tmp_path))

    assert farm_data_path("farm_master.csv") == tmp_path / "farm_master.csv"
