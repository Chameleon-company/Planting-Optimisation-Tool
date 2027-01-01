# Data Science

## Directory 
```
.
├── config - configuration files for the libraries.
├── data - example data files only used by CLI application. 
├── exclusion_rules - documentation for the exclusion rules library.
├── notebooks/imputation_model_training.ipynb - trains and evaluates the ML imputation pipeline.
├── notebooks/growth_model_training.ipynb - trains and evaluates the tree growth rate model.
├── src
│   ├── api - FastAPI service for survivability prediction.
│   │   ├── __init__.py
│   │   ├── main.py - API endpoints.
│   │   ├── schemas.py - request and response schemas.
│   │   └── dependencies.py - API dependencies and model loading.
│   ├── app - CLI application for recommendation system. Does not use database.
│   ├── exclusion_rules - exclusion rules library code.
│   ├── imputation - ML imputation service (imputation_service.py, __init__.py).
│   ├── models
│   │   ├── imputation/ - trained imputation model artefacts (*.joblib).
│   │   └── survivability/ - trained survivability model artefact.
│   ├── scripts/growth_cleaning.py - TreeO2 data cleaning and growth rate computation.
│   ├── scripts - miscellaneous scripts.
│   ├── suitability_scoring - suitability scoring library code.
│   └── survivability - survivability prediction library.
│       ├── __init__.py
│       ├── preprocessing.py - data cleaning and feature engineering.
│       ├── prediction.py - survival prediction and warnings.
│       ├── training.py - model training and threshold tuning.
│       └── model_io.py - model saving and loading.
├── suitability_scoring - documentation and Jupyter notebooks for the suitability scoring library.
└── tests - pytest files for all libraries.
    ├── test_imputation_service.py - unit tests (mocked model).
    ├──  test_imputation_integration.py - integration tests (real model).
    ├── test_survivability_preprocessing.py
    ├── test_survivability_prediction.py
    ├── test_survivability_training.py
    └── test_survivability_model_io.py
```

## Getting Started

Python 3.14 is the minimum supported and default development version.

Install `uv` for your chosen OS from:
```
https://docs.astral.sh/uv/getting-started/installation/
```
and confirm it is installed with `uv --version`.
You should see something like 
```console
C:\...\Planting-Optimisation-Tool > uv --version
> uv 0.8.14
```
Then run
```bash
cd ..
cd datascience
```
Run `uv sync` to install all dependencies from `pyproject.toml` for the datascience directory.

If there are additional python packages you require, run `uv add packagename` to add it to the project.

