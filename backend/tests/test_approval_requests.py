import pytest
from httpx import AsyncClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.approval_request import ApprovalRequest
from src.models.audit_log import AuditLog
from src.models.user import User
from src.schemas.constants import ApprovalAction, ApprovalStatus
from src.utils.security import get_password_hash

pytestmark = pytest.mark.asyncio


@pytest.fixture
async def second_admin(async_session: AsyncSession) -> User:
    user = User(
        name="Second Admin",
        email="second_admin_requests@test.com",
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


async def _login(client: AsyncClient, email: str, password: str) -> dict:
    response = await client.post("/auth/token", data={"username": email, "password": password})
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


async def _only_active_admins(session: AsyncSession, *admins: User) -> None:
    """Deactivates every other admin, because the test database may already hold some."""
    await session.execute(update(User).where(User.role == "admin", User.id.not_in([a.id for a in admins])).values(is_active=False))
    await session.flush()


async def _add_request(
    session: AsyncSession,
    *,
    target: User,
    requested_by: User,
    action: ApprovalAction = ApprovalAction.CHANGE_ROLE,
    target_role: str | None = "supervisor",
    status: ApprovalStatus = ApprovalStatus.PENDING,
) -> ApprovalRequest:
    request = ApprovalRequest(
        action=action.value,
        target_user_id=target.id,
        target_role=target_role,
        requested_by_id=requested_by.id,
        status=status.value,
    )
    session.add(request)
    await session.flush()
    await session.refresh(request)
    return request


async def _audit_entries(session: AsyncSession, event_type: str, user_id: int) -> list[AuditLog]:
    result = await session.execute(select(AuditLog).where(AuditLog.event_type == event_type, AuditLog.user_id == user_id))
    return list(result.scalars().all())


# READING


async def test_officer_cannot_read_requests(async_client: AsyncClient, test_officer_user: User, officer_auth_headers: dict):
    assert (await async_client.get("/approval-requests", headers=officer_auth_headers)).status_code == 403
    assert (await async_client.get("/approval-requests/1", headers=officer_auth_headers)).status_code == 403


async def test_list_requests_and_filter_by_status(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    withdrawn = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user, status=ApprovalStatus.WITHDRAWN)
    pending = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)

    response = await async_client.get("/approval-requests", headers=admin_auth_headers)
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()]
    assert pending.id in ids and withdrawn.id in ids
    assert ids.index(pending.id) < ids.index(withdrawn.id)  # newest first

    response = await async_client.get("/approval-requests?status=pending", headers=admin_auth_headers)
    assert response.status_code == 200
    ids = [item["id"] for item in response.json()]
    assert pending.id in ids
    assert withdrawn.id not in ids
    assert all(item["status"] == "pending" for item in response.json())


async def test_request_shows_emails_but_never_names(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)

    response = await async_client.get(f"/approval-requests/{request.id}", headers=admin_auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["target_email"] == test_officer_user.email
    assert data["requested_by_email"] == test_admin_user.email
    assert data["action"] == "change_role"
    assert data["target_role"] == "supervisor"
    assert data["status"] == "pending"
    assert data["decided_by_id"] is None
    assert data["is_bypass"] is False
    assert test_officer_user.name not in str(data)
    assert test_admin_user.name not in str(data)


async def test_read_unknown_request_returns_not_found(async_client: AsyncClient, test_admin_user: User, admin_auth_headers: dict):
    response = await async_client.get("/approval-requests/99999999", headers=admin_auth_headers)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "not_found"


# APPROVING


async def test_second_admin_approves_a_role_change(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    second_admin: User,
):
    await _only_active_admins(async_session, test_admin_user, second_admin)
    request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user, target_role="supervisor")
    headers = await _login(async_client, second_admin.email, "Password1!")

    response = await async_client.post(f"/approval-requests/{request.id}/approve", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "approved"
    assert data["decided_by_id"] == second_admin.id
    assert data["decided_at"] is not None

    await async_session.refresh(test_officer_user)
    assert test_officer_user.role == "supervisor"

    for event_type in ("approval_approved", "role_change"):
        entries = await _audit_entries(async_session, event_type, second_admin.id)
        assert len(entries) == 1
        assert "@" not in entries[0].details
    assert "old_role=officer new_role=supervisor" in (await _audit_entries(async_session, "role_change", second_admin.id))[0].details


async def test_approving_an_approve_user_request_approves_the_registration(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
):
    await _only_active_admins(async_session, test_admin_user, second_admin)
    applicant = User(
        name="Applicant",
        email="applicant_requests@test.com",
        hashed_password=get_password_hash("Password1!"),
        role="officer",
        requested_role="supervisor",
        is_verified=True,
        is_approved=False,
    )
    async_session.add(applicant)
    await async_session.flush()
    request = await _add_request(async_session, target=applicant, requested_by=test_admin_user, action=ApprovalAction.APPROVE_USER, target_role="supervisor")
    headers = await _login(async_client, second_admin.email, "Password1!")

    response = await async_client.post(f"/approval-requests/{request.id}/approve", headers=headers)
    assert response.status_code == 200

    await async_session.refresh(applicant)
    assert applicant.is_approved is True
    assert applicant.role == "supervisor"
    assert len(await _audit_entries(async_session, "user_approve", second_admin.id)) == 1


async def test_approving_a_deactivate_request_deactivates_the_user(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    second_admin: User,
):
    await _only_active_admins(async_session, test_admin_user, second_admin)
    request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user, action=ApprovalAction.DEACTIVATE_USER, target_role=None)
    headers = await _login(async_client, second_admin.email, "Password1!")

    response = await async_client.post(f"/approval-requests/{request.id}/approve", headers=headers)
    assert response.status_code == 200

    await async_session.refresh(test_officer_user)
    assert test_officer_user.is_active is False
    assert len(await _audit_entries(async_session, "user_deactivate", second_admin.id)) == 1


