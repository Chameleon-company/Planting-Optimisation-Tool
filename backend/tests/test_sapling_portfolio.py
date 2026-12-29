from unittest.mock import AsyncMock, call

import pytest

import src.routers.sapling_estimation as sapling_router
from src.models.farm import Farm
from src.services.farm import list_owned_farm_ids

PORTFOLIO_URL = "/sapling_estimation/portfolio"

PAYLOAD = {
    "spacing_x": 3,
    "spacing_y": 3,
    "max_slope": 15,
}

FARM_DATA = {
    "rainfall_mm": 1500,
    "temperature_celsius": 22,
    "elevation_m": 500,
    "ph": 6.5,
    "soil_texture_id": 1,
    "area_ha": 5.0,
    "latitude": 0.005,
    "longitude": 0.005,
    "coastal": False,
    "riparian": False,
    "nitrogen_fixing": False,
    "shade_tolerant": False,
    "bank_stabilising": False,
    "slope": 10.5,
}


async def _create_owned_farm(db, owner):
    """Create a synthetic farm owned by the specified user."""
    farm = Farm(**FARM_DATA)
    farm.owners = [owner]
    db.add(farm)
    await db.flush()
    return farm.id


@pytest.fixture
def mock_estimation(monkeypatch):
    """Replace expensive GIS calculations with predictable results."""

    async def fake_estimation(db, farm_ids, **kwargs):
        return {
            "status": "success",
            "farm_count": len(farm_ids),
            "results": [
                {
                    "status": "success",
                    "farm_id": farm_id,
                    "aligned_count": 100,
                }
                for farm_id in farm_ids
            ],
        }

    mock = AsyncMock(side_effect=fake_estimation)

    monkeypatch.setattr(
        sapling_router.sapling_estimation_service.SaplingEstimationService,
        "run_estimation",
        mock,
    )

    return mock


@pytest.fixture
def mock_cache_invalidate(monkeypatch):
    mock = AsyncMock()

    monkeypatch.setattr(
        sapling_router.cache,
        "invalidate",
        mock,
    )

    return mock


@pytest.mark.parametrize("farm_count", [1, 3])
async def test_portfolio_calculates_owned_farms(
    async_client,
    async_session,
    test_officer_user,
    officer_auth_headers,
    setup_soil_texture,
    mock_estimation,
    mock_cache_invalidate,
    farm_count,
):
    farm_ids = [await _create_owned_farm(async_session, test_officer_user) for _ in range(farm_count)]

    response = await async_client.post(
        PORTFOLIO_URL,
        json=PAYLOAD,
        headers=officer_auth_headers,
    )

    assert response.status_code == 200, response.text

    body = response.json()

    assert body["status"] == "success"
    assert body["farm_count"] == farm_count
    assert [item["farm_id"] for item in body["results"]] == farm_ids

    mock_estimation.assert_awaited_once()

    assert mock_estimation.call_args.kwargs == {
        "farm_ids": farm_ids,
        "spacing_x": 3.0,
        "spacing_y": 3.0,
        "max_slope": 15.0,
    }

    assert mock_cache_invalidate.await_args_list == [call(f"grid:{farm_id}") for farm_id in farm_ids]


@pytest.mark.parametrize("role", ["officer", "supervisor", "admin"])
async def test_portfolio_only_processes_owned_farms(
    async_client,
    async_session,
    test_officer_user,
    test_supervisor_user,
    test_admin_user,
    officer_auth_headers,
    supervisor_auth_headers,
    admin_auth_headers,
    setup_soil_texture,
    mock_estimation,
    mock_cache_invalidate,
    role,
):
    users = {
        "officer": test_officer_user,
        "supervisor": test_supervisor_user,
        "admin": test_admin_user,
    }

    auth_headers = {
        "officer": officer_auth_headers,
        "supervisor": supervisor_auth_headers,
        "admin": admin_auth_headers,
    }

    owner = users[role]
    headers = auth_headers[role]

    other_role = "admin" if role == "officer" else "officer"
    other_user = users[other_role]

    owned_id = await _create_owned_farm(async_session, owner)
    unowned_id = await _create_owned_farm(async_session, other_user)

    response = await async_client.post(
        PORTFOLIO_URL,
        json=PAYLOAD,
        headers=headers,
    )

    assert response.status_code == 200, response.text

    body = response.json()

    assert body["farm_count"] == 1
    assert [item["farm_id"] for item in body["results"]] == [owned_id]

    mock_estimation.assert_awaited_once()

    processed_ids = mock_estimation.call_args.kwargs["farm_ids"]

    assert processed_ids == [owned_id]
    assert unowned_id not in processed_ids

    mock_cache_invalidate.assert_awaited_once_with(f"grid:{owned_id}")


