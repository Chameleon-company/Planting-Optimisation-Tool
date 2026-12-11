from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from ..survivability.prediction import predict_survival
from .dependencies import load_survivability_resources
from .schemas import SurvivabilityRequest, SurvivabilityResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load survivability resources when the API starts."""

    app.state.resources = load_survivability_resources()

    yield

    app.state.resources.clear()


app = FastAPI(
    title="Planting Optimisation Tool API",
    description="API for predicting tree survivability.",
    version="1.0.0",
    lifespan=lifespan,
)


@app.get("/health")
def health_check():
    """Check whether the API is running."""

    return {"status": "healthy"}


@app.post(
    "/predict/survivability",
    response_model=SurvivabilityResponse,
)
def predict(request: SurvivabilityRequest, http_request: Request):
    """Predict tree survival probability."""

    resources = http_request.app.state.resources

    result = predict_survival(
        **request.model_dump(),
        **resources,
    )

    return result
