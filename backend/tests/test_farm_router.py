import pytest
from geoalchemy2.elements import WKTElement
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import create_access_token
from src.models.audit_log import AuditLog
from src.models.boundaries import FarmBoundary
from src.models.farm import Farm
from src.models.user import User
from src.schemas.user import Role
from src.utils.security import get_password_hash

VALID_FARM_PAYLOAD = {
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


async def test_read_farm_success_and_authorization_check(
    async_client: AsyncClient,
    async_session: AsyncSession,
    setup_soil_texture,
):
    # Create two test users
    user_a = User(
        name="User A",
        email="usera@test.com",
        hashed_password=get_password_hash("passworda"),
        role=Role.OFFICER.value,
    )
    user_b = User(
        name="User B",
        email="userb@test.com",
        hashed_password=get_password_hash("passwordb"),
        role=Role.OFFICER.value,
    )

    async_session.add_all([user_a, user_b])
    await async_session.flush()
    await async_session.refresh(user_a)
    await async_session.refresh(user_b)

    # Create auth headers for user_a
    access_token = create_access_token(data={"sub": str(user_a.id), "role": user_a.role}, token_version=user_a.token_version)
    auth_headers = {"Authorization": f"Bearer {access_token}"}

    # Setup: Create farms
    farm_data_a = {
        "rainfall_mm": 1000,
        "temperature_celsius": 25.0,
        "elevation_m": 100,
        "ph": 6.5,
        "soil_texture_id": 1,
        "area_ha": 5.0,
        "latitude": 34.0,
        "longitude": -118.0,
        "coastal": False,
        "riparian": True,
        "nitrogen_fixing": True,
        "shade_tolerant": False,
        "bank_stabilising": True,
        "slope": 10.0,
    }

    farm_a = Farm(**farm_data_a)
    farm_a.owners = [user_a]
    farm_b = Farm(**farm_data_a)
    farm_b.owners = [user_b]

    async_session.add_all([farm_a, farm_b])
    await async_session.commit()
    await async_session.refresh(farm_a)
    await async_session.refresh(farm_b)

    farm_a_id = farm_a.id
    farm_b_id = farm_b.id

    # Test 1: SUCCESS (User A reads their own farm)
    url = f"/farms/{farm_a_id}"
    response = await async_client.get(url, headers=auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == farm_a_id
    assert "owners" not in data

    # Test 2: AUTHORIZATION FAILURE (User A tries to read User B's farm)
    url = f"/farms/{farm_b_id}"
    response = await async_client.get(url, headers=auth_headers)

    assert response.status_code == 404
    assert "not found" in response.json()["detail"].lower()

    # Test 3: UNAUTHENTICATED FAILURE
    url = f"/farms/{farm_a_id}"
    response = await async_client.get(url)
    assert response.status_code == 401


async def test_profile_owner_access(
    async_client: AsyncClient,
    async_session: AsyncSession,
    setup_soil_texture,
):
    user_a = User(
        name="Env Owner",
        email="env_owner@test.com",
        hashed_password=get_password_hash("passworda"),
        role=Role.OFFICER.value,
    )
    async_session.add(user_a)
    await async_session.flush()
    await async_session.refresh(user_a)

    access_token = create_access_token(data={"sub": str(user_a.id), "role": user_a.role}, token_version=user_a.token_version)
    auth_headers = {"Authorization": f"Bearer {access_token}"}

    farm_data = {
        "rainfall_mm": 1000,
        "temperature_celsius": 25.0,
        "elevation_m": 100,
        "ph": 6.5,
        "soil_texture_id": 1,
        "area_ha": 5.0,
        "latitude": 34.0,
        "longitude": -118.0,
        "coastal": False,
        "riparian": True,
        "nitrogen_fixing": True,
        "shade_tolerant": False,
        "bank_stabilising": True,
        "slope": 10.0,
    }

    farm = Farm(**farm_data)
    farm.owners = [user_a]
    async_session.add(farm)
    await async_session.flush()
    await async_session.refresh(farm)

    boundary = FarmBoundary(
        id=farm.id,
        external_id=12345,
        boundary=WKTElement(
            "MULTIPOLYGON (((126.67 -8.56, 126.68 -8.56, 126.68 -8.57, 126.67 -8.56)))",
            srid=4326,
        ),
    )
    async_session.add(boundary)
    await async_session.commit()

    response = await async_client.get(
        f"/profile/{farm.id}",
        headers=auth_headers,
    )

    assert response.status_code == 200


async def test_profile_blocks_non_owner(
    async_client: AsyncClient,
    async_session: AsyncSession,
    setup_soil_texture,
):
    user_a = User(
        name="User A",
        email="usera@test.com",
        hashed_password=get_password_hash("passworda"),
        role=Role.OFFICER.value,
    )
    user_b = User(
        name="User B",
        email="userb@test.com",
        hashed_password=get_password_hash("passwordb"),
        role=Role.OFFICER.value,
    )

    async_session.add_all([user_a, user_b])
    await async_session.flush()
    await async_session.refresh(user_a)
    await async_session.refresh(user_b)

    access_token = create_access_token(data={"sub": str(user_a.id), "role": user_a.role}, token_version=user_a.token_version)
    auth_headers = {"Authorization": f"Bearer {access_token}"}

    farm_data = {
        "rainfall_mm": 1000,
        "temperature_celsius": 25.0,
        "elevation_m": 100,
        "ph": 6.5,
        "soil_texture_id": 1,
        "area_ha": 5.0,
        "latitude": 34.0,
        "longitude": -118.0,
        "coastal": False,
        "riparian": True,
        "nitrogen_fixing": True,
        "shade_tolerant": False,
        "bank_stabilising": True,
        "slope": 10.0,
    }

    farm_b = Farm(**farm_data)
    farm_b.owners = [user_b]
    async_session.add(farm_b)
    await async_session.flush()
    await async_session.refresh(farm_b)

    boundary = FarmBoundary(
        id=farm_b.id,
        external_id=54321,
        boundary=WKTElement(
            "MULTIPOLYGON (((126.67 -8.56, 126.68 -8.56, 126.68 -8.57, 126.67 -8.56)))",
            srid=4326,
        ),
    )
    async_session.add(boundary)
    await async_session.commit()

    response = await async_client.get(
        f"/profile/{farm_b.id}",
        headers=auth_headers,
    )

    # Your service returns None → router returns 404
    assert response.status_code == 404


async def test_officer_cannot_create_farm_blocked(
    async_client: AsyncClient,
    test_officer_user: User,
    officer_auth_headers: dict,
    setup_soil_texture,
):
    """Officer cannot create a farm and receives 403."""
    response = await async_client.post("/farms", json=VALID_FARM_PAYLOAD, headers=officer_auth_headers)

    assert response.status_code == 403


async def test_create_farm_unauthenticated(
    async_client: AsyncClient,
    setup_soil_texture,
):
    """Unauthenticated request to create a farm returns 401."""
    response = await async_client.post("/farms", json=VALID_FARM_PAYLOAD)
    assert response.status_code == 401


async def test_supervisor_can_read_any_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_officer_user: User,
    test_supervisor_user: User,
    supervisor_auth_headers: dict,
    setup_soil_texture,
):
    """Supervisor can read a farm belonging to a different user (no ownership filter applied)."""
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_officer_user]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    response = await async_client.get(f"/farms/{farm.id}", headers=supervisor_auth_headers)

    assert response.status_code == 200
    assert response.json()["id"] == farm.id


