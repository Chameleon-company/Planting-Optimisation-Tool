from datetime import datetime, timezone
from typing import List, Optional

from pydantic import BaseModel, ConfigDict

from src.schemas.species_mix import SpeciesMixResponse


class SaplingReportSummary(BaseModel):
    """Sapling capacity numbers for a farm, using the product's default spacing and slope settings."""

    model_config = ConfigDict(from_attributes=True)

    aligned_count: Optional[int] = None
    baseline_tree_count: Optional[int] = None
    additional_sapling_count: Optional[int] = None


class RecommendationReportEntry(BaseModel):
    """Represents a single species recommendation within a report."""

    model_config = ConfigDict(from_attributes=True)

    species_id: int
    species_name: str
    species_common_name: str
    rank_overall: int
    score_mcda: float
    key_reasons: List[str]


class FarmReportMetadata(BaseModel):
    """Basic farm details to include in the report header."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    user_name: str
    rainfall_mm: int
    temperature_celsius: int
    elevation_m: int
    ph: float
    soil_texture: str
    area_ha: float
    latitude: float
    longitude: float


class FarmReportContract(BaseModel):
    """The 'Contract' for reporting.py.
    Contains everything needed to generate a comprehensive farm summary.
    """

    model_config = ConfigDict(from_attributes=True)

    farm: FarmReportMetadata
    recommendations: List[RecommendationReportEntry]
    exclusions: List[RecommendationReportEntry]
    generated_at: datetime
    boundary: Optional[dict] = None
    sapling: Optional[SaplingReportSummary] = None
    planting_guidance: Optional[str] = None
    # Single-farm reports only, like boundary and sapling (#635)
    species_mix: Optional[SpeciesMixResponse] = None

    @classmethod
    def from_db_data(cls, farm_obj, recommendation_objs):
        """Adapter to assemble the report from multiple DB entities."""
        recs = [
            RecommendationReportEntry(
                species_id=r.species_id,
                species_name=r.species.name,
                species_common_name=r.species.common_name,
                rank_overall=r.rank_overall,
                score_mcda=r.score_mcda,
                key_reasons=r.key_reasons,
            )
            for r in recommendation_objs
        ]

        return cls(
            farm=FarmReportMetadata.model_validate(farm_obj),
            recommendations=recs,
            exclusions=[],
            generated_at=datetime.now(timezone.utc),
        )