async def test_requester_cannot_approve_their_own_request(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    second_admin: User,
    admin_auth_headers: dict,
):
    await _only_active_admins(async_session, test_admin_user, second_admin)
    request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)

    response = await async_client.post(f"/approval-requests/{request.id}/approve", headers=admin_auth_headers)
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "own_request"

    await async_session.refresh(request)
    await async_session.refresh(test_officer_user)
    assert request.status == "pending"
    assert test_officer_user.role == "officer"


async def test_approving_twice_returns_already_decided(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    second_admin: User,
):
    await _only_active_admins(async_session, test_admin_user, second_admin)
    request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)
    headers = await _login(async_client, second_admin.email, "Password1!")

    assert (await async_client.post(f"/approval-requests/{request.id}/approve", headers=headers)).status_code == 200

    response = await async_client.post(f"/approval-requests/{request.id}/approve", headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "already_decided"
    assert len(await _audit_entries(async_session, "approval_approved", second_admin.id)) == 1


async def test_approving_when_the_target_already_has_the_role_returns_target_changed(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    second_admin: User,
):
    await _only_active_admins(async_session, test_admin_user, second_admin)
    request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user, target_role="officer")
    headers = await _login(async_client, second_admin.email, "Password1!")

    response = await async_client.post(f"/approval-requests/{request.id}/approve", headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "target_changed"

    await async_session.refresh(request)
    assert request.status == "pending"


async def test_approving_does_not_run_a_bypass_when_only_one_active_admin_is_left(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    second_admin: User,
):
    request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user, target_role="supervisor")
    headers = await _login(async_client, second_admin.email, "Password1!")
    # the requester is deactivated after asking, so the approver is now the only active admin and the rules would call for a bypass
    await _only_active_admins(async_session, second_admin)

    response = await async_client.post(f"/approval-requests/{request.id}/approve", headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "target_changed"

    await async_session.refresh(request)
    await async_session.refresh(test_officer_user)
    assert request.status == "pending"
    assert test_officer_user.role == "officer"
    assert await _audit_entries(async_session, "approval_approved", second_admin.id) == []


async def test_approving_cannot_deactivate_the_last_active_admin(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    second_admin: User,
):
    request = await _add_request(async_session, target=second_admin, requested_by=test_admin_user, action=ApprovalAction.DEACTIVATE_USER, target_role=None)
    headers = await _login(async_client, second_admin.email, "Password1!")
    # the requester is deactivated after asking, so the target is now the only active admin
    await _only_active_admins(async_session, second_admin)

    response = await async_client.post(f"/approval-requests/{request.id}/approve", headers=headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "last_admin"

    await async_session.refresh(request)
    await async_session.refresh(second_admin)
    assert request.status == "pending"
    assert second_admin.is_active is True


async def test_approving_unknown_request_returns_not_found(async_client: AsyncClient, test_admin_user: User, admin_auth_headers: dict):
    response = await async_client.post("/approval-requests/99999999/approve", headers=admin_auth_headers)
    assert response.status_code == 404
    assert response.json()["detail"]["code"] == "not_found"


# REJECTING AND WITHDRAWING


async def test_other_admin_rejects_a_request_without_running_it(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    second_admin: User,
):
    await _only_active_admins(async_session, test_admin_user, second_admin)
    request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)
    headers = await _login(async_client, second_admin.email, "Password1!")

    response = await async_client.post(f"/approval-requests/{request.id}/reject", headers=headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "rejected"
    assert data["decided_by_id"] == second_admin.id

    await async_session.refresh(test_officer_user)
    assert test_officer_user.role == "officer"
    assert len(await _audit_entries(async_session, "approval_rejected", second_admin.id)) == 1


async def test_requester_rejecting_their_own_request_withdraws_it(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)

    response = await async_client.post(f"/approval-requests/{request.id}/reject", headers=admin_auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "withdrawn"
    assert data["decided_by_id"] is None
    assert data["decided_at"] is not None
    assert len(await _audit_entries(async_session, "approval_withdrawn", test_admin_user.id)) == 1

    # a withdrawn request no longer blocks a new one for the same user
    await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)


async def test_rejecting_a_decided_request_returns_already_decided(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    second_admin: User,
    admin_auth_headers: dict,
):
    await _only_active_admins(async_session, test_admin_user, second_admin)
    request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)
    headers = await _login(async_client, second_admin.email, "Password1!")
    assert (await async_client.post(f"/approval-requests/{request.id}/approve", headers=headers)).status_code == 200

    response = await async_client.post(f"/approval-requests/{request.id}/reject", headers=admin_auth_headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "already_decided"


async def test_officer_cannot_approve_or_reject(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    officer_auth_headers: dict,
):
    request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)

    assert (await async_client.post(f"/approval-requests/{request.id}/approve", headers=officer_auth_headers)).status_code == 403
    assert (await async_client.post(f"/approval-requests/{request.id}/reject", headers=officer_auth_headers)).status_code == 403
