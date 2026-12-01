"""Regression tests for #610: farm boundary access checks."""

from geoalchemy2.elements import WKTElement
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.boundaries import FarmBoundary
from src.models.farm import Farm
from src.models.user import User

FARM_DATA = {
    "rainfall_mm": 1500,
    "temperature_celsius": 22,
    "elevation_m": 500,
    "ph": 6.5,
    "soil_texture_id": 1,
    "area_ha": 5.0,
    "latitude": -8.5,
    "longitude": 126.5,
    "coastal": False,
    "riparian": False,
    "nitrogen_fixing": False,
    "shade_tolerant": False,
    "bank_stabilising": False,
    "slope": 10.5,
}


async def _create_farm_with_boundary(db: AsyncSession, owner: User) -> int:
    """Create a farm with a real boundary, owned only by this user."""
    farm = Farm(**FARM_DATA)
    farm.owners = [owner]
    db.add(farm)
    await db.flush()

    boundary = FarmBoundary(
        id=farm.id,
        external_id=farm.id,
        boundary=WKTElement(
            "MULTIPOLYGON (((126.67 -8.56, 126.68 -8.56, 126.68 -8.57, 126.67 -8.56)))",
            srid=4326,
        ),
    )
    db.add(boundary)
    await db.flush()
    return farm.id


async def test_boundary_officer_cannot_read_unowned_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    officer_auth_headers: dict,
    setup_soil_texture,
):
    """An officer must not access another user's existing farm boundary."""
    farm_id = await _create_farm_with_boundary(async_session, test_admin_user)

    response = await async_client.get(f"/farms/{farm_id}/boundary", headers=officer_auth_headers)

    assert response.status_code == 404
    assert response.json()["detail"] == "Farm not found."


async def test_boundary_supervisor_and_admin_can_read_unowned_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_officer_user: User,
    supervisor_auth_headers: dict,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """A supervisor and admin may access a farm they do not own."""
    farm_id = await _create_farm_with_boundary(async_session, test_officer_user)

    for headers in (supervisor_auth_headers, admin_auth_headers):
        response = await async_client.get(f"/farms/{farm_id}/boundary", headers=headers)
        assert response.status_code == 200, response.text
        assert response.json()["properties"]["farm_id"] == farm_id
