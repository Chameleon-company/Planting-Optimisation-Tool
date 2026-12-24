"""GET /sapling_estimation/{farm_id}/species-mix (#634)."""

from unittest.mock import AsyncMock

import pytest
from geoalchemy2 import WKTElement
from sqlalchemy import func, select, text

from src.models.boundaries import FarmBoundary
from src.models.farm import Farm
from src.models.planting_estimates import PlantingEstimate
from src.models.recommendations import Recommendation
from src.models.species import Species
from src.services.sapling_estimation import SaplingEstimationService

FARM_X_SCORES = [0.97, 0.94, 0.93, 0.90, 0.88, 0.85, 0.82, 0.76, 0.71]


def _url(farm_id: int) -> str:
    return f"/sapling_estimation/{farm_id}/species-mix"


def _capacity(monkeypatch, additional: int | None):
    """Stands in for the terrain calculation. None means it couldn't run."""
    item = {"status": "failed", "message": "DEM not found"} if additional is None else {"status": "success", "additional_sapling_count": additional}
    mock = AsyncMock(return_value={"status": "success", "farm_count": 1, "results": [item]})
    monkeypatch.setattr(SaplingEstimationService, "run_estimation", mock)
    return mock


async def _add_farm(async_session, owner) -> Farm:
    farm = Farm(
        rainfall_mm=1000,
        temperature_celsius=25,
        elevation_m=100,
        ph=6.5,
        soil_texture_id=1,
        area_ha=10,
        baseline_tree_count=0,
        latitude=0,
        longitude=0,
        coastal=False,
        riparian=False,
        nitrogen_fixing=False,
        shade_tolerant=False,
        bank_stabilising=False,
        slope=5,
    )
    farm.owners = [owner]
    async_session.add(farm)
    await async_session.flush()
    await async_session.refresh(farm)
    return farm


async def _add_recommendations(async_session, farm: Farm, scores: list[float], excluded: int = 0) -> list[Species]:
    species = []
    for i in range(len(scores) + excluded):
        sp = Species(
            name=f"Species {i + 1}",
            common_name=f"Common {i + 1}",
            rainfall_mm_min=800,
            rainfall_mm_max=2000,
            temperature_celsius_min=15,
            temperature_celsius_max=30,
            elevation_m_min=0,
            elevation_m_max=1000,
            ph_min=5.0,
            ph_max=8.0,
            coastal=False,
            riparian=False,
            nitrogen_fixing=False,
            shade_tolerant=False,
            bank_stabilising=False,
        )
        async_session.add(sp)
        species.append(sp)
    await async_session.flush()

    for rank, (sp, score) in enumerate(zip(species, scores), start=1):
        async_session.add(Recommendation(farm_id=farm.id, species_id=sp.id, rank_overall=rank, score_mcda=score, key_reasons=[]))
    # Excluded species are stored with rank and score -1
    for sp in species[len(scores) :]:
        async_session.add(Recommendation(farm_id=farm.id, species_id=sp.id, rank_overall=-1, score_mcda=-1, key_reasons=["excluded"]))
    await async_session.flush()
    return species


@pytest.fixture
async def farm(async_session, test_officer_user, setup_soil_texture):
    return await _add_farm(async_session, test_officer_user)


