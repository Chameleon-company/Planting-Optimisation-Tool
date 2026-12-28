from src.scripts.farm_data import BOUNDARY_FILE, FARM_FILE, SYNTHETIC_DATA_DIR, farm_data_path


def test_synthetic_data_is_the_default(monkeypatch):
    monkeypatch.delenv("FARM_DATA_DIR", raising=False)

    assert farm_data_path(FARM_FILE) == SYNTHETIC_DATA_DIR / FARM_FILE
    assert farm_data_path(FARM_FILE).exists()
    assert farm_data_path(BOUNDARY_FILE).exists()


def test_empty_setting_still_uses_synthetic_data(monkeypatch):
    monkeypatch.setenv("FARM_DATA_DIR", "")

    assert farm_data_path(FARM_FILE) == SYNTHETIC_DATA_DIR / FARM_FILE


def test_another_folder_can_be_used(monkeypatch, tmp_path):
    monkeypatch.setenv("FARM_DATA_DIR", str(tmp_path))

    assert farm_data_path(FARM_FILE) == tmp_path / FARM_FILE
