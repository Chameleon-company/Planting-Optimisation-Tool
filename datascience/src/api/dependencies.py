from pathlib import Path

import pandas as pd

from ..survivability.model_io import load_model

# Project paths
DATASCIENCE_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = DATASCIENCE_DIR.parent

MODEL_PATH = DATASCIENCE_DIR / "src/models/survivability/survivability_pipeline.joblib"

SPECIES_PATH = PROJECT_ROOT / "backend/src/scripts/data/species_20251222.csv"

# Observed slope boundaries from the original processed dataset
SLOPE_MIN = 0.89
SLOPE_MAX = 37.33


def load_species_optima() -> pd.DataFrame:
    """Load and prepare species optimal environmental ranges."""

    species_df = pd.read_csv(SPECIES_PATH)

    columns = {
        "common_name": "species_name",
        "rainfall_mm_min": "rainfall_min",
        "rainfall_mm_max": "rainfall_max",
        "temperature_celsius_min": "temp_min",
        "temperature_celsius_max": "temp_max",
        "elevation_m_min": "alt_min",
        "elevation_m_max": "alt_max",
        "ph_min": "ph_min",
        "ph_max": "ph_max",
    }

    optima_df = species_df[list(columns)].rename(columns=columns).copy()

    optima_df["species_name"] = optima_df["species_name"].astype(str).str.strip().str.lower().str.capitalize()

    return optima_df


def load_survivability_resources() -> dict:
    """Load all resources required for survivability prediction."""

    pipeline, threshold = load_model(MODEL_PATH)

    return {
        "pipeline": pipeline,
        "threshold": threshold,
        "optima_df": load_species_optima(),
        "slope_min": SLOPE_MIN,
        "slope_max": SLOPE_MAX,
    }