async def test_list_owned_farm_ids_is_bounded(
    async_session,
    test_officer_user,
    test_admin_user,
    setup_soil_texture,
):
    owned_ids = [await _create_owned_farm(async_session, test_officer_user) for _ in range(4)]

    await _create_owned_farm(async_session, test_admin_user)

    result = await list_owned_farm_ids(
        async_session,
        user_id=test_officer_user.id,
        limit=2,
    )

    assert result == owned_ids[:2]


async def test_portfolio_returns_empty_result(
    async_client,
    async_session,
    test_admin_user,
    officer_auth_headers,
    setup_soil_texture,
    mock_estimation,
    mock_cache_invalidate,
):
    await _create_owned_farm(async_session, test_admin_user)

    response = await async_client.post(
        PORTFOLIO_URL,
        json=PAYLOAD,
        headers=officer_auth_headers,
    )

    assert response.status_code == 200

    assert response.json() == {
        "status": "success",
        "farm_count": 0,
        "results": [],
    }

    mock_estimation.assert_not_awaited()
    mock_cache_invalidate.assert_not_awaited()


async def test_portfolio_accepts_exact_farm_limit(
    async_client,
    async_session,
    test_officer_user,
    officer_auth_headers,
    setup_soil_texture,
    mock_estimation,
    mock_cache_invalidate,
):
    limit = sapling_router.MAX_PORTFOLIO_FARMS

    farm_ids = [await _create_owned_farm(async_session, test_officer_user) for _ in range(limit)]

    response = await async_client.post(
        PORTFOLIO_URL,
        json=PAYLOAD,
        headers=officer_auth_headers,
    )

    assert response.status_code == 200, response.text
    assert response.json()["farm_count"] == limit

    assert mock_estimation.call_args.kwargs["farm_ids"] == farm_ids
    assert mock_cache_invalidate.await_count == limit


async def test_portfolio_rejects_over_farm_limit(
    async_client,
    async_session,
    test_officer_user,
    officer_auth_headers,
    setup_soil_texture,
    mock_estimation,
    mock_cache_invalidate,
):
    limit = sapling_router.MAX_PORTFOLIO_FARMS

    for _ in range(limit + 1):
        await _create_owned_farm(async_session, test_officer_user)

    response = await async_client.post(
        PORTFOLIO_URL,
        json=PAYLOAD,
        headers=officer_auth_headers,
    )

    assert response.status_code == 400

    assert response.json()["detail"] == (f"Portfolio calculation supports a maximum of {limit} farms per request.")

    mock_estimation.assert_not_awaited()
    mock_cache_invalidate.assert_not_awaited()


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Bearer invalid-token"},
    ],
)
async def test_portfolio_requires_valid_authentication(
    async_client,
    mock_estimation,
    mock_cache_invalidate,
    headers,
):
    response = await async_client.post(
        PORTFOLIO_URL,
        json=PAYLOAD,
        headers=headers,
    )

    assert response.status_code == 401

    mock_estimation.assert_not_awaited()
    mock_cache_invalidate.assert_not_awaited()


@pytest.mark.parametrize(
    "invalid_fields",
    [
        {"farm_ids": [1]},
        {"farm_ids": []},
        {"user_id": 1},
        {"spacing_x": 0},
        {"spacing_x": -1},
        {"spacing_y": 0},
        {"spacing_y": -1},
        {"max_slope": -1},
        {"spacing_x": "invalid"},
        {"spacing_x": "Infinity"},
        {"spacing_y": "NaN"},
        {"max_slope": "Infinity"},
    ],
)
async def test_portfolio_rejects_invalid_payload(
    async_client,
    officer_auth_headers,
    mock_estimation,
    mock_cache_invalidate,
    invalid_fields,
):
    response = await async_client.post(
        PORTFOLIO_URL,
        json={**PAYLOAD, **invalid_fields},
        headers=officer_auth_headers,
    )

    assert response.status_code == 422

    mock_estimation.assert_not_awaited()
    mock_cache_invalidate.assert_not_awaited()
