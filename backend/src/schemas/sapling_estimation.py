from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, model_serializer


class PlantingGridResponse(BaseModel):
    type: str
    features: list[dict]


class SaplingEstimationRequest(BaseModel):
    farm_ids: list[int] = Field(min_length=1)
    spacing_x: float = Field(gt=0)
    spacing_y: float = Field(gt=0)
    max_slope: float = Field(ge=0)


class PortfolioEstimationRequest(BaseModel):
    """Calculation parameters for all farms owned by the authenticated user."""

    model_config = ConfigDict(extra="forbid")

    spacing_x: float = Field(gt=0, allow_inf_nan=False)
    spacing_y: float = Field(gt=0, allow_inf_nan=False)
    max_slope: float = Field(ge=0, allow_inf_nan=False)


class SaplingEstimationItem(BaseModel):  # Estimation result for a single farm
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    status: str = "success"
    farm_id: int
    message: Optional[str] = None

    pre_slope_count: Optional[int] = None
    aligned_count: Optional[int] = None
    baseline_tree_count: Optional[int] = None
    additional_sapling_count: Optional[int] = None

    optimal_angle: Optional[int] = None

    # added rotational
    rotation_average: Optional[float] = None
    rotation_std_dev: Optional[float] = None

    @model_serializer(mode="wrap")
    def serialize_item(self, handler):
        data = handler(self)
        # Preserve an explicit null angle for zero-capacity estimates,
        # even when the API excludes other None fields.
        if self.status == "success" and self.aligned_count == 0 and self.optimal_angle is None:
            data["optimal_angle"] = None
        return data


class SaplingEstimationResponse(BaseModel):
    status: str = "success"
    farm_count: int
    results: list[SaplingEstimationItem]
