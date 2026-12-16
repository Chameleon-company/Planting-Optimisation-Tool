import pytest
from sqlalchemy import delete, inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from src.models import (
    AdministrativePost,
    Aldeia,
    Farm,
    Farmer,
    Municipality,
    Suco,
    Vpa,
    VpaImplementer,
)
from src.services.farm_programme import resolve_vpa_id_by_gs_id


@pytest.fixture
def synthetic_farm_values(setup_soil_texture):
    return {
        "rainfall_mm": 1000,
        "temperature_celsius": 25,
        "elevation_m": 100,
        "ph": 6.0,
        "soil_texture_id": setup_soil_texture[0].id,
        "area_ha": 2.5,
        "latitude": 1.0,
        "longitude": 1.0,
        "slope": 5.0,
    }


@pytest.fixture
async def programme_references(async_session):
    municipality = Municipality(name="Synthetic Municipality", name_key="synthetic municipality")
    post = AdministrativePost(name="Synthetic Post", name_key="synthetic post", municipality=municipality)
    suco = Suco(name="Synthetic Suco", name_key="synthetic suco", administrative_post=post)
    aldeia = Aldeia(name="Synthetic Aldeia", name_key="synthetic aldeia", suco=suco)
    farmer = Farmer(treeo2_farmer_id="0001")
    implementer = VpaImplementer(name="Synthetic Implementer", name_key="synthetic implementer")
    vpa = Vpa(name="Synthetic VPA", gs_id="GS-SYN-001", implementer=implementer)
    async_session.add_all([aldeia, farmer, vpa])
    await async_session.flush()
    return farmer, aldeia, vpa


async def test_farm_programme_relationships(async_session, synthetic_farm_values, programme_references):
    farmer, aldeia, vpa = programme_references
    other_vpa = Vpa(name="Second Synthetic VPA", gs_id="GS-SYN-002", implementer=vpa.implementer)
    first = Farm(
        **synthetic_farm_values,
        programme_farm_code="RM-0012",
        farmer=farmer,
        aldeia=aldeia,
        vpa=vpa,
    )
    second = Farm(**synthetic_farm_values, farmer=farmer, vpa=vpa)
    legacy = Farm(**synthetic_farm_values)
    async_session.add_all([first, second, legacy, other_vpa])
    await async_session.flush()

    first.vpa = other_vpa
    await async_session.flush()
    assert inspect(Farm).relationships["vpa"].uselist is False
    assert inspect(Farm).relationships["farmer"].uselist is False
    assert await async_session.scalar(select(Farm.vpa_id).where(Farm.id == first.id)) == other_vpa.id
    assert await async_session.scalar(select(Farm.vpa_id).where(Farm.id == second.id)) == vpa.id
    assert set((await async_session.scalars(select(Farm.id).where(Farm.farmer_id == farmer.id))).all()) == {first.id, second.id}
    assert (
        legacy.farmer_id,
        legacy.aldeia_id,
        legacy.vpa_id,
        legacy.programme_farm_code,
    ) == (None, None, None, None)
    assert second.programme_farm_code is None
    assert first.aldeia.suco.administrative_post.municipality.name_key == "synthetic municipality"
    assert farmer.treeo2_farmer_id == "0001"
    assert set(Farmer.__table__.columns.keys()) == {"id", "treeo2_farmer_id"}


async def test_resolve_vpa_id_uses_exact_gold_standard_id(async_session, programme_references):
    _, _, vpa = programme_references
    assert await resolve_vpa_id_by_gs_id(async_session, "GS-SYN-001") == vpa.id
    assert await resolve_vpa_id_by_gs_id(async_session, "gs-syn-001") is None
    assert await resolve_vpa_id_by_gs_id(async_session, "GS-SYN-999") is None


async def test_unique_programme_identifiers(async_session, synthetic_farm_values, programme_references):
    farmer, _, vpa = programme_references
    async_session.add(Farm(**synthetic_farm_values, programme_farm_code="RM-0012"))
    await async_session.flush()

    duplicates = [
        (
            Farmer(treeo2_farmer_id=farmer.treeo2_farmer_id),
            "uq_farmers_treeo2_farmer_id",
        ),
        (
            Vpa(
                name="Duplicate GS ID",
                gs_id=vpa.gs_id,
                implementer_id=vpa.implementer_id,
            ),
            "uq_vpas_gs_id",
        ),
        (
            Farm(**synthetic_farm_values, programme_farm_code="RM-0012"),
            "uq_farms_programme_farm_code",
        ),
    ]
    for entry, constraint in duplicates:
        with pytest.raises(IntegrityError, match=constraint):
            async with async_session.begin_nested():
                async_session.add(entry)
                await async_session.flush()


@pytest.mark.parametrize("code", ["RM-0012", "synthetic-source-code", "S" * 64])
async def test_programme_farm_code_preserves_stored_value(async_session, synthetic_farm_values, code):
    farm = Farm(**synthetic_farm_values, programme_farm_code=code)
    async_session.add(farm)
    await async_session.flush()

    stored_code = await async_session.scalar(select(Farm.programme_farm_code).where(Farm.id == farm.id))
    assert stored_code == code


