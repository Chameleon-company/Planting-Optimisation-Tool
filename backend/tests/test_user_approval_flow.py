"""Tests for the creation side of two-admin approval (#606).

Covers approve, role change and deactivate becoming requests when two or more admins are active,
the immediate bypass when there is only one, and the guards around them.
"""

import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.approval_request import ApprovalRequest
from src.models.audit_log import AuditLog
from src.models.user import User
from src.schemas.constants import ApprovalAction, Role
from src.services import approval_requests as approval_service
from src.services import user as user_service
from src.utils.security import get_password_hash

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def second_admin(async_session: AsyncSession) -> User:
    user = User(
        name="Second Admin",
        email="second_admin_flow@test.com",
        hashed_password=get_password_hash("Password1!"),
        role="admin",
        is_verified=True,
        is_approved=True,
        is_active=True,
    )
    async_session.add(user)
    await async_session.flush()
    await async_session.refresh(user)
    return user


@pytest.fixture
async def pending_registration(async_session: AsyncSession) -> User:
    user = User(
        name="New Registration",
        email="pending_registration_flow@test.com",
        hashed_password=get_password_hash("Password1!"),
        role="officer",
        is_verified=True,
        is_approved=False,
    )
    async_session.add(user)
    await async_session.flush()
    await async_session.refresh(user)
    return user


