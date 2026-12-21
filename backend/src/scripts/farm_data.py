"""Where the import scripts read farm data from."""

import os
from pathlib import Path

SYNTHETIC_DATA_DIR = Path(__file__).resolve().parents[3] / "synthetic_data"


def farm_data_path(filename: str) -> Path:
    """Path to a farm data file: synthetic data, unless FARM_DATA_DIR names another folder.

    FARM_DATA_DIR is for loading private data into a private environment. Keep that
    folder out of the repository (see CONTRIBUTING.md).
    """
    return Path(os.getenv("FARM_DATA_DIR") or SYNTHETIC_DATA_DIR) / filename