This project uses Ruff linter and formatter (https://docs.astral.sh/ruff/tutorial/) to enforce PEP 8 style guide for python (https://peps.python.org/pep-0008/)

To run, from the base directory of your team, enter `uv run ruff check` and it will test your code for issues. 

You can also choose to run `uv run ruff check --fix` to automatically fix any linting issues.

## Testing

The Data Science module uses pytest for automated testing.

The test suite includes unit and integration tests for the Data Science libraries, including the imputation service and survivability model.

The survivability model tests cover data preprocessing, feature engineering, model training, prediction, and model saving and loading.

The Data Science and GIS CI pipelines also include pytest coverage reporting.

To run the entire Data Science test suite, execute the following command from the `datascience` directory:

```bash
uv run python -m pytest
```


# Models

## Imputation Model

Fills missing environmental variables (`elevation_m`, `slope`, `temperature_celsius`, `rainfall_mm`, `ph`) in a farm profile using a trained `IterativeImputer` + `RandomForestRegressor` pipeline. Used as a graceful fallback when field data is unavailable.

- **Service:** `src/imputation/imputation_service.py` — exposes `impute_missing(profile)`.
- **To retrain:** run `notebooks/imputation_model_training.ipynb`. Artefacts saved to `src/models/imputation/`.

## Growth Model

Predicts annualised trunk circumference growth rate (cm/year) per tree species from historical TreeO2 measurement data. Used to rank species by expected growth trajectory at planting time.

## Survivability Model

The survivability model is used to support tree survival analysis. The model was updated through data remediation, baseline retraining, training logic improvements, and feature engineering.

Completed work includes:

- Survivability model data remediation and baseline retraining.
- Survivability model training logic improvements.
- Survivability model feature engineering.
- Survivability model refactoring into reusable Python modules.


The refactored survivability model supports data preprocessing, feature engineering, model training and prediction without requiring the original notebook.

- **Service:** `src/survivability/prediction.py` — exposes `predict_survival()`.
- **Model artefact:** `src/models/survivability/survivability_pipeline.joblib`.
- **Model loading:** `src/survivability/model_io.py` — exposes `load_model()`.
- **To retrain:** use the training functions in `src/survivability/training.py`.
- **Documentation:** [Tree Survival Prediction Model](docs/tree_survivability_model_doc.md).

### Survivability Prediction API

The survivability prediction API provides access to the trained survivability model through REST endpoints using FastAPI. It accepts tree and farm environmental information and returns the predicted survival probability, survival classification and environmental warnings.

#### Running the API

From the `datascience` directory, install the required dependencies:

```bash
uv sync
```

Start the API server:

```bash
uv run uvicorn src.api.main:app --reload
```

The API will be available at `http://127.0.0.1:8000`.

#### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Checks whether the API is running. |
| POST | `/predict/survivability` | Returns the predicted survival probability, classification and environmental warnings. |

#### API Documentation and Testing

Interactive API documentation is available through Swagger UI at `http://127.0.0.1:8000/docs`.

Swagger UI allows developers to view the request and response schemas, submit prediction requests and test the API endpoints directly.

The API also validates incoming requests before passing the input data to the survivability model.

## Suitability Scoring

The suitability scoring library calculates species suitability based on farm environmental conditions and species requirements.

Completed work includes:

- Suitability scoring architecture modernisation.
- Expert-driven weight calculation using AHP.
- Data-driven and hybrid weight calculation.
- Species-specific exclusion logic.
- Biological dependency enforcement.
- Ecological function integration.


## Configuration
The global configuration for the suitability scoring is contained (`config/recommend.yaml`). The soil texture compatibility map in that file has been generated with the script `src/scripts/generate_soil_texture_compatibility_yaml`. The compatibility scores are set by adjacency on the texture triangle:

* exact = 1.0
* 1-step neighbours (e.g., loam ↔ sandy_loam) ≈ 0.8
* 2-step ≈ 0.6
* 3-step=0.4
* \>=4-step=0.3
* hard incompatibilities as 0.0.

![USDA soil texture triangle](docs/images/USDA_soil_texture_triangle.png)

The rationale of this approach is that scores are monotonic with textural proximity, aligning with agronomic intuition (coarser textures differ in water holding and nutrient retention vs finer textures).

Species-specific overrides (`species_params`) are built into the database and in the current version cannot be changed once the database is initialised. Before database ingestion the parameters can be edited in the `..\src\scripts\data\species_params20260112.csv` file.


For a full description of how to configure the suitability scoring library documentation (`docs/scoring_design.md`).

## Usage as a Library
```{python}
# Load configuration and data
from yourlib import (
     load_yaml,
     build_species_params_dict,
     build_rules_dict,
     calculate_suitability,
     build_species_recommendations,
 )

# Load configuration file
cfg = load_yaml("config.yaml")

# Build parameters index and scoring rules
params = build_species_params_dict(species_params_rows, cfg)
rules = build_rules_dict(species_list, params, cfg)

# Score all species for the farm and get explanations
# farm single farm profile dict
results, scores = calculate_suitability(farm, species_list, rules, cfg)

# Produce ranked recommendations
recs = build_species_recommendations(results)
recs[:3]
[{'species_id': 101, 'species_name': 'X', 'species_common_name': 'Y',
  'score_mcda': 0.842, 'rank_overall': 1,
  'key_reasons': ['Soil:exact match', 'Rainfall:inside preferred range', ...]},
 ...]
```
