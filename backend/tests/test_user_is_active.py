"""Tests for the user is_active flag (deactivated accounts)."""

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from src.models.audit_log import AuditLog
from src.models.user import User

pytestmark = pytest.mark.asyncio


async def test_deactivation_increments_token_version(async_session: AsyncSession, test_admin_user: User):
    """Deactivating a user revokes their tokens; reactivating does not bring them back."""
    assert test_admin_user.token_version == 0

    test_admin_user.is_active = False
    await async_session.flush()
    await async_session.refresh(test_admin_user)
    assert test_admin_user.token_version == 1

    test_admin_user.is_active = True
    await async_session.flush()
    await async_session.refresh(test_admin_user)
    assert test_admin_user.token_version == 1


async def test_new_users_default_to_active(test_admin_user: User):
    assert test_admin_user.is_active is True


async def test_active_user_can_log_in(async_client: AsyncClient, test_admin_user: User):
    response = await async_client.post(
        "/auth/token",
        data={"username": "admin@test.com", "password": "adminpassword"},
    )
    assert response.status_code == 200
    assert "access_token" in response.json()


async def test_inactive_user_cannot_log_in(async_client: AsyncClient, async_session: AsyncSession, test_admin_user: User):
    test_admin_user.is_active = False
    await async_session.flush()

    response = await async_client.post(
        "/auth/token",
        data={"username": "admin@test.com", "password": "adminpassword"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "Your account has been deactivated."
    # Verify failed login generates a sanitized audit log
    audit_result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.user_id == test_admin_user.id,
            AuditLog.event_type == "login_failed",
        )
    )
    audit_log = audit_result.scalar_one_or_none()

    assert audit_log is not None
    assert audit_log.details == "outcome=failure reason=account_deactivated"


async def test_inactive_user_with_wrong_password_gets_generic_401(async_client: AsyncClient, async_session: AsyncSession, test_admin_user: User):
    """The deactivated status is only revealed after the password is verified."""
    test_admin_user.is_active = False
    await async_session.flush()

    response = await async_client.post(
        "/auth/token",
        data={"username": "admin@test.com", "password": "not-the-password"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"

    # Verify failed login generates a sanitized audit log
    audit_result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.user_id == test_admin_user.id,
            AuditLog.event_type == "login_failed",
        )
    )
    audit_log = audit_result.scalar_one_or_none()

    assert audit_log is not None
    assert audit_log.details == "outcome=failure reason=invalid_credentials"


async def test_existing_token_stops_working_after_deactivation(async_client: AsyncClient, async_session: AsyncSession, test_admin_user: User, admin_auth_headers: dict):
    before = await async_client.get("/auth/users/me", headers=admin_auth_headers)
    assert before.status_code == 200

    test_admin_user.is_active = False
    await async_session.flush()

    after = await async_client.get("/auth/users/me", headers=admin_auth_headers)
    assert after.status_code == 401


async def test_reactivated_user_old_token_remains_revoked(async_client: AsyncClient, async_session: AsyncSession, test_admin_user: User, admin_auth_headers: dict):
    test_admin_user.is_active = False
    await async_session.flush()
    assert (await async_client.get("/auth/users/me", headers=admin_auth_headers)).status_code == 401

    test_admin_user.is_active = True
    await async_session.flush()
    assert (await async_client.get("/auth/users/me", headers=admin_auth_headers)).status_code == 401


async def test_users_me_exposes_is_active(async_client: AsyncClient, admin_auth_headers: dict):
    response = await async_client.get("/auth/users/me", headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.json()["is_active"] is True
