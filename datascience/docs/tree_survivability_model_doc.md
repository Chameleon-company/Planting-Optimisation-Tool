# Tree Survival Prediction Model - Documentation

## Overview
This model predicts whether a tree planted in Timor-Leste is likely to **survive** or **die**, based on the environmental conditions at its farm location and basic information about the tree. It was trained on TreeO2 (Dec 5) dataset covering tree-scan records across multiple farms.

This model is intended to support planting decisions by flagging trees or sites where survival is at risk which will help field staff focus their attention before problems occur.

---

## What the Model Predicts
The model outputs:
- **A survival probability** - the estimated chance the tree will survive (in percentage)
- **A prediction label** - `Survived` or `Died`, based on a tuned decision threshold

---

## Inputs Required

| Input | Description | Example |
|---|---|---|
| `species_name` | Normalised tree species name (must match species reference table) | `"Ai-kamelli"` |
| `temp` | Mean annual temperature at the farm location (°C) | `24.5` |
| `rain` | Mean annual rainfall at the farm location (mm) | `1200` |
| `elev` | Mean elevation of the farm (metres above sea level) | `450` |
| `slope` | Mean slope of the farm (degrees) | `12` |
| `ph` | Soil pH at the farm | `6.2` |
| `trunk_circumference` | Trunk circumference at time of scan (cm) | `15.0` |
| `planted_month` | Month the tree was planted (1–12) | `3` |
| `age_months` | Age of the tree in months at time of scan | `24` |

---

## Outputs of the Model

The model returns three things:

1. **Warnings** - if any environmental condition falls outside the species's known optimal range, or other potential risk factors are identified, a list of warnings is returned. These do not block the prediction but flag potential risk factors.
2. **Predicted survival probability** - the higher this value, the more likely the tree will survive.
3. **Prediction label** - `Survived` or `Died`, based on the tuned threshold.

### Understanding the Decision Threshold

The threshold was chosen to maximise the **F2 score**, which weights recall (catching dying trees) twice as heavily as precision. This means:

- The model is deliberately biased toward flagging trees as "at risk"
- Some trees predicted to die will actually survive (false alarms are expected)
- This trade-off is intentional as **missing a tree that will die is more costly than raising a false alarm**

---

## Model Performance

Evaluated on a held-out test set of approximately 196,700 tree records not used during training.

| Metric | Value | Plain-language meaning |
|---|---|---|
| ROC-AUC | 0.881 | Strong ability to separate survivors from deaths |
| Recall (Died) | 65% | Correctly flags approximately 2 in 3 trees that will die |
| Precision (Died) | 30% | 1 in 3 flagged trees are actually at risk |
| F2 Score (Died) | 0.528 | Best recall-weighted performance across all models tested |

**In practice:** if the model flags 100 trees as likely to die, approximately 30 will genuinely be at risk. Of all trees that actually die, the model catches roughly 65% of them.

---

## Limitations

**1. Class Imbalance**
Only ~5.6% of tree records are labelled as dead. Even with class weighting, the model has limited examples of dying trees to learn from. This is the primary reason precision for the "Died" class is low.

**2. How "Death" is Defined**
A tree is labelled "dead" when its FOB tag was later reused for a different tree which is used as a proxy for death, not a direct observation.

**3. Environmental Data Is Farm-Level**
Temperature, rainfall, elevation, slope, and soil pH are averaged at the farm level. Two trees on the same farm receive identical environmental inputs regardless of where they sit on the land and if there are any micro variation in any variables between them.

---

## Key Findings from Model Development

**Feature engineering was the critical breakthrough.**
Models trained on only the six raw environmental features resulted in ROC-AUC being approximately 0.754 regardless of algorithm. Adding trunk circumference, planting month, tree age, and four species-specific "outside optimal range" distances lifted performance to ROC-AUC 0.881. The optimal range features contributed most to this improvement.

**Synthetic oversampling (SMOTE-ENN) did not improve results.**
SMOTE-ENN has been tested but underperformed class-weighted LightGBM with threshold tuning, ROC-AUC 0.796 vs 0.881, F2 0.496 vs 0.528.

**Threshold tuning is essential for this use case.**
The default 50% threshold results in very few "Died" predictions. Moving it using F2 score roughly doubled recall for the "Died" class.

