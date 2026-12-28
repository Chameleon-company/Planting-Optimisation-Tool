"""Where the import scripts read farm data from."""

import os
from pathlib import Path

SYNTHETIC_DATA_DIR = Path(__file__).resolve().parents[3] / "synthetic_data"
# Made with scripts/generate_synthetic_farms.py. Update these names when the data is regenerated with a new date.
FARM_FILE = "farm_master_20261224.csv"
BOUNDARY_FILE = "farm_boundaries_master_20261224.csv"


def farm_data_path(filename: str) -> Path:
    """Path to a farm data file: synthetic data, unless FARM_DATA_DIR names another folder.

    FARM_DATA_DIR is for loading private data into a private environment, using the same
    file names. Keep that folder out of the repository (see CONTRIBUTING.md).
    """
    return Path(os.getenv("FARM_DATA_DIR") or SYNTHETIC_DATA_DIR) / filename