async def _login(client: AsyncClient, email: str, password: str) -> dict:
    response = await client.post("/auth/token", data={"username": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _only_active_admins(session: AsyncSession, *admins: User) -> None:
    """Deactivates every other admin, because the test database may already hold some."""
    await session.execute(update(User).where(User.role == "admin", User.id.not_in([a.id for a in admins])).values(is_active=False))
    await session.flush()


async def _requests_for(session: AsyncSession, target: User) -> list[ApprovalRequest]:
    result = await session.execute(select(ApprovalRequest).where(ApprovalRequest.target_user_id == target.id).order_by(ApprovalRequest.id))
    return list(result.scalars().all())


async def _audit_events(session: AsyncSession, user_id: int) -> dict[str, list[str]]:
    result = await session.execute(select(AuditLog).where(AuditLog.user_id == user_id).order_by(AuditLog.id))
    events: dict[str, list[str]] = {}
    for entry in result.scalars().all():
        events.setdefault(entry.event_type, []).append(entry.details)
    return events


# APPROVING A REGISTRATION


async def test_approving_as_officer_is_immediate(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    pending_registration: User,
    admin_auth_headers: dict,
):
    response = await async_client.post(f"/users/{pending_registration.id}/approve", json={"role": "officer"}, headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.json()["is_approved"] is True
    assert response.json()["role"] == "officer"
    assert await _requests_for(async_session, pending_registration) == []
    # the audit entry records user IDs only, never email addresses
    events = await _audit_events(async_session, test_admin_user.id)
    assert events["user_approve"] == [f"target_user_id={pending_registration.id} role=officer bypass=false"]


async def test_approving_as_supervisor_with_two_admins_creates_a_request(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    pending_registration: User,
    admin_auth_headers: dict,
):
    response = await async_client.post(f"/users/{pending_registration.id}/approve", json={"role": "supervisor"}, headers=admin_auth_headers)
    assert response.status_code == 202
    body = response.json()
    assert body["action"] == "approve_user"
    assert body["status"] == "pending"
    assert body["target_role"] == "supervisor"
    assert body["requested_by_id"] == test_admin_user.id

    # nothing has been approved yet
    await async_session.refresh(pending_registration)
    assert pending_registration.is_approved is False
    assert pending_registration.role == "officer"


async def test_approving_as_admin_with_one_active_admin_is_a_bypass(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    pending_registration: User,
    admin_auth_headers: dict,
):
    await _only_active_admins(async_session, test_admin_user)

    response = await async_client.post(f"/users/{pending_registration.id}/approve", json={"role": "admin"}, headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.json()["role"] == "admin"
    assert response.json()["is_approved"] is True

    [request] = await _requests_for(async_session, pending_registration)
    assert request.status == "approved"
    assert request.is_bypass is True
    assert request.decided_by_id == test_admin_user.id

    events = await _audit_events(async_session, test_admin_user.id)
    assert any("bypass=true" in details for details in events["user_approve"])
    assert "approval_bypass" in events


async def test_approving_an_already_approved_user_is_unchanged(
    async_client: AsyncClient,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    response = await async_client.post(f"/users/{test_officer_user.id}/approve", json={"role": "supervisor"}, headers=admin_auth_headers)
    assert response.status_code == 400
    assert response.json()["detail"] == "User is already approved"


# ONE PENDING REQUEST PER USER


async def test_second_request_for_the_same_user_is_refused(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    first = await async_client.put(f"/users/{test_officer_user.id}", json={"role": "supervisor"}, headers=admin_auth_headers)
    assert first.status_code == 202

    again = await async_client.put(f"/users/{test_officer_user.id}", json={"role": "admin"}, headers=admin_auth_headers)
    assert again.status_code == 409
    assert again.json()["detail"]["code"] == "request_pending"

    deactivate = await async_client.post(f"/users/{test_officer_user.id}/deactivate", headers=admin_auth_headers)
    assert deactivate.status_code == 409
    assert deactivate.json()["detail"]["code"] == "request_pending"

    assert len(await _requests_for(async_session, test_officer_user)) == 1


async def test_approving_as_officer_is_refused_while_a_request_is_pending(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    pending_registration: User,
    admin_auth_headers: dict,
):
    first = await async_client.post(f"/users/{pending_registration.id}/approve", json={"role": "supervisor"}, headers=admin_auth_headers)
    assert first.status_code == 202

    response = await async_client.post(f"/users/{pending_registration.id}/approve", json={"role": "officer"}, headers=admin_auth_headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "request_pending"

    await async_session.refresh(pending_registration)
    assert pending_registration.is_approved is False


async def test_rejecting_a_registration_with_a_pending_request_is_refused(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    pending_registration: User,
    admin_auth_headers: dict,
):
    await async_client.post(f"/users/{pending_registration.id}/approve", json={"role": "supervisor"}, headers=admin_auth_headers)

    response = await async_client.post(f"/users/{pending_registration.id}/reject", headers=admin_auth_headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "request_pending"
    assert (await async_session.execute(select(User).where(User.id == pending_registration.id))).scalar_one_or_none() is not None


async def test_rejecting_a_registration_without_a_request_still_works(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    pending_registration: User,
    admin_auth_headers: dict,
):
    user_id = pending_registration.id
    response = await async_client.post(f"/users/{user_id}/reject", headers=admin_auth_headers)
    assert response.status_code == 204
    assert (await async_session.execute(select(User).where(User.id == user_id))).scalar_one_or_none() is None


# CHANGING A ROLE


async def test_role_change_must_be_the_only_field(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    response = await async_client.put(f"/users/{test_officer_user.id}", json={"role": "supervisor", "name": "Renamed"}, headers=admin_auth_headers)
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "role_change_separate"
    assert await _requests_for(async_session, test_officer_user) == []


async def test_sending_the_current_role_with_a_name_is_just_a_name_change(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    response = await async_client.put(f"/users/{test_officer_user.id}", json={"role": "officer", "name": "Renamed"}, headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.json()["name"] == "Renamed"
    assert await _requests_for(async_session, test_officer_user) == []


async def test_role_change_is_refused_when_no_active_admin_exists(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    # the caller is an admin who has not been verified, so nobody counts as an active admin
    await async_session.execute(update(User).where(User.role == "admin").values(is_verified=False))
    await async_session.flush()

    response = await async_client.put(f"/users/{test_officer_user.id}", json={"role": "supervisor"}, headers=admin_auth_headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "last_admin"
    assert await _requests_for(async_session, test_officer_user) == []


# DEACTIVATING


async def test_deactivating_with_two_admins_creates_a_request(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    response = await async_client.post(f"/users/{test_officer_user.id}/deactivate", headers=admin_auth_headers)
    assert response.status_code == 202
    assert response.json()["action"] == "deactivate_user"
    assert response.json()["status"] == "pending"

    await async_session.refresh(test_officer_user)
    assert test_officer_user.is_active is True


async def test_deactivating_with_one_active_admin_is_a_bypass(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    await _only_active_admins(async_session, test_admin_user)

    response = await async_client.post(f"/users/{test_officer_user.id}/deactivate", headers=admin_auth_headers)
    assert response.status_code == 200
    assert response.json()["is_active"] is False

    [request] = await _requests_for(async_session, test_officer_user)
    assert request.is_bypass is True and request.status == "approved"
    events = await _audit_events(async_session, test_admin_user.id)
    assert any("bypass=true" in details for details in events["user_deactivate"])


async def test_deactivating_an_inactive_user_is_refused(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    test_officer_user.is_active = False
    await async_session.flush()

    response = await async_client.post(f"/users/{test_officer_user.id}/deactivate", headers=admin_auth_headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "target_changed"


async def test_deactivating_an_unknown_user_returns_not_found(async_client: AsyncClient, test_admin_user: User, admin_auth_headers: dict):
    response = await async_client.post("/users/99999999/deactivate", headers=admin_auth_headers)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "not_found"


async def test_officer_and_supervisor_cannot_deactivate(
    async_client: AsyncClient,
    test_officer_user: User,
    test_supervisor_user: User,
    officer_auth_headers: dict,
    supervisor_auth_headers: dict,
):
    assert (await async_client.post(f"/users/{test_officer_user.id}/deactivate", headers=officer_auth_headers)).status_code == 403
    assert (await async_client.post(f"/users/{test_officer_user.id}/deactivate", headers=supervisor_auth_headers)).status_code == 403


# THE WHOLE JOURNEY


async def test_request_then_second_admin_approves_it(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    created = await async_client.put(f"/users/{test_officer_user.id}", json={"role": "supervisor"}, headers=admin_auth_headers)
    assert created.status_code == 202
    request_id = created.json()["id"]

    # the requester cannot approve their own request
    own = await async_client.post(f"/approval-requests/{request_id}/approve", headers=admin_auth_headers)
    assert own.status_code == 403
    assert own.json()["detail"]["code"] == "own_request"

    second_headers = await _login(async_client, second_admin.email, "Password1!")
    approved = await async_client.post(f"/approval-requests/{request_id}/approve", headers=second_headers)
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"
    assert approved.json()["decided_by_id"] == second_admin.id

    await async_session.refresh(test_officer_user)
    assert test_officer_user.role == "supervisor"

    # the audit trail records who asked and who approved, by id only
    requester_events = await _audit_events(async_session, test_admin_user.id)
    approver_events = await _audit_events(async_session, second_admin.id)
    assert "approval_requested" in requester_events
    assert "approval_approved" in approver_events
    assert "role_change" in approver_events
    for details in [d for events in (requester_events, approver_events) for entries in events.values() for d in entries]:
        assert "@" not in details


async def test_requester_can_withdraw_and_then_ask_again(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    created = await async_client.post(f"/users/{test_officer_user.id}/deactivate", headers=admin_auth_headers)
    assert created.status_code == 202

    withdrawn = await async_client.post(f"/approval-requests/{created.json()['id']}/reject", headers=admin_auth_headers)
    assert withdrawn.status_code == 200
    assert withdrawn.json()["status"] == "withdrawn"

    await async_session.refresh(test_officer_user)
    assert test_officer_user.is_active is True

    # a decided request no longer blocks a new one
    again = await async_client.put(f"/users/{test_officer_user.id}", json={"role": "supervisor"}, headers=admin_auth_headers)
    assert again.status_code == 202


# DELETE IS GONE


async def test_delete_returns_use_deactivate_for_admins_and_stays_forbidden_for_others(
    async_client: AsyncClient,
    test_admin_user: User,
    test_officer_user: User,
    test_supervisor_user: User,
    admin_auth_headers: dict,
    officer_auth_headers: dict,
    supervisor_auth_headers: dict,
):
    admin_response = await async_client.delete(f"/users/{test_officer_user.id}", headers=admin_auth_headers)
    assert admin_response.status_code == 410
    assert admin_response.json()["detail"]["code"] == "use_deactivate"

    assert (await async_client.delete(f"/users/{test_supervisor_user.id}", headers=officer_auth_headers)).status_code == 403
    assert (await async_client.delete(f"/users/{test_officer_user.id}", headers=supervisor_auth_headers)).status_code == 403


# THE ADMIN LOCK


async def test_lock_active_admins_counts_only_active_admins(async_session: AsyncSession, test_admin_user: User):
    await _only_active_admins(async_session, test_admin_user)
    assert await user_service.lock_active_admins(async_session) == 1

    for flags in ({"is_approved": False}, {"is_verified": False}, {"is_active": False}):
        other = User(
            name="Not Counted",
            email=f"not_counted_{next(iter(flags))}@test.com",
            hashed_password=get_password_hash("Password1!"),
            role="admin",
            **{"is_verified": True, "is_approved": True, "is_active": True, **flags},
        )
        async_session.add(other)
    await async_session.flush()
    assert await user_service.lock_active_admins(async_session) == 1
    assert await user_service.count_active_admins(async_session) == 1


# STATE LOADED BEFORE THE LOCK (the checks must be repeated once the lock is held)
async def _change_in_database_only(session: AsyncSession, user: User, **values) -> None:
    """Changes a user's row without updating the copy already loaded, as another transaction would."""
    await session.execute(update(User).where(User.id == user.id).values(**values).execution_options(synchronize_session=False))


async def test_submit_is_refused_when_the_actor_is_no_longer_an_active_admin(
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    test_officer_user: User,
):
    await _change_in_database_only(async_session, test_admin_user, is_active=False)
    with pytest.raises(approval_service.ApprovalError) as error:
        await approval_service.submit_action(async_session, ApprovalAction.CHANGE_ROLE, test_officer_user, test_admin_user, Role.SUPERVISOR)
    assert error.value.status_code == 403
    assert error.value.code == "forbidden"
    assert await _requests_for(async_session, test_officer_user) == []


async def test_submit_is_refused_when_the_target_changed_after_it_was_loaded(
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    test_officer_user: User,
):
    await _change_in_database_only(async_session, test_officer_user, role="supervisor")
    with pytest.raises(approval_service.ApprovalError) as error:
        await approval_service.submit_action(async_session, ApprovalAction.CHANGE_ROLE, test_officer_user, test_admin_user, Role.SUPERVISOR)
    assert error.value.code == "target_changed"
    assert await _requests_for(async_session, test_officer_user) == []


async def test_approving_is_refused_when_the_approver_is_no_longer_an_active_admin(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    created = await async_client.put(f"/users/{test_officer_user.id}", json={"role": "supervisor"}, headers=admin_auth_headers)
    assert created.status_code == 202
    await _change_in_database_only(async_session, second_admin, is_active=False)
    with pytest.raises(approval_service.ApprovalError) as error:
        await approval_service.approve_request(async_session, created.json()["id"], second_admin)
    assert error.value.code == "forbidden"
    await async_session.refresh(test_officer_user)
    assert test_officer_user.role == "officer"
