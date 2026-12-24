"""Species mix rule (#634), checked against the worked examples agreed in #633."""

import pytest

from src.services.species_mix import (
    MIX_DEFINITIONS,
    RankedSpecies,
    SpeciesMixSettings,
    allocate_mix,
    build_species_mixes,
    seedlings_to_collect,
)

DEFAULTS = SpeciesMixSettings()


def _species(*scores: float) -> list[RankedSpecies]:
    return [RankedSpecies(i, f"Species {i}", None, s) for i, s in enumerate(scores, start=1)]


def _trees(mixes: list[dict]) -> dict[str, list[int]]:
    return {m["mix"]: [sp["trees"] for sp in m["species"]] for m in mixes}


def test_farm_x_seven_top_fit_species():
    # Species 8 and 9 (0.76, 0.71) are below the threshold, so the caller never passes them in.
    mixes = build_species_mixes(_species(0.97, 0.94, 0.93, 0.90, 0.88, 0.85, 0.82), 1000, DEFAULTS)

    assert _trees(mixes) == {
        "balanced": [200, 150, 150, 150, 150, 100, 100],
        "more_species": [143, 143, 143, 143, 143, 143, 142],
        "best_match": [350, 250, 200, 200],
    }
    assert [m["total"] for m in mixes] == [1000, 1000, 1000]
    assert seedlings_to_collect(1000, DEFAULTS.spare_percent) == 1100


def test_farm_y_minimum_drops_lowest_ranked_species():
    mixes = build_species_mixes(_species(0.90, 0.86, 0.84, 0.81), 35, DEFAULTS)

    assert _trees(mixes) == {
        "balanced": [14, 11, 10],
        "more_species": [12, 12, 11],
        "best_match": [20, 15],
    }
    assert [m["total"] for m in mixes] == [35, 35, 35]


def test_farm_z_tied_species_get_the_same_share():
    mixes = build_species_mixes(_species(0.88, 0.88), 240, DEFAULTS)

    assert _trees(mixes) == {
        "balanced": [120, 120],
        "more_species": [120, 120],
        "best_match": [120, 120],
    }


def test_mixes_come_in_display_order():
    mixes = build_species_mixes(_species(0.9), 50, DEFAULTS)
    assert [m["mix"] for m in mixes] == ["balanced", "more_species", "best_match"]


def test_fewer_species_scale_shares_up_to_100_percent():
    # Ranks 1 and 2 of the balanced mix are 20% and 15%, scaled to 4/7 and 3/7.
    balanced = MIX_DEFINITIONS[0]
    allocation = allocate_mix(_species(0.95, 0.9), 700, balanced, 10)
    assert [count for _, count in allocation] == [400, 300]


def test_allocate_mix_never_drops_the_top_species():
    # get_species_mix returns no mix below the minimum, so this only guards the function itself.
    for definition in MIX_DEFINITIONS:
        allocation = allocate_mix(_species(0.95, 0.9, 0.85), 7, definition, 10)
        assert [(sp.species_id, count) for sp, count in allocation] == [(1, 7)]


def test_minimum_comes_from_settings():
    settings = SpeciesMixSettings(min_trees_per_species=5)
    mixes = build_species_mixes(_species(0.90, 0.86, 0.84, 0.81), 35, settings)
    # With a minimum of 5, all four species fit in every mix.
    assert [len(m["species"]) for m in mixes] == [4, 4, 4]


@pytest.mark.parametrize("trees", [1, 9, 10, 37, 101, 999, 1001, 12345])
@pytest.mark.parametrize("count", [1, 2, 3, 4, 5, 7, 9])
def test_every_mix_adds_up_to_the_trees_split(trees, count):
    species = _species(*[0.99 - i * 0.02 for i in range(count)])
    for mix in build_species_mixes(species, trees, DEFAULTS):
        assert mix["total"] == trees
        assert sum(sp["trees"] for sp in mix["species"]) == trees


@pytest.mark.parametrize(("trees", "spare", "expected"), [(1000, 10, 1100), (35, 10, 39), (240, 0, 240), (7, 15, 9)])
def test_seedlings_to_collect_rounds_up(trees, spare, expected):
    assert seedlings_to_collect(trees, spare) == expected
