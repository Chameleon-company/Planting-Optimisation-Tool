"""Species mix for a farm's planting plan (BR-03, #634).

Splits the trees a farm can take across its Top fit species in three mixes,
using the rule agreed with the Product Owner on 7 Dec (see #633):

- Mix 1, balanced: up to 7 species, shares 20/15/15/15/15/10/10%.
- Mix 2, more species: the same species, in equal shares.
- Mix 3, best match only: up to 4 species, shares 35/25/20/20%.

With fewer species than a mix allows, the shares for the ranks that exist are
scaled up to 100%. Tied species get the same share. Each species gets at least
the minimum, and if there aren't enough trees the lowest-ranked species is
dropped and the rest recalculated. With fewer trees than the minimum, no mix
is suggested (agreed in the #698 review). Trees are whole numbers: shares are rounded
down and leftover trees go to the largest remainders, so each mix always adds
up to the number being split.

Not yet wired in (the issue says to skip these until they exist):
- #676 planned trees: the number to split is always the additional capacity.
- #677 settings: the defaults below are used.
- #678 species by VPA and "Plant with care": no VPA filter, empty list.
- #648/#649 farm to VPA link: the no-VPA rule can't apply yet, so it is skipped.
"""

from dataclasses import dataclass
from fractions import Fraction
from math import floor

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from src.models.recommendations import Recommendation
from src.services.sapling_estimation import SaplingEstimationService

# The report and calculator assume 3 x 3 m block planting on slopes up to 15
# degrees (src/services/reporting.py), so the capacity split here matches the
# number shown in the farm report.
DEFAULT_SPACING_X = 3.0
DEFAULT_SPACING_Y = 3.0
DEFAULT_MAX_SLOPE = 15.0


@dataclass(frozen=True)
class SpeciesMixSettings:
    """Values the Product Owner wants adjustable after field testing.

    Read from settings once #677 lands. Until then the agreed defaults are used.
    """

    top_fit_threshold: float = 0.8
    min_trees_per_species: int = 10
    spare_percent: int = 10


@dataclass(frozen=True)
class MixDefinition:
    mix: str
    label: str
    max_species: int
    # Percentage share by rank. None means equal shares.
    shares: tuple[int, ...] | None


MIX_DEFINITIONS: tuple[MixDefinition, ...] = (
    MixDefinition("balanced", "Mix 1: Balanced", 7, (20, 15, 15, 15, 15, 10, 10)),
    MixDefinition("more_species", "Mix 2: More species", 7, None),
    MixDefinition("best_match", "Mix 3: Best match only", 4, (35, 25, 20, 20)),
)

NO_MIX_MESSAGES = {
    "no_capacity": "This farm has no space for additional trees at the current spacing.",
    "below_minimum": "This farm has space for fewer than {min_trees} trees, the smallest number suggested for one species, so no planting mix can be suggested.",
    "no_top_fit_species": "No species are a Top fit for this farm, so no planting mix can be suggested.",
    "no_vpa_linked": "No VPA linked – link this farm to a VPA to see the planting plan.",
    "no_vpa_species": "The farm's VPA isn't growing any of this farm's Top fit species this season.",
    "missing_terrain_data": "The farm's capacity can't be calculated because its boundary or terrain data is missing.",
}


@dataclass(frozen=True)
class RankedSpecies:
    species_id: int
    species_name: str
    species_common_name: str | None
    score: float


def _rank_weights(species: list[RankedSpecies], shares: tuple[int, ...] | None) -> list[Fraction]:
    """Weights for each species, in rank order, scaled to add up to 1.

    Species with the same score share the average of the rank shares they
    cover, so tied species always get the same share.
    """
    count = len(species)
    raw = [Fraction(1)] * count if shares is None else [Fraction(s) for s in shares[:count]]

    weights: list[Fraction] = []
    i = 0
    while i < count:
        j = i
        while j + 1 < count and species[j + 1].score == species[i].score:
            j += 1
        tied_share = sum(raw[i : j + 1]) / (j - i + 1)
        weights.extend([tied_share] * (j - i + 1))
        i = j + 1

    total = sum(weights)
    return [w / total for w in weights]


def _whole_trees(trees: int, weights: list[Fraction]) -> list[int]:
    """Rounds the shares down, then gives the leftover trees to the largest
    remainders. Equal remainders go to the higher-ranked species first."""
    exact = [trees * w for w in weights]
    counts = [floor(x) for x in exact]
    leftover = trees - sum(counts)
    by_remainder = sorted(range(len(exact)), key=lambda i: (-(exact[i] - counts[i]), i))
    for i in by_remainder[:leftover]:
        counts[i] += 1
    return counts


