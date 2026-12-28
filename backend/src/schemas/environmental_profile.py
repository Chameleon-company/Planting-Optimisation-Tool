from decimal import Decimal
from typing import Optional

from pydantic import ConfigDict, Field, field_validator

from src.schemas.constants import (
    RAINFALL_MAX,
    RAINFALL_MIN,
    TEMPERATURE_MAX,
    TEMPERATURE_MIN,
)
from src.schemas.farm import BaselineTreeCountField, FarmBase


class FarmProfileResponse(FarmBase):
    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
    status: str = "success"
    id: Optional[int] = None
    baseline_tree_count: BaselineTreeCountField = None
    data_source: Optional[str] = None

    rainfall_mm: Optional[int] = None

    @field_validator("rainfall_mm", mode="before")
    @classmethod
    def validate_rainfall_bounds(cls, v):
        # If it's outside of the bounds of the data_dictionary
        # It is invalid and should return None
        if v is not None and (v < RAINFALL_MIN or v > RAINFALL_MAX):
            return None
        return v

    temperature_celsius: Optional[int] = None

    @field_validator("temperature_celsius", mode="before")
    @classmethod
    def validate_temp_bounds(cls, v):
        # If it's outside of the bounds of the data_dictionary
        # It is invalid and should return None
        if v is not None and (v < TEMPERATURE_MIN or v > TEMPERATURE_MAX):
            return None
        return v

    elevation_m: Optional[int] = None
    ph: Optional[Decimal] = Field(None, alias="ph", validation_alias="soil_ph")
    slope: Optional[Decimal] = Field(None, alias="slope", validation_alias="slope_degrees")

    riparian: Optional[bool] = None
    nitrogen_fixing: Optional[bool] = None
    shade_tolerant: Optional[bool] = None
    bank_stabilising: Optional[bool] = None
    soil_texture_id: Optional[int] = None
    soil_texture: Optional[str] = None

    area_ha: Optional[Decimal] = None
    latitude: Optional[Decimal] = None
    longitude: Optional[Decimal] = None
    coastal: Optional[bool] = None

    # Imputation flags — True when the field was filled by the ML imputation service
    elevation_m_imputed: Optional[bool] = None
    slope_imputed: Optional[bool] = None
    temperature_celsius_imputed: Optional[bool] = None
    rainfall_mm_imputed: Optional[bool] = None
    ph_imputed: Optional[bool] = None