---

## Summary of Models Compared

| Model | ROC-AUC | Recall (Died) | Precision (Died) | F2 (Died) |
|---|---|---|---|---|
| Baseline (majority class) | - | 0% | - | 0.000 |
| Random Forest (no weighting) | 0.754 | 3% | 21% | 0.038 |
| Random Forest (balanced) | 0.754 | 56% | 12% | 0.359 |
| Random Forest (balanced + threshold) | 0.754 | 71% | 19% | 0.494 |
| LightGBM (balanced + threshold) | 0.881 | 61% | 24% | 0.461 |
| Random Forest (threshold) + SMOTE-ENN | 0.796 | 59% | 28% | 0.496 |
| **LightGBM (tuned + threshold) - selected** | **0.881** | **65%** | **30%** | **0.528** |

---

## Data Sources

- **Tree scan data:** TreeO2 (Dec 5)
- **Farm environmental data:** farm_master.csv (temperature, rainfall, elevation, slope, pH per farm)
- **Species optimal ranges:** species_20251222.csv (rainfall, temperature, elevation, pH min/max per species)
---

## Survivability Model Refactoring (#260)

The survivability model has been refactored from the original
Jupyter notebook into reusable Python modules to improve
maintainability, testability and support backend integration.

### Module Structure

| Module | Description |
|---|---|
| `preprocessing.py` | Data cleaning, species name normalisation and feature engineering. |
| `prediction.py` | Prediction input preparation, survival probability calculation and environmental warnings. |
| `training.py` | LightGBM pipeline creation, model training and optimal threshold calculation. |
| `model_io.py` | Saving and loading the trained model and classification threshold. |

All modules are located in `src/survivability/`.

### Data Preprocessing and Feature Engineering

The `prepare_model_input()` function prepares tree and farm
data for the survivability model.

The preprocessing process includes:

1. Cleaning numerical tree data.
2. Standardising species names using known aliases.
3. Merging tree records with farm environmental data.
4. Removing records with missing environmental values.
5. Calculating tree age in months.
6. Calculating environmental distances from species-specific
   optimal ranges.
7. Selecting the 13 required model features.

The model uses the following features:

| Feature | Description |
|---|---|
| `temp_mean` | Mean annual temperature. |
| `rain_mean` | Mean annual rainfall. |
| `elev_mean` | Mean farm elevation. |
| `slope_mean` | Mean farm slope. |
| `ph` | Soil pH. |
| `correct_tree_species_name` | Normalised tree species name. |
| `trunk_circumference` | Tree trunk circumference. |
| `planted_month` | Planting month. |
| `age_months` | Tree age in months. |
| `rain_outside_opt` | Distance outside optimal rainfall range. |
| `temp_outside_opt` | Distance outside optimal temperature range. |
| `elev_outside_opt` | Distance outside optimal elevation range. |
| `ph_outside_opt` | Distance outside optimal soil pH range. |

The `make_preprocessor()` function applies one-hot encoding
to the species feature and passes numerical features directly
to the LightGBM model.

### Trained Model

The trained LightGBM pipeline and classification threshold
are stored in:

`src/models/survivability/survivability_pipeline.joblib`

The saved model can be loaded directly for prediction
without requiring retraining.

### Validation Results

The refactored implementation was validated against the
original survivability model notebook.

- All 13 model features matched across 983,523 tree records.
- The retrained model achieved a ROC-AUC of approximately 0.881.
- The optimal death probability threshold was approximately 0.6218.
- Prediction probabilities remained unchanged after saving
  and reloading the trained model.

### Unit Testing

A total of 25 new unit tests were developed to verify the
functionality of the refactored modules.

The tests cover:

- Data cleaning and preprocessing.
- Feature engineering.
- Prediction input preparation.
- Survival prediction and environmental warnings.
- Model training and threshold calculation.
- Model saving and loading.

The entire Data Science test suite was executed, and all
152 tests passed.

To run the tests from the `datascience` directory:

```bash
uv run python -m pytest
```

### Using the Survivability Model

#### Loading the Model

Run the following from the `datascience` directory:

```python
from src.survivability.model_io import load_model

pipeline, threshold = load_model(
    "src/models/survivability/survivability_pipeline.joblib"
)
```