def allocate_mix(species: list[RankedSpecies], trees: int, definition: MixDefinition, min_trees: int) -> list[tuple[RankedSpecies, int]]:
    """Splits `trees` across `species` (highest score first) for one mix.

    Drops the lowest-ranked species until every species left gets at least
    `min_trees`. The top species is never dropped: callers don't split fewer
    trees than the minimum (get_species_mix returns no mix instead).
    """
    chosen = species[: definition.max_species]
    while chosen:
        counts = _whole_trees(trees, _rank_weights(chosen, definition.shares))
        if len(chosen) == 1 or min(counts) >= min_trees:
            return list(zip(chosen, counts))
        chosen = chosen[:-1]
    return []


def seedlings_to_collect(trees: int, spare_percent: int) -> int:
    """Trees plus the spare percentage, rounded up so the farmer is never short."""
    return -(-trees * (100 + spare_percent) // 100)


def build_species_mixes(species: list[RankedSpecies], trees: int, settings: SpeciesMixSettings) -> list[dict]:
    """The three mixes, in display order. `species` must be Top fit only,
    sorted highest score first."""
    mixes = []
    for definition in MIX_DEFINITIONS:
        allocation = allocate_mix(species, trees, definition, settings.min_trees_per_species)
        mixes.append(
            {
                "mix": definition.mix,
                "label": definition.label,
                "total": sum(count for _, count in allocation),
                "species": [
                    {
                        "species_id": sp.species_id,
                        "species_name": sp.species_name,
                        "species_common_name": sp.species_common_name,
                        "score": sp.score,
                        "trees": count,
                    }
                    for sp, count in allocation
                ],
            }
        )
    return mixes


def _no_mix(farm_id: int, reason: str, min_trees: int = SpeciesMixSettings.min_trees_per_species, **extra) -> dict:
    return {
        "status": "no_mix",
        "farm_id": farm_id,
        "reason": reason,
        "message": NO_MIX_MESSAGES[reason].format(min_trees=min_trees),
        "mixes": [],
        "plant_with_care": [],
        **extra,
    }


async def _farm_capacity(db: AsyncSession, farm_id: int) -> int | None:
    """Additional capacity at the default spacing, or None if it can't be
    calculated (no boundary or no terrain data).

    Runs with persist=False so building a plan never overwrites the farm's
    saved planting grid.
    """
    result = await SaplingEstimationService().run_estimation(
        db,
        farm_ids=[farm_id],
        spacing_x=DEFAULT_SPACING_X,
        spacing_y=DEFAULT_SPACING_Y,
        max_slope=DEFAULT_MAX_SLOPE,
        persist=False,
    )
    items = result.get("results", [])
    if not items or items[0].get("status") != "success":
        return None
    return items[0].get("additional_sapling_count")


async def top_fit_species(db: AsyncSession, farm_id: int, threshold: float) -> list[RankedSpecies]:
    """The farm's saved recommendations at or above the threshold, highest
    score first. Excluded species are stored with a score of -1, so they never
    qualify."""
    result = await db.execute(
        select(Recommendation)
        .options(selectinload(Recommendation.species))
        .where(Recommendation.farm_id == farm_id)
        .where(Recommendation.rank_overall >= 0)
        .where(Recommendation.score_mcda >= threshold)
        .order_by(Recommendation.score_mcda.desc(), Recommendation.rank_overall)
    )
    return [
        RankedSpecies(
            species_id=r.species_id,
            species_name=r.species.name,
            species_common_name=r.species.common_name,
            score=r.score_mcda,
        )
        for r in result.scalars().all()
    ]


def plan_species_mix(farm_id: int, capacity: int | None, species: list[RankedSpecies], settings: SpeciesMixSettings) -> dict:
    """The planting plan from a farm's capacity and Top fit species.

    The species mix API and the farm report both use this, so they always
    show the same numbers. `capacity` is None when it couldn't be calculated.
    """
    if capacity is None:
        return _no_mix(farm_id, "missing_terrain_data")
    if capacity <= 0:
        return _no_mix(farm_id, "no_capacity")
    if capacity < settings.min_trees_per_species:
        return _no_mix(farm_id, "below_minimum", min_trees=settings.min_trees_per_species)
    if not species:
        return _no_mix(farm_id, "no_top_fit_species")

    # #676: split the farmer's planned trees when recorded. Until then, capacity.
    basis = "additional_capacity"
    trees = capacity

    return {
        "status": "success",
        "farm_id": farm_id,
        "message": None,
        "basis": basis,
        "trees_to_split": trees,
        "spare_percent": settings.spare_percent,
        "seedlings_to_collect": seedlings_to_collect(trees, settings.spare_percent),
        "settings": {
            "top_fit_threshold": settings.top_fit_threshold,
            "min_trees_per_species": settings.min_trees_per_species,
        },
        "mixes": build_species_mixes(species, trees, settings),
        "plant_with_care": [],
    }


async def get_species_mix(db: AsyncSession, farm_id: int, settings: SpeciesMixSettings | None = None) -> dict:
    """The planting plan for one farm. Read only: nothing is saved."""
    settings = settings or SpeciesMixSettings()
    capacity = await _farm_capacity(db, farm_id)
    species = await top_fit_species(db, farm_id, settings.top_fit_threshold)
    return plan_species_mix(farm_id, capacity, species, settings)