@pytest.mark.parametrize("column", ["farmer_id", "aldeia_id", "vpa_id"])
async def test_unknown_farm_reference(async_session, synthetic_farm_values, column):
    with pytest.raises(IntegrityError, match=f"fk_farms_{column}"):
        async with async_session.begin_nested():
            async_session.add(Farm(**synthetic_farm_values, **{column: -1}))
            await async_session.flush()


@pytest.mark.parametrize(
    ("model", "parent_column", "constraint"),
    [
        (
            AdministrativePost,
            "municipality_id",
            "fk_administrative_posts_municipality_id",
        ),
        (Suco, "administrative_post_id", "fk_sucos_administrative_post_id"),
        (Aldeia, "suco_id", "fk_aldeias_suco_id"),
        (Vpa, "implementer_id", "fk_vpas_implementer_id"),
    ],
)
async def test_unknown_lookup_parent(async_session, model, parent_column, constraint):
    fields = {"gs_id": "GS-SYN-001"} if model is Vpa else {"name_key": "synthetic lookup"}
    with pytest.raises(IntegrityError, match=constraint):
        async with async_session.begin_nested():
            async_session.add(model(name="Synthetic Lookup", **fields, **{parent_column: -1}))
            await async_session.flush()


async def test_location_name_key_is_unique_within_parent(async_session, programme_references):
    _, aldeia, _ = programme_references
    another_suco = Suco(
        name="Second Synthetic Suco",
        name_key="second synthetic suco",
        administrative_post=aldeia.suco.administrative_post,
    )
    async_session.add(Aldeia(name=aldeia.name, name_key=aldeia.name_key, suco=another_suco))
    await async_session.flush()

    with pytest.raises(IntegrityError, match="uq_aldeias_suco_name_key"):
        async with async_session.begin_nested():
            async_session.add(Aldeia(name=aldeia.name, name_key=aldeia.name_key, suco_id=aldeia.suco_id))
            await async_session.flush()


async def test_blank_treeo2_id_is_rejected(async_session):
    with pytest.raises(IntegrityError, match="ck_farmers_treeo2_farmer_id_nonblank"):
        async with async_session.begin_nested():
            async_session.add(Farmer(treeo2_farmer_id=" \t "))
            await async_session.flush()


async def test_deleting_linked_reference_cannot_clear_a_farm_link(async_session, synthetic_farm_values, programme_references):
    farmer, aldeia, vpa = programme_references
    farm = Farm(**synthetic_farm_values, farmer=farmer, aldeia=aldeia, vpa=vpa)
    async_session.add(farm)
    await async_session.flush()
    farm_id = farm.id
    farmer_id = farmer.id

    # Load the back-reference to verify the ORM does not clear it before deleting.
    farmer = await async_session.scalar(select(Farmer).where(Farmer.id == farmer_id).options(selectinload(Farmer.farms)))
    assert farmer.farms == [farm]
    with pytest.raises(IntegrityError, match="fk_farms_farmer_id"):
        async with async_session.begin_nested():
            await async_session.delete(farmer)
            await async_session.flush()

    vpa_id = await async_session.scalar(select(Farm.vpa_id).where(Farm.id == farm_id))
    with pytest.raises(IntegrityError, match="fk_farms_vpa_id"):
        async with async_session.begin_nested():
            await async_session.execute(delete(Vpa).where(Vpa.id == vpa_id))
    assert await async_session.scalar(select(Farm.farmer_id).where(Farm.id == farm_id)) == farmer_id


async def test_existing_farm_routes_do_not_expose_or_update_programme_links(async_client, async_session, admin_auth_headers, synthetic_farm_values, programme_references):
    farmer, _, _ = programme_references
    linked = Farm(**synthetic_farm_values, name="Synthetic farm", farmer=farmer)
    unlinked = Farm(**synthetic_farm_values, name="Synthetic unlinked farm")
    async_session.add_all([linked, unlinked])
    await async_session.flush()

    responses = [
        await async_client.get(f"/farms/{linked.id}", headers=admin_auth_headers),
        await async_client.get("/farms/search", params={"name": "Synthetic farm"}, headers=admin_auth_headers),
        await async_client.get("/auth/users/me/items", headers=admin_auth_headers),
        await async_client.put(
            f"/farms/{unlinked.id}",
            json={"farmer_id": farmer.id, "name": "Synthetic edited farm"},
            headers=admin_auth_headers,
        ),
    ]
    for response in responses:
        assert response.status_code == 200
        assert "farmer_id" not in response.text
        assert "treeo2_farmer_id" not in response.text
        assert '"0001"' not in response.text
    assert responses[-1].json()["name"] == "Synthetic edited farm"
    assert await async_session.scalar(select(Farm.farmer_id).where(Farm.id == unlinked.id)) is None
