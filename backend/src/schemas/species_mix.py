from typing import Literal, Optional

from pydantic import BaseModel, model_serializer

NoMixReason = Literal["no_capacity", "below_minimum", "no_top_fit_species", "no_vpa_linked", "no_vpa_species", "missing_terrain_data"]


class MixSpecies(BaseModel):
    species_id: int
    species_name: str
    species_common_name: Optional[str] = None
    score: float
    trees: int


class SpeciesMix(BaseModel):
    mix: Literal["balanced", "more_species", "best_match"]
    label: str
    total: int
    species: list[MixSpecies]


class SuitableSpecies(BaseModel):
    species_id: int
    species_name: str
    species_common_name: Optional[str] = None
    score: float


class PlantWithCareSpecies(BaseModel):
    species_id: int
    species_name: str
    reason: str


class SpeciesMixSettingsRead(BaseModel):
    top_fit_threshold: float
    min_trees_per_species: int


class SpeciesMixResponse(BaseModel):
    """Planting plan for one farm (#634).

    status is "success" with three mixes, or "no_mix" with a reason and a
    message the app shows as it is. Fields that don't apply are left out.
    """

    status: Literal["success", "no_mix"]
    farm_id: int
    message: Optional[str] = None
    reason: Optional[NoMixReason] = None

    basis: Optional[Literal["planned_trees", "additional_capacity"]] = None
    trees_to_split: Optional[int] = None
    spare_percent: Optional[int] = None
    seedlings_to_collect: Optional[int] = None
    settings: Optional[SpeciesMixSettingsRead] = None

    # Only for a farm with no VPA linked
    additional_capacity: Optional[int] = None
    suitable_species: Optional[list[SuitableSpecies]] = None

    mixes: list[SpeciesMix]
    plant_with_care: list[PlantWithCareSpecies]

    @model_serializer(mode="wrap")
    def drop_unused_fields(self, handler):
        data = handler(self)
        # message is always sent (null on success), the rest only when set
        return {k: v for k, v in data.items() if v is not None or k == "message"}