async def test_farm_x_returns_three_mixes(async_client, async_session, farm, officer_auth_headers, monkeypatch):
    _capacity(monkeypatch, 1000)
    await _add_recommendations(async_session, farm, FARM_X_SCORES, excluded=1)

    response = await async_client.get(_url(farm.id), headers=officer_auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["message"] is None
    assert body["basis"] == "additional_capacity"
    assert body["trees_to_split"] == 1000
    assert body["spare_percent"] == 10
    assert body["seedlings_to_collect"] == 1100
    assert body["settings"] == {"top_fit_threshold": 0.8, "min_trees_per_species": 10}
    assert body["plant_with_care"] == []
    assert "reason" not in body

    mixes = {m["mix"]: m for m in body["mixes"]}
    assert [m["mix"] for m in body["mixes"]] == ["balanced", "more_species", "best_match"]
    assert [sp["trees"] for sp in mixes["balanced"]["species"]] == [200, 150, 150, 150, 150, 100, 100]
    assert [sp["trees"] for sp in mixes["more_species"]["species"]] == [143, 143, 143, 143, 143, 143, 142]
    assert [sp["trees"] for sp in mixes["best_match"]["species"]] == [350, 250, 200, 200]
    assert all(m["total"] == 1000 for m in body["mixes"])

    # Species below 0.8 and excluded species get no trees
    names = {sp["species_name"] for m in body["mixes"] for sp in m["species"]}
    assert names == {f"Species {i}" for i in range(1, 8)}
    assert mixes["balanced"]["species"][0] == {
        "species_id": mixes["balanced"]["species"][0]["species_id"],
        "species_name": "Species 1",
        "species_common_name": "Common 1",
        "score": 0.97,
        "trees": 200,
    }


async def test_capacity_uses_report_spacing_without_saving(async_client, async_session, farm, officer_auth_headers, monkeypatch):
    estimation = _capacity(monkeypatch, 35)
    await _add_recommendations(async_session, farm, [0.90, 0.86, 0.84, 0.81])

    response = await async_client.get(_url(farm.id), headers=officer_auth_headers)

    assert response.status_code == 200
    kwargs = estimation.await_args.kwargs
    assert kwargs["farm_ids"] == [farm.id]
    assert (kwargs["spacing_x"], kwargs["spacing_y"], kwargs["max_slope"]) == (3.0, 3.0, 15.0)
    assert kwargs["persist"] is False


async def test_viewing_the_plan_never_writes_planting_estimates(async_client, async_session, farm, officer_auth_headers):
    # Real terrain calculation against a small flat DEM, as in test_sapling_router.
    await async_session.execute(text("TRUNCATE dem_table RESTART IDENTITY;"))
    await async_session.execute(
        text(
            """
            INSERT INTO dem_table (rast)
            VALUES (ST_AddBand(ST_MakeEmptyRaster(5, 5, 125, -8.9995, 0.001, -0.001, 0, 0, 4326), 1, '32BF', 100));
            """
        )
    )
    async_session.add(
        FarmBoundary(
            id=farm.id,
            external_id=farm.id,
            boundary=WKTElement("MULTIPOLYGON (((125 -9, 125 -9.002, 125.002 -9.002, 125.002 -9, 125 -9)))", srid=4326),
        )
    )
    await async_session.flush()
    await _add_recommendations(async_session, farm, [0.9, 0.85])

    response = await async_client.get(_url(farm.id), headers=officer_auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "success"
    assert body["trees_to_split"] > 0
    saved = await async_session.scalar(select(func.count()).select_from(PlantingEstimate).where(PlantingEstimate.farm_id == farm.id))
    assert saved == 0


async def test_zero_capacity_returns_no_mix(async_client, async_session, farm, officer_auth_headers, monkeypatch):
    _capacity(monkeypatch, 0)
    await _add_recommendations(async_session, farm, [0.9])

    response = await async_client.get(_url(farm.id), headers=officer_auth_headers)

    assert response.status_code == 200
    assert response.json() == {
        "status": "no_mix",
        "farm_id": farm.id,
        "reason": "no_capacity",
        "message": "This farm has no space for additional trees at the current spacing.",
        "mixes": [],
        "plant_with_care": [],
    }


async def test_fewer_trees_than_the_minimum_returns_no_mix(async_client, async_session, farm, officer_auth_headers, monkeypatch):
    _capacity(monkeypatch, 9)
    await _add_recommendations(async_session, farm, [0.9, 0.85])

    response = await async_client.get(_url(farm.id), headers=officer_auth_headers)

    assert response.status_code == 200
    assert response.json() == {
        "status": "no_mix",
        "farm_id": farm.id,
        "reason": "below_minimum",
        "message": "This farm has space for fewer than 10 trees, the smallest number suggested for one species, so no planting mix can be suggested.",
        "mixes": [],
        "plant_with_care": [],
    }


async def test_exactly_the_minimum_gives_one_species(async_client, async_session, farm, officer_auth_headers, monkeypatch):
    _capacity(monkeypatch, 10)
    await _add_recommendations(async_session, farm, [0.9, 0.85])

    response = await async_client.get(_url(farm.id), headers=officer_auth_headers)

    body = response.json()
    assert body["status"] == "success"
    assert [[sp["trees"] for sp in mix["species"]] for mix in body["mixes"]] == [[10], [10], [10]]


async def test_missing_terrain_data_returns_no_mix(async_client, farm, officer_auth_headers, monkeypatch):
    _capacity(monkeypatch, None)

    response = await async_client.get(_url(farm.id), headers=officer_auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "no_mix"
    assert body["reason"] == "missing_terrain_data"
    assert body["mixes"] == []


async def test_no_top_fit_species_returns_no_mix(async_client, async_session, farm, officer_auth_headers, monkeypatch):
    _capacity(monkeypatch, 500)
    await _add_recommendations(async_session, farm, [0.79, 0.6], excluded=1)

    response = await async_client.get(_url(farm.id), headers=officer_auth_headers)

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "no_mix"
    assert body["reason"] == "no_top_fit_species"
    assert body["mixes"] == []


async def test_officer_cannot_see_another_officers_farm(async_client, async_session, test_admin_user, setup_soil_texture, officer_auth_headers, monkeypatch):
    _capacity(monkeypatch, 100)
    other_farm = await _add_farm(async_session, test_admin_user)

    response = await async_client.get(_url(other_farm.id), headers=officer_auth_headers)

    assert response.status_code == 404


async def test_supervisor_can_see_any_farm(async_client, async_session, farm, supervisor_auth_headers, monkeypatch):
    _capacity(monkeypatch, 240)
    await _add_recommendations(async_session, farm, [0.88, 0.88])

    response = await async_client.get(_url(farm.id), headers=supervisor_auth_headers)

    assert response.status_code == 200
    assert all([sp["trees"] for sp in m["species"]] == [120, 120] for m in response.json()["mixes"])


async def test_requires_auth(async_client, farm):
    response = await async_client.get(_url(farm.id))
    assert response.status_code == 401