#### Additional Prediction Requirements

| Parameter | Description |
|---|---|
| `optima_df` | DataFrame containing species-specific optimal environmental ranges. |
| `pipeline` | Loaded prediction pipeline. |
| `threshold` | Tuned death probability threshold. |
| `slope_min` | Minimum observed farm slope. |
| `slope_max` | Maximum observed farm slope. |

The species optimal range DataFrame requires the following
columns:

- `species_name`
- `rainfall_min`, `rainfall_max`
- `temp_min`, `temp_max`
- `alt_min`, `alt_max`
- `ph_min`, `ph_max`

#### Making a Prediction

After preparing the species optimal ranges and slope bounds,
the prediction function can be called as follows:

```python
from src.survivability.prediction import predict_survival

result = predict_survival(
    species_name="Ai-kamelli",
    temp=24.5,
    rain=1200,
    elev=450,
    slope=12,
    ph=6.2,
    trunk_circumference=15.0,
    planted_month=3,
    age_months=24,
    optima_df=optima_df,
    pipeline=pipeline,
    threshold=threshold,
    slope_min=slope_min,
    slope_max=slope_max,
)

print(result)
```

#### Prediction Output

| Key | Description |
|---|---|
| `survival_probability` | Estimated survival probability as a percentage (0–100). |
| `prediction` | Classification label: `Survived` or `Died`. |
| `warnings` | List of environmental and species-related warnings. |

### Backend Integration

The survivability model is now accessible through a REST API
implemented using FastAPI under Ticket #261.

The API integrates the refactored survivability modules to
provide survival probabilities, prediction labels and
environmental warnings without requiring users to interact
directly with the Python prediction functions.

---

## Survivability Prediction API (#261)

The survivability prediction API was developed using FastAPI to provide access to the trained survivability model through REST endpoints.

### API Module Structure

All API modules are located in `src/api/`.

| Module | Description |
|---|---|
| `main.py` | Defines the API application and endpoints. |
| `schemas.py` | Defines request and response schemas and input validation. |
| `dependencies.py` | Manages API dependencies and model loading. |

### Running the API

From the `datascience` directory, install the required dependencies:

```bash
uv sync
```

Start the API server:

```bash
uv run uvicorn src.api.main:app --reload
```

The API is available locally at `http://127.0.0.1:8000`.

### API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/health` | Checks whether the API is running. |
| POST | `/predict/survivability` | Accepts tree and farm information and returns survival predictions. |

### Health Check

The `/health` endpoint can be used to verify that the API is running.

Example response (HTTP 200):

```json
{
    "status": "healthy"
}
```

### Making a Prediction

Send a POST request to `/predict/survivability` with the required tree and farm information.

Example request:

```json
{
    "species_name": "Ai-bubur (mutin)",
    "temp": 25,
    "rain": 1500,
    "elev": 500,
    "slope": 10,
    "ph": 14,
    "trunk_circumference": 15,
    "planted_month": 6,
    "age_months": 24
}
```

Example response (HTTP 200):

```json
{
    "survival_probability": 56.88278436626625,
    "prediction": "Survived",
    "warnings": [
        "Temperature is outside the species' optimal range",
        "Soil pH is outside the species' optimal range"
    ]
}
```

The survival probability is returned as a percentage between 0 and 100.

### Input Validation and Error Handling

Incoming requests are validated using Pydantic schemas before being passed to the prediction function.

Requests containing missing required fields or values that violate the input schema return an HTTP 422 validation error.

Environmental conditions outside the species-specific optimal ranges generate warnings rather than preventing predictions.

### API Documentation and Testing

Interactive API documentation is automatically generated by FastAPI and is available through Swagger UI at:

`http://127.0.0.1:8000/docs`

Both the health check and survivability prediction endpoints were successfully tested using Swagger UI.

Following integration with the latest master branch, all 152 existing Data Science unit tests passed.

### Frontend Integration

The API provides an interface for future frontend integration under Ticket #681.

The frontend should:

- Collect the required tree and farm information.
- Send a POST request to `/predict/survivability`.
- Display the survival probability and prediction label.
- Display environmental warnings when available.
- Handle invalid inputs, loading states and API errors.

Frontend integration depends on the API being merged and made accessible to the frontend application.