async def test_admin_can_read_any_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_officer_user: User,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """Admin can read a farm belonging to a different user (no ownership filter applied)."""
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_officer_user]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    response = await async_client.get(f"/farms/{farm.id}", headers=admin_auth_headers)

    assert response.status_code == 200
    assert response.json()["id"] == farm.id


async def test_read_farm_not_found(
    async_client: AsyncClient,
    officer_auth_headers: dict,
    test_officer_user: User,
):
    """Reading a non-existent farm returns 404."""
    response = await async_client.get("/farms/99999999", headers=officer_auth_headers)
    assert response.status_code == 404


async def test_officer_cannot_create_farm(
    async_client: AsyncClient,
    officer_auth_headers: dict,
    setup_soil_texture,
):
    response = await async_client.post("/farms", json=VALID_FARM_PAYLOAD, headers=officer_auth_headers)

    assert response.status_code == 403


async def test_supervisor_cannot_create_farm(
    async_client: AsyncClient,
    supervisor_auth_headers: dict,
    setup_soil_texture,
):
    response = await async_client.post(
        "/farms",
        json=VALID_FARM_PAYLOAD,
        headers=supervisor_auth_headers,
    )

    assert response.status_code == 403


async def test_admin_can_create_farm_success(
    async_client: AsyncClient,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    response = await async_client.post(
        "/farms",
        json=VALID_FARM_PAYLOAD,
        headers=admin_auth_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert "owners" not in data
    assert data["rainfall_mm"] == VALID_FARM_PAYLOAD["rainfall_mm"]


async def test_admin_can_update_farm_with_empty_agroforestry_ids(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_admin_user]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    response = await async_client.put(
        f"/farms/{farm.id}",
        json={"agroforestry_type_ids": []},
        headers=admin_auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == farm.id
    assert data["agroforestry_type"] == []


async def test_admin_can_update_farm_partially(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
    monkeypatch,
):
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_admin_user]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    update_payload = {
        "area_ha": 8.5,
        "slope": 12.0,
    }

    response = await async_client.put(
        f"/farms/{farm.id}",
        json=update_payload,
        headers=admin_auth_headers,
    )

    assert response.status_code == 200
    data = response.json()

    assert data["id"] == farm.id
    assert float(data["area_ha"]) == 8.5
    assert float(data["slope"]) == 12.0
    assert data["rainfall_mm"] == VALID_FARM_PAYLOAD["rainfall_mm"]


async def test_supervisor_can_update_own_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_supervisor_user: User,
    supervisor_auth_headers: dict,
    setup_soil_texture,
    monkeypatch,
):
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_supervisor_user]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    response = await async_client.put(
        f"/farms/{farm.id}",
        json={"area_ha": 9.0},
        headers=supervisor_auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == farm.id
    assert float(data["area_ha"]) == 9.0


async def test_supervisor_cannot_update_other_users_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_officer_user: User,
    supervisor_auth_headers: dict,
    setup_soil_texture,
    monkeypatch,
):
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_officer_user]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    response = await async_client.put(
        f"/farms/{farm.id}",
        json={"area_ha": 9.0},
        headers=supervisor_auth_headers,
    )

    assert response.status_code == 403


