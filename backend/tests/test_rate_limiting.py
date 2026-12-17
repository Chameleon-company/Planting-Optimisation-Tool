import uuid

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from src.dependencies import limiter
from src.models.farm import Farm
from src.models.user import User

pytestmark = pytest.mark.asyncio

# TODO: Currently sapling_estimation and environmental_profile don't run fast enough
# to hit the rate limit of 10/min, once they're refactored and running faster they can have tests too.


async def test_slowapi_limiter_on_register(async_client: AsyncClient, admin_auth_headers: dict):
    """
    Testing rate limiting on register endpoint (10/min).
    Verifies that:
    - The first response returns 200
    - The last response returns 429
    - Indicating that the rate limit has been hit and the user has been restricted.
    """
    limiter.reset()
    response = await async_client.post(
        "/auth/register",
        json={
            "email": f"rate_limiting_auth_{uuid.uuid4().hex}@test.com",
            "name": f"Rate limiting Test User {uuid.uuid4().hex}",
            "password": "RatesAreL1m1t3d!",
            "role": "officer",
        },
    )
    print(response.json())
    assert response.status_code == 200
    for i in range(0, 11):
        response = await async_client.post(
            "/auth/register",
            json={
                "email": f"rate_limiting_auth_{uuid.uuid4().hex}@test.com",
                "name": f"Rate limiting Test User {uuid.uuid4().hex}",
                "password": "RatesAreL1m1t3d!",
                "role": "officer",
            },
        )
        print(f"{i}: {response.status_code}")
    assert response.status_code == 429


async def test_slowapi_limiter_on_recommendations(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
    setup_soil_texture,
):
    """
    Testing rate limiting on recommendations endpoint.
    Verifies that:
    - The first response returns 200
    - The last response returns 429
    - Indicating that the rate limit has been hit and the user has been restricted.
    """
    farm = Farm(
        rainfall_mm=1500,
        temperature_celsius=22,
        elevation_m=500,
        ph=6.5,
        soil_texture_id=1,
        area_ha=5.0,
        latitude=-8.5,
        longitude=126.5,
        coastal=False,
        riparian=False,
        nitrogen_fixing=False,
        shade_tolerant=False,
        bank_stabilising=False,
        slope=10.5,
    )
    farm.owners = [test_admin_user]
    async_session.add(farm)
    await async_session.flush()
    await async_session.refresh(farm)

    limiter.reset()
    response = await async_client.get(f"/recommendations/{farm.id}", headers=admin_auth_headers)
    assert response.status_code == 200
    for i in range(0, 11):
        response = await async_client.get(f"/recommendations/{farm.id}", headers=admin_auth_headers)
    assert response.status_code == 429


async def test_failed_logins_on_one_account_do_not_block_another(
    async_client: AsyncClient,
    test_officer_user: User,
    test_supervisor_user: User,
):
    """
    Repeated failed logins on one account lock only that account.
    Verifies that:
    - After 5 failed attempts the next attempt for that account returns 429
    - A different account can still log in from the same client
    """
    limiter.reset()

    # use up the per account allowance with wrong passwords
    for _ in range(5):
        response = await async_client.post(
            "/auth/token",
            data={"username": "officer@test.com", "password": "wrongpassword"},
        )
        assert response.status_code == 401

    # the targeted account is now limited even with the right password
    response = await async_client.post(
        "/auth/token",
        data={"username": "officer@test.com", "password": "officerpassword"},
    )
    assert response.status_code == 429

    # another account from the same client still gets in
    response = await async_client.post(
        "/auth/token",
        data={"username": "supervisor@test.com", "password": "supervisorpassword"},
    )
    assert response.status_code == 200
    assert "access_token" in response.json()


async def test_repeated_successful_logins_are_not_limited(
    async_client: AsyncClient,
    test_officer_user: User,
):
    """
    Successful logins do not count towards the per account limit.
    Verifies that:
    - A user can log in more times than the failed attempt allowance without being blocked
    """
    limiter.reset()

    # more than the 5 failed attempt allowance but all successful
    for _ in range(7):
        response = await async_client.post(
            "/auth/token",
            data={"username": "officer@test.com", "password": "officerpassword"},
        )
        assert response.status_code == 200


async def test_failed_logins_on_one_account_do_not_block_another(
    async_client: AsyncClient,
    test_officer_user: User,
    test_supervisor_user: User,
):
    """
    Repeated failed logins on one account lock only that account.
    Verifies that:
    - After 5 failed attempts the next attempt for that account returns 429
    - A different account can still log in from the same client
    """
    limiter.reset()

    # use up the per account allowance with wrong passwords
    for _ in range(5):
        response = await async_client.post(
            "/auth/token",
            data={"username": "officer@test.com", "password": "wrongpassword"},
        )
        assert response.status_code == 401

    # the targeted account is now limited even with the right password
    response = await async_client.post(
        "/auth/token",
        data={"username": "officer@test.com", "password": "officerpassword"},
    )
    assert response.status_code == 429

    # another account from the same client still gets in
    response = await async_client.post(
        "/auth/token",
        data={"username": "supervisor@test.com", "password": "supervisorpassword"},
    )
    assert response.status_code == 200
    assert "access_token" in response.json()


async def test_repeated_successful_logins_are_not_limited(
    async_client: AsyncClient,
    test_officer_user: User,
):
    """
    Successful logins do not count towards the per account limit.
    Verifies that:
    - A user can log in more times than the failed attempt allowance without being blocked
    """
    limiter.reset()

    # more than the 5 failed attempt allowance but all successful
    for _ in range(7):
        response = await async_client.post(
            "/auth/token",
            data={"username": "officer@test.com", "password": "officerpassword"},
        )
        assert response.status_code == 200
