from pydantic import BaseModel, Field


class SurvivabilityRequest(BaseModel):
    """Input data required for tree survival prediction."""

    species_name: str = Field(min_length=1)
    temp: float
    rain: float = Field(ge=0)
    elev: float
    slope: float = Field(ge=0, le=90)
    ph: float = Field(ge=0, le=14)
    trunk_circumference: float = Field(ge=0)
    planted_month: int = Field(ge=1, le=12)
    age_months: float = Field(ge=0)


class SurvivabilityResponse(BaseModel):
    """Output returned by the survivability model."""

    survival_probability: float = Field(ge=0, le=100)
    prediction: str
    warnings: list[str]