async def test_officer_cannot_update_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    officer_auth_headers: dict,
    setup_soil_texture,
):
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_admin_user]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    response = await async_client.put(
        f"/farms/{farm.id}",
        json={"area_ha": 9.0},
        headers=officer_auth_headers,
    )

    assert response.status_code == 403


async def test_update_farm_not_found(
    async_client: AsyncClient,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    response = await async_client.put(
        "/farms/99999999",
        json={"area_ha": 7.5},
        headers=admin_auth_headers,
    )

    assert response.status_code == 404


async def test_admin_can_delete_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_admin_user]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    response = await async_client.delete(f"/farms/{farm.id}", headers=admin_auth_headers)

    assert response.status_code == 204

    check_response = await async_client.get(f"/farms/{farm.id}", headers=admin_auth_headers)
    assert check_response.status_code == 404


async def test_officer_cannot_delete_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    officer_auth_headers: dict,
    setup_soil_texture,
):
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_admin_user]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    response = await async_client.delete(f"/farms/{farm.id}", headers=officer_auth_headers)

    assert response.status_code == 403


async def test_supervisor_cannot_delete_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    supervisor_auth_headers: dict,
    setup_soil_texture,
):
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_admin_user]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    response = await async_client.delete(
        f"/farms/{farm.id}",
        headers=supervisor_auth_headers,
    )

    assert response.status_code == 403


