import json
import logging
import time
from contextlib import asynccontextmanager

from core.gee_client import init_gee
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from src.dependencies import limiter
from src.routers import (
    ahp,
    approval_requests,
    auth,
    environmental_profile,
    exclusion_rules,
    farm,
    global_weights,
    parameters,
    recommendation,
    reporting,
    sapling_estimation,
    soil_texture,
    species,
    user,
)
from src.services.epi_processing import EpiCSVError
from src.services.global_weights import GlobalWeightsCSVError


@asynccontextmanager
async def lifespan(app: FastAPI):
    # This code runs when the application starts
    try:
        init_gee()
        print("GEE initialized successfully.")
    except Exception as e:
        print(f"Failed to initialize GEE: {e}")

    yield
    print("Shutting down application...")


app = FastAPI(
    title="Planting Optimisation Tool API",
    version="1.0.0",
    lifespan=lifespan,
)

origins = [
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "https://planting-optimisation-tool.app",
    "https://www.planting-optimisation-tool.app",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
app.add_middleware(SlowAPIMiddleware)

app.include_router(auth.router)
app.include_router(user.router)  # included user router
app.include_router(approval_requests.router)
app.include_router(species.router)
app.include_router(parameters.router)
app.include_router(farm.router)
app.include_router(recommendation.router)
app.include_router(soil_texture.router)
app.include_router(environmental_profile.router)
app.include_router(exclusion_rules.router)
app.include_router(sapling_estimation.router)
app.include_router(ahp.router)
app.include_router(reporting.router)
app.include_router(global_weights.router)


@app.exception_handler(RequestValidationError)
async def request_validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for err in exc.errors():
        if err["type"] == "json_invalid":
            errors.append({"field": "body", "message": "Invalid JSON in request body"})
        else:
            errors.append(
                {
                    "field": ".".join(str(loc) for loc in err["loc"] if loc != "body"),
                    "message": err["msg"],
                }
            )
    return JSONResponse(status_code=422, content={"detail": errors, "errors": errors})


@app.exception_handler(ValidationError)
async def pydantic_validation_exception_handler(request: Request, exc: ValidationError):
    errors = [{"field": ".".join(str(loc) for loc in err["loc"]), "message": err["msg"]} for err in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": errors, "errors": errors})


@app.exception_handler(ResponseValidationError)
async def response_validation_exception_handler(request: Request, exc: ResponseValidationError):
    errors = [
        {
            "field": ".".join(str(loc) for loc in err["loc"]),
            "message": err["msg"],
        }
        for err in exc.errors()
    ]
    return JSONResponse(status_code=422, content={"detail": errors})


@app.exception_handler(GlobalWeightsCSVError)
async def global_weights_csv_exception_handler(request: Request, exc: GlobalWeightsCSVError):
    return JSONResponse(
        status_code=400,
        content={"detail": str(exc)},
    )


@app.exception_handler(EpiCSVError)
async def epi_csv_exception_handler(request: Request, exc: EpiCSVError):
    return JSONResponse(
        status_code=400,
        content={"detail": str(exc)},
    )


_request_logger = logging.getLogger("api.requests")


@app.middleware("http")
async def add_process_time_header(request: Request, call_next):
    start_time = time.perf_counter()
    response = await call_next(request)
    process_time = time.perf_counter() - start_time
    response.headers["X-Process-Time"] = str(process_time)

    _request_logger.info(
        json.dumps(
            {
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "process_time": process_time,
            }
        )
    )

    return response


@app.get("/")
def read_root():
    return {"Planting Optimisation": "Tool"}