async def test_delete_farm_not_found(
    async_client: AsyncClient,
    admin_auth_headers: dict,
):
    response = await async_client.delete("/farms/99999999", headers=admin_auth_headers)

    assert response.status_code == 404


async def test_create_farm_rejects_negative_elevation(
    async_client: AsyncClient,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    invalid_payload = {**VALID_FARM_PAYLOAD, "elevation_m": -1}

    response = await async_client.post("/farms", json=invalid_payload, headers=admin_auth_headers)

    assert response.status_code == 422


async def test_create_farm_rejects_negative_area(
    async_client: AsyncClient,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    invalid_payload = {**VALID_FARM_PAYLOAD, "area_ha": -5}

    response = await async_client.post("/farms", json=invalid_payload, headers=admin_auth_headers)

    assert response.status_code == 422


async def test_create_farm_rejects_invalid_latitude(
    async_client: AsyncClient,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    invalid_payload = {**VALID_FARM_PAYLOAD, "latitude": -95}

    response = await async_client.post("/farms", json=invalid_payload, headers=admin_auth_headers)

    assert response.status_code == 422


async def test_get_boundary_returns_geojson(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_officer_user: User,
    officer_auth_headers: dict,
    setup_soil_texture,
):
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_officer_user]
    async_session.add(farm)
    await async_session.flush()
    await async_session.refresh(farm)

    boundary = FarmBoundary(
        id=farm.id,
        external_id=farm.id,
        boundary=WKTElement(
            "MULTIPOLYGON (((126.67 -8.56, 126.68 -8.56, 126.68 -8.57, 126.67 -8.56)))",
            srid=4326,
        ),
    )
    async_session.add(boundary)
    await async_session.commit()

    response = await async_client.get(f"/farms/{farm.id}/boundary", headers=officer_auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data["type"] == "Feature"
    assert data["geometry"]["type"] == "MultiPolygon"
    assert data["properties"]["farm_id"] == farm.id


async def test_get_boundary_not_found(
    async_client: AsyncClient,
    async_session: AsyncSession,
    officer_auth_headers: dict,
):
    response = await async_client.get("/farms/99999/boundary", headers=officer_auth_headers)

    assert response.status_code == 404


async def test_get_boundary_requires_auth(
    async_client: AsyncClient,
):
    response = await async_client.get("/farms/99999/boundary")

    assert response.status_code == 401


async def test_update_farm_rejects_invalid_slope(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_admin_user]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    response = await async_client.put(
        f"/farms/{farm.id}",
        json={"slope": -1},
        headers=admin_auth_headers,
    )

    assert response.status_code == 422


async def test_farm_with_multiple_owners_both_can_access(
    async_client: AsyncClient,
    async_session: AsyncSession,
    setup_soil_texture,
):
    """A farm with two owners is accessible by both owners individually."""
    user_a = User(
        name="Owner A",
        email="ownera@test.com",
        hashed_password=get_password_hash("passworda"),
        role=Role.OFFICER.value,
    )
    user_b = User(
        name="Owner B",
        email="ownerb@test.com",
        hashed_password=get_password_hash("passwordb"),
        role=Role.OFFICER.value,
    )
    async_session.add_all([user_a, user_b])
    await async_session.flush()
    await async_session.refresh(user_a)
    await async_session.refresh(user_b)

    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [user_a, user_b]
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)

    token_a = create_access_token(data={"sub": str(user_a.id), "role": user_a.role}, token_version=user_a.token_version)
    token_b = create_access_token(data={"sub": str(user_b.id), "role": user_b.role}, token_version=user_b.token_version)

    response_a = await async_client.get(f"/farms/{farm.id}", headers={"Authorization": f"Bearer {token_a}"})
    response_b = await async_client.get(f"/farms/{farm.id}", headers={"Authorization": f"Bearer {token_b}"})

    assert response_a.status_code == 200
    assert response_b.status_code == 200

    assert "owners" not in response_a.json()
    assert "owners" not in response_b.json()


# Farm name search tests


async def test_search_officer_sees_only_own_farms(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_officer_user: User,
    officer_auth_headers: dict,
    setup_soil_texture,
):
    """Officer search is scoped to owned farms, another officer's matching farm is excluded."""
    other = User(
        name="Other Officer",
        email="other_officer@test.com",
        hashed_password=get_password_hash("passwordx"),
        role=Role.OFFICER.value,
    )
    async_session.add(other)
    await async_session.flush()
    await async_session.refresh(other)

    own = Farm(**VALID_FARM_PAYLOAD, name="Riverside Own")
    own.owners = [test_officer_user]
    theirs = Farm(**VALID_FARM_PAYLOAD, name="Riverside Other")
    theirs.owners = [other]
    async_session.add_all([own, theirs])
    await async_session.commit()

    response = await async_client.get("/farms/search", params={"name": "Riverside"}, headers=officer_auth_headers)

    assert response.status_code == 200
    names = [f["name"] for f in response.json()]
    assert names == ["Riverside Own"]


async def test_search_supervisor_sees_all_farms(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_officer_user: User,
    test_supervisor_user: User,
    supervisor_auth_headers: dict,
    setup_soil_texture,
):
    """A supervisor searches across all farms, not just their own."""
    farm = Farm(**VALID_FARM_PAYLOAD, name="Supervisor Visible")
    farm.owners = [test_officer_user]
    async_session.add(farm)
    await async_session.commit()

    response = await async_client.get("/farms/search", params={"name": "Supervisor Visible"}, headers=supervisor_auth_headers)

    assert response.status_code == 200
    names = [f["name"] for f in response.json()]
    assert "Supervisor Visible" in names


async def test_search_admin_sees_all_farms(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_officer_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """Admin searches across all farms regardless of ownership."""
    farm = Farm(**VALID_FARM_PAYLOAD, name="Admin Visible")
    farm.owners = [test_officer_user]
    async_session.add(farm)
    await async_session.commit()

    response = await async_client.get("/farms/search", params={"name": "Admin Visible"}, headers=admin_auth_headers)

    assert response.status_code == 200
    names = [f["name"] for f in response.json()]
    assert "Admin Visible" in names


async def test_search_is_case_insensitive(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """A lowercase query matches a mixed-case farm name."""
    farm = Farm(**VALID_FARM_PAYLOAD, name="Riverside")
    farm.owners = [test_admin_user]
    async_session.add(farm)
    await async_session.commit()

    response = await async_client.get("/farms/search", params={"name": "riverside"}, headers=admin_auth_headers)

    assert response.status_code == 200
    assert any(f["name"] == "Riverside" for f in response.json())


async def test_search_partial_match(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """A substring of the name is enough to match."""
    farm = Farm(**VALID_FARM_PAYLOAD, name="Riverside Plantation")
    farm.owners = [test_admin_user]
    async_session.add(farm)
    await async_session.commit()

    response = await async_client.get("/farms/search", params={"name": "plant"}, headers=admin_auth_headers)

    assert response.status_code == 200
    assert any(f["name"] == "Riverside Plantation" for f in response.json())


async def test_search_unauthenticated(async_client: AsyncClient):
    """Unauthenticated search is rejected."""
    response = await async_client.get("/farms/search", params={"name": "anything"})
    assert response.status_code == 401


async def test_search_caps_results_at_ten(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """More than ten matches are capped to the ten closest."""
    farms = [Farm(**VALID_FARM_PAYLOAD, name=f"Cap Farm {i}") for i in range(12)]
    for f in farms:
        f.owners = [test_admin_user]
    async_session.add_all(farms)
    await async_session.commit()

    response = await async_client.get("/farms/search", params={"name": "Cap Farm"}, headers=admin_auth_headers)

    assert response.status_code == 200
    assert len(response.json()) == 10


async def test_search_ranks_closest_match_first(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """An exact-name match ranks above a looser partial match."""
    exact = Farm(**VALID_FARM_PAYLOAD, name="Oak")
    looser = Farm(**VALID_FARM_PAYLOAD, name="Oakwood Plantation Estate")
    exact.owners = [test_admin_user]
    looser.owners = [test_admin_user]
    async_session.add_all([exact, looser])
    await async_session.commit()

    response = await async_client.get("/farms/search", params={"name": "Oak"}, headers=admin_auth_headers)

    assert response.status_code == 200
    data = response.json()
    assert data[0]["name"] == "Oak"


async def test_search_excludes_null_name_farms(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """Farms without a name never surface in search results."""
    farm = Farm(**VALID_FARM_PAYLOAD)
    farm.owners = [test_admin_user]
    async_session.add(farm)
    await async_session.commit()

    response = await async_client.get("/farms/search", params={"name": "anything"}, headers=admin_auth_headers)

    assert response.status_code == 200
    assert response.json() == []


async def test_search_empty_query_rejected(
    async_client: AsyncClient,
    admin_auth_headers: dict,
):
    """An empty search term fails validation (min_length=1)."""
    response = await async_client.get("/farms/search", params={"name": ""}, headers=admin_auth_headers)
    assert response.status_code == 422


# ---- Baseline tree count (#651) ----
# null means "not recorded"; 0 means "recorded as no trees".
# Only Admins can change it, and only through PUT /farms/{id}/baseline-tree-count.


async def _add_farm(async_session: AsyncSession, *owners: User, baseline_tree_count: int | None = None) -> Farm:
    farm = Farm(**VALID_FARM_PAYLOAD, baseline_tree_count=baseline_tree_count)
    farm.owners = list(owners)
    async_session.add(farm)
    await async_session.commit()
    await async_session.refresh(farm)
    return farm


async def test_new_farm_baseline_tree_count_is_not_recorded(
    async_client: AsyncClient,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    response = await async_client.post("/farms", json=VALID_FARM_PAYLOAD, headers=admin_auth_headers)

    assert response.status_code == 201
    assert response.json()["baseline_tree_count"] is None


async def test_farm_create_ignores_baseline_tree_count(
    async_client: AsyncClient,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """The count can only be set through the Admin-only endpoint, not when a farm is created."""
    response = await async_client.post(
        "/farms",
        json={**VALID_FARM_PAYLOAD, "baseline_tree_count": 12},
        headers=admin_auth_headers,
    )

    assert response.status_code == 201
    farm_id = response.json()["id"]
    assert response.json()["baseline_tree_count"] is None

    response = await async_client.get(f"/farms/{farm_id}", headers=admin_auth_headers)
    assert response.json()["baseline_tree_count"] is None


@pytest.mark.parametrize("count", [0, 120])
async def test_admin_can_set_baseline_tree_count(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
    count,
):
    farm = await _add_farm(async_session, test_admin_user)

    response = await async_client.put(
        f"/farms/{farm.id}/baseline-tree-count",
        json={"baseline_tree_count": count},
        headers=admin_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["baseline_tree_count"] == count

    # Reading the farm again shows the saved value
    response = await async_client.get(f"/farms/{farm.id}", headers=admin_auth_headers)
    assert response.json()["baseline_tree_count"] == count


async def _baseline_audit_entries(async_session: AsyncSession) -> list[AuditLog]:
    result = await async_session.execute(select(AuditLog).where(AuditLog.event_type == "baseline_tree_count_update"))
    return list(result.scalars().all())


async def test_baseline_tree_count_change_is_audit_logged_with_ids_only(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    farm = await _add_farm(async_session, test_admin_user, baseline_tree_count=40)

    response = await async_client.put(
        f"/farms/{farm.id}/baseline-tree-count",
        json={"baseline_tree_count": 55},
        headers=admin_auth_headers,
    )

    assert response.status_code == 200
    entries = await _baseline_audit_entries(async_session)
    assert len(entries) == 1
    assert entries[0].user_id == test_admin_user.id
    assert entries[0].details == f"farm_id={farm.id} old=40 new=55"
    # No emails or names in the log
    assert test_admin_user.email not in entries[0].details
    assert test_admin_user.name not in entries[0].details


async def test_admin_can_clear_baseline_tree_count(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    farm = await _add_farm(async_session, test_admin_user, baseline_tree_count=40)

    response = await async_client.put(
        f"/farms/{farm.id}/baseline-tree-count",
        json={"baseline_tree_count": None},
        headers=admin_auth_headers,
    )

    assert response.status_code == 200
    assert response.json()["baseline_tree_count"] is None


@pytest.mark.parametrize("role", ["supervisor", "officer"])
async def test_non_admin_cannot_set_baseline_tree_count(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_supervisor_user: User,
    test_officer_user: User,
    supervisor_auth_headers: dict,
    officer_auth_headers: dict,
    setup_soil_texture,
    role,
):
    headers = {"supervisor": supervisor_auth_headers, "officer": officer_auth_headers}[role]
    # The farm is owned by both users, so the 403 comes from the role, not farm ownership
    farm = await _add_farm(async_session, test_supervisor_user, test_officer_user, baseline_tree_count=40)

    response = await async_client.put(
        f"/farms/{farm.id}/baseline-tree-count",
        json={"baseline_tree_count": 5},
        headers=headers,
    )

    assert response.status_code == 403
    await async_session.refresh(farm)
    assert farm.baseline_tree_count == 40
    assert await _baseline_audit_entries(async_session) == []


@pytest.mark.parametrize("invalid_value", [-1, 12.5, "12", "abc", True, 2_147_483_648])
async def test_baseline_tree_count_rejects_invalid_values(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
    invalid_value,
):
    farm = await _add_farm(async_session, test_admin_user, baseline_tree_count=40)

    response = await async_client.put(
        f"/farms/{farm.id}/baseline-tree-count",
        json={"baseline_tree_count": invalid_value},
        headers=admin_auth_headers,
    )

    assert response.status_code == 422
    await async_session.refresh(farm)
    assert farm.baseline_tree_count == 40


async def test_baseline_tree_count_accepts_the_maximum_value(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    farm = await _add_farm(async_session, test_admin_user, baseline_tree_count=40)

    response = await async_client.put(
        f"/farms/{farm.id}/baseline-tree-count",
        json={"baseline_tree_count": 2_147_483_647},
        headers=admin_auth_headers,
    )

    assert response.status_code == 200
    await async_session.refresh(farm)
    assert farm.baseline_tree_count == 2_147_483_647


async def test_baseline_tree_count_requires_the_field(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """An empty body must not silently clear the count."""
    farm = await _add_farm(async_session, test_admin_user, baseline_tree_count=40)

    response = await async_client.put(
        f"/farms/{farm.id}/baseline-tree-count",
        json={},
        headers=admin_auth_headers,
    )

    assert response.status_code == 422


async def test_baseline_tree_count_missing_farm_returns_404(
    async_client: AsyncClient,
    admin_auth_headers: dict,
):
    response = await async_client.put(
        "/farms/999999/baseline-tree-count",
        json={"baseline_tree_count": 5},
        headers=admin_auth_headers,
    )

    assert response.status_code == 404


async def _assert_general_update_keeps_count(async_client: AsyncClient, farm: Farm, headers: dict):
    response = await async_client.put(
        f"/farms/{farm.id}",
        json={"area_ha": 9.0, "baseline_tree_count": 5},
        headers=headers,
    )

    assert response.status_code == 200
    assert float(response.json()["area_ha"]) == 9.0
    assert response.json()["baseline_tree_count"] == 40


async def test_admin_general_farm_update_does_not_change_baseline_tree_count(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    farm = await _add_farm(async_session, test_admin_user, baseline_tree_count=40)
    await _assert_general_update_keeps_count(async_client, farm, admin_auth_headers)


async def test_supervisor_general_farm_update_does_not_change_baseline_tree_count(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_supervisor_user: User,
    supervisor_auth_headers: dict,
    setup_soil_texture,
):
    farm = await _add_farm(async_session, test_supervisor_user, baseline_tree_count=40)
    await _assert_general_update_keeps_count(async_client, farm, supervisor_auth_headers)


# Planned trees this season (#676)
# --------------------------------


async def _add_farm_with_plan(async_session: AsyncSession, owner: User, planned_tree_count: int | None) -> Farm:
    farm = await _add_farm(async_session, owner)
    farm.planned_tree_count = planned_tree_count
    await async_session.commit()
    await async_session.refresh(farm)
    return farm


async def test_new_farm_planned_tree_count_is_not_recorded(
    async_client: AsyncClient,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    response = await async_client.post("/farms", json=VALID_FARM_PAYLOAD, headers=admin_auth_headers)

    assert response.status_code == 201
    assert response.json()["planned_tree_count"] is None


async def test_farm_create_ignores_planned_tree_count(
    async_client: AsyncClient,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """New farms start as not recorded; the plan is set by editing the farm."""
    response = await async_client.post(
        "/farms",
        json={**VALID_FARM_PAYLOAD, "planned_tree_count": 500},
        headers=admin_auth_headers,
    )

    assert response.status_code == 201
    assert response.json()["planned_tree_count"] is None


@pytest.mark.parametrize("value", [0, 1000, 2_147_483_647])
async def test_admin_can_set_planned_tree_count(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
    value,
):
    farm = await _add_farm_with_plan(async_session, test_admin_user, None)

    response = await async_client.put(f"/farms/{farm.id}", json={"planned_tree_count": value}, headers=admin_auth_headers)

    assert response.status_code == 200
    assert response.json()["planned_tree_count"] == value
    await async_session.refresh(farm)
    assert farm.planned_tree_count == value


async def test_supervisor_can_set_planned_tree_count_on_own_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_supervisor_user: User,
    supervisor_auth_headers: dict,
    setup_soil_texture,
):
    farm = await _add_farm_with_plan(async_session, test_supervisor_user, None)

    response = await async_client.put(f"/farms/{farm.id}", json={"planned_tree_count": 800}, headers=supervisor_auth_headers)

    assert response.status_code == 200
    assert response.json()["planned_tree_count"] == 800


async def test_supervisor_cannot_set_planned_tree_count_on_other_farm(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    supervisor_auth_headers: dict,
    setup_soil_texture,
):
    farm = await _add_farm_with_plan(async_session, test_admin_user, 300)

    response = await async_client.put(f"/farms/{farm.id}", json={"planned_tree_count": 800}, headers=supervisor_auth_headers)

    assert response.status_code == 403
    await async_session.refresh(farm)
    assert farm.planned_tree_count == 300


async def test_officer_cannot_set_planned_tree_count(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_officer_user: User,
    officer_auth_headers: dict,
    setup_soil_texture,
):
    farm = await _add_farm_with_plan(async_session, test_officer_user, 300)

    response = await async_client.put(f"/farms/{farm.id}", json={"planned_tree_count": 800}, headers=officer_auth_headers)

    assert response.status_code == 403
    await async_session.refresh(farm)
    assert farm.planned_tree_count == 300


async def test_null_clears_planned_tree_count(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    farm = await _add_farm_with_plan(async_session, test_admin_user, 300)

    response = await async_client.put(f"/farms/{farm.id}", json={"planned_tree_count": None}, headers=admin_auth_headers)

    assert response.status_code == 200
    assert response.json()["planned_tree_count"] is None
    await async_session.refresh(farm)
    assert farm.planned_tree_count is None


async def test_farm_update_without_planned_tree_count_keeps_it(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    farm = await _add_farm_with_plan(async_session, test_admin_user, 300)

    response = await async_client.put(f"/farms/{farm.id}", json={"area_ha": 9.0}, headers=admin_auth_headers)

    assert response.status_code == 200
    assert response.json()["planned_tree_count"] == 300


@pytest.mark.parametrize("invalid_value", [-1, 12.5, "12", "abc", True, 2_147_483_648])
async def test_planned_tree_count_rejects_invalid_values(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
    invalid_value,
):
    farm = await _add_farm_with_plan(async_session, test_admin_user, 300)

    response = await async_client.put(f"/farms/{farm.id}", json={"planned_tree_count": invalid_value}, headers=admin_auth_headers)

    assert response.status_code == 422
    await async_session.refresh(farm)
    assert farm.planned_tree_count == 300
