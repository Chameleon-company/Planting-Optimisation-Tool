import pytest
from httpx import AsyncClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from src.models.approval_request import ApprovalRequest
from src.models.audit_log import AuditLog
from src.models.user import User
from src.utils.security import get_password_hash

pytestmark = pytest.mark.asyncio


# Test user creation endpoint
async def test_create_user_by_admin(async_client: AsyncClient, test_admin_user, admin_auth_headers: dict):
    response = await async_client.post(
        "/users/",  # Added trailing slash
        json={
            "email": "admin_created_officer@test.com",
            "name": "Admin Created Officer User",
            "password": "TestPass1!",
            "role": "officer",
        },
        headers=admin_auth_headers,
    )
    assert response.status_code == 201


async def test_create_user_by_admin_is_officer(async_client: AsyncClient, test_admin_user, admin_auth_headers: dict):
    response = await async_client.post(
        "/users/",  # Added trailing slash
        json={
            "email": "can_an_admin_make_an_admin@test.com",
            "name": "Admin Created Officer User",
            "password": "TestPass1!",
            "role": "admin",
        },
        headers=admin_auth_headers,
    )
    assert response.status_code == 201
    data = response.json()
    assert data["role"] == "officer"
    assert data["requested_role"] == "admin"


async def test_create_user_by_supervisor_fails(async_client: AsyncClient, test_supervisor_user, supervisor_auth_headers: dict):
    """Test that supervisors CANNOT create users.

    User creation is restricted to ADMIN only, so that all account creation
    funnels through either an admin or the public registration + admin-approval
    flow.
    """
    response = await async_client.post(
        "/users/",
        json={
            "email": "supervisor_created_officer@test.com",
            "name": "Supervisor Created Officer User",
            "password": "TestPass1!",
            "role": "officer",
        },
        headers=supervisor_auth_headers,
    )
    assert response.status_code == 403


# Test reading user information
async def test_read_users_by_supervisor(async_client: AsyncClient, test_supervisor_user, supervisor_auth_headers: dict):
    response = await async_client.get("/users/", headers=supervisor_auth_headers)  # Added trailing slash
    assert response.status_code == 200


async def test_read_users_by_admin(async_client: AsyncClient, test_admin_user, admin_auth_headers: dict):
    response = await async_client.get("/users/", headers=admin_auth_headers)  # Added trailing slash
    assert response.status_code == 200


async def test_read_users_by_officer_fail(async_client: AsyncClient, test_officer_user, officer_auth_headers: dict):
    response = await async_client.get("/users/", headers=officer_auth_headers)  # Added trailing slash
    assert response.status_code == 403


# Test role hierarchy
async def test_admin_can_access_supervisor_endpoint(async_client: AsyncClient, test_admin_user, admin_auth_headers: dict):
    response = await async_client.get("/users/", headers=admin_auth_headers)  # Added trailing slash
    assert response.status_code == 200


# ============================================================================
# OFFICER ROLE RESTRICTION TESTS
# ============================================================================


async def test_officer_cannot_get_user_by_id(
    async_client: AsyncClient,
    test_officer_user: User,
    test_supervisor_user: User,
    officer_auth_headers: dict,
):
    """Test that officers cannot access GET /users/{user_id} endpoint.

    Verifies that:
    - Officer role cannot view specific user details
    - Returns 403 Forbidden
    """
    response = await async_client.get(f"/users/{test_supervisor_user.id}", headers=officer_auth_headers)
    assert response.status_code == 403


async def test_officer_cannot_update_user(
    async_client: AsyncClient,
    test_officer_user: User,
    test_supervisor_user: User,
    officer_auth_headers: dict,
):
    """Test that officers cannot update users (PUT /users/{user_id}).

    Verifies that:
    - Officer role cannot update user information
    - Returns 403 Forbidden
    - Only ADMIN can update users
    """
    response = await async_client.put(
        f"/users/{test_supervisor_user.id}",
        json={
            "email": "officer_update_attempt@test.com",
            "name": "Officer Update Attempt",
            "password": "newpassword",
            "role": "officer",
        },
        headers=officer_auth_headers,
    )
    assert response.status_code == 403


async def test_officer_cannot_delete_user(
    async_client: AsyncClient,
    test_officer_user: User,
    test_supervisor_user: User,
    officer_auth_headers: dict,
):
    """Test that officers cannot delete users (DELETE /users/{user_id}).

    Verifies that:
    - Officer role cannot delete users
    - Returns 403 Forbidden
    - Only ADMIN can delete users
    """
    response = await async_client.delete(f"/users/{test_supervisor_user.id}", headers=officer_auth_headers)
    assert response.status_code == 403


async def test_officer_can_get_own_user_record(
    async_client: AsyncClient,
    test_officer_user: User,
    officer_auth_headers: dict,
):
    response = await async_client.get(
        f"/users/{test_officer_user.id}",
        headers=officer_auth_headers,
    )

    assert response.status_code == 200
    data = response.json()
    assert data["id"] == test_officer_user.id
    assert data["email"] == test_officer_user.email


# ============================================================================
# SUPERVISOR ROLE RESTRICTION TESTS
# ============================================================================


async def test_supervisor_can_get_user_by_id(
    async_client: AsyncClient,
    test_supervisor_user: User,
    test_officer_user: User,
    supervisor_auth_headers: dict,
):
    """Test that supervisors CAN view specific user details.

    Verifies that:
    - SUPERVISOR role has access to GET /users/{user_id}
    - Returns 200 OK with user data
    """
    response = await async_client.get(f"/users/{test_officer_user.id}", headers=supervisor_auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == test_officer_user.id


async def test_supervisor_cannot_update_user(
    async_client: AsyncClient,
    test_supervisor_user: User,
    test_officer_user: User,
    supervisor_auth_headers: dict,
):
    """Test that supervisors CANNOT update users.

    Verifies that:
    - SUPERVISOR role cannot update user information
    - Returns 403 Forbidden
    - Only ADMIN can update users
    """
    response = await async_client.put(
        f"/users/{test_officer_user.id}",
        json={
            "email": "supervisor_update_attempt@test.com",
            "name": "Supervisor Update Attempt",
            "password": "newpassword",
            "role": "officer",
        },
        headers=supervisor_auth_headers,
    )
    assert response.status_code == 403


async def test_supervisor_cannot_delete_user(
    async_client: AsyncClient,
    test_supervisor_user: User,
    test_officer_user: User,
    supervisor_auth_headers: dict,
):
    """Test that supervisors CANNOT delete users.

    Verifies that:
    - SUPERVISOR role cannot delete users
    - Returns 403 Forbidden
    - Only ADMIN can delete users
    """
    response = await async_client.delete(f"/users/{test_officer_user.id}", headers=supervisor_auth_headers)
    assert response.status_code == 403


# ============================================================================
# ADMIN ROLE FULL ACCESS TESTS
# ============================================================================


async def test_admin_can_get_user_by_id(
    async_client: AsyncClient,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    """Test that admins CAN view specific user details.

    Verifies that:
    - ADMIN role has access to GET /users/{user_id}
    - Returns 200 OK with user data
    """
    response = await async_client.get(f"/users/{test_officer_user.id}", headers=admin_auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == test_officer_user.id


async def test_admin_can_update_user(
    async_client: AsyncClient,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    """Test that admins CAN update another user's name.

    Verifies that:
    - ADMIN role can update user information that is not a credential or a role
    - Returns 200 OK with updated user data
    - The email and role are untouched
    """
    original_email = test_officer_user.email
    response = await async_client.put(
        f"/users/{test_officer_user.id}",
        json={"name": "Updated Officer Name"},
        headers=admin_auth_headers,
    )
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Updated Officer Name"
    assert data["email"] == original_email
    assert data["role"] == "officer"


async def test_admin_cannot_change_another_users_email_or_password(
    async_client: AsyncClient,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    """Email and password can only be changed on your own account."""
    for body in ({"email": "someone_else@test.com"}, {"password": "NewPass123!"}):
        response = await async_client.put(f"/users/{test_officer_user.id}", json=body, headers=admin_auth_headers)
        assert response.status_code == 403
        assert response.json()["detail"]["code"] == "own_credentials_only"


async def test_admin_can_change_their_own_email_and_password(
    async_client: AsyncClient,
    test_admin_user: User,
    admin_auth_headers: dict,
):
    response = await async_client.put(
        f"/users/{test_admin_user.id}",
        json={"email": "updated_admin@test.com", "password": "NewPass123!"},
        headers=admin_auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["email"] == "updated_admin@test.com"


async def test_admin_delete_returns_use_deactivate(
    async_client: AsyncClient,
    test_admin_user: User,
    async_session: AsyncSession,
    admin_auth_headers: dict,
):
    """Users are deactivated, not deleted.

    Verifies that:
    - DELETE returns 410 with the use_deactivate code, even for an admin
    - The user is still in the database
    """
    from src.utils.security import get_password_hash

    user_to_keep = User(
        name="User To Keep",
        email="user_to_keep_test@test.com",
        hashed_password=get_password_hash("password"),
        role="officer",
    )
    async_session.add(user_to_keep)
    await async_session.flush()
    await async_session.refresh(user_to_keep)
    user_id = user_to_keep.id

    response = await async_client.delete(f"/users/{user_id}", headers=admin_auth_headers)
    assert response.status_code == 410
    assert response.json()["detail"]["code"] == "use_deactivate"

    result = await async_session.execute(select(User).where(User.id == user_id))
    assert result.scalar_one_or_none() is not None


# ============================================================================
# DUPLICATE USER VIA /users/ ENDPOINT
# ============================================================================


async def test_create_user_duplicate_email_via_users_endpoint(async_client: AsyncClient, test_admin_user: User, admin_auth_headers: dict):
    """Test that creating a user via /users/ endpoint with duplicate email fails.

    Verifies that:
    - First user creation succeeds
    - Second creation with same email fails with 400
    """
    # Create first user
    response1 = await async_client.post(
        "/users/",
        json={
            "email": "duplicate_via_users_endpoint@test.com",
            "name": "First Users Endpoint User",
            "password": "Password123!",
            "role": "officer",
        },
        headers=admin_auth_headers,
    )
    assert response1.status_code == 201

    # Try to create second user with same email
    response2 = await async_client.post(
        "/users/",
        json={
            "email": "duplicate_via_users_endpoint@test.com",
            "name": "Second Users Endpoint User",
            "password": "Password456!",
            "role": "supervisor",
        },
        headers=admin_auth_headers,
    )
    assert response2.status_code == 400
    assert "already registered" in response2.json()["detail"].lower()


# ============================================================================
# PASSWORD VALIDATION VIA /users/ ENDPOINT
# ============================================================================


async def test_create_user_password_too_short(async_client: AsyncClient, test_admin_user: User, admin_auth_headers: dict):
    """Test that creating user via /users/ fails with short password.

    Verifies password validation is enforced on user creation endpoint.
    """
    response = await async_client.post(
        "/users/",
        json={
            "email": "short_password_via_users@test.com",
            "name": "Short Password Via Users Test",
            "password": "abc",  # Too short
            "role": "officer",
        },
        headers=admin_auth_headers,
    )
    assert response.status_code == 422


async def test_create_user_invalid_role(async_client: AsyncClient, test_admin_user: User, admin_auth_headers: dict):
    response = await async_client.post(
        "/users/",
        json={
            "email": "invalid_role@test.com",
            "name": "Invalid Role User",
            "password": "ValidPass123!",
            "role": "hacker",
        },
        headers=admin_auth_headers,
    )

    assert response.status_code == 422


async def test_create_user_default_role(async_client: AsyncClient, test_admin_user: User, admin_auth_headers: dict):
    response = await async_client.post(
        "/users/",
        json={
            "email": "default_role@test.com",
            "name": "Default Role User",
            "password": "ValidPass123!",
        },
        headers=admin_auth_headers,
    )

    assert response.status_code == 201
    data = response.json()
    assert data["role"] == "officer"


async def test_update_user_invalid_role(
    async_client: AsyncClient,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    response = await async_client.put(
        f"/users/{test_officer_user.id}",
        json={
            "email": "test@test.com",
            "name": "Test",
            "password": "ValidPass123!",
            "role": "invalid_role",
        },
        headers=admin_auth_headers,
    )

    assert response.status_code == 422


async def _add_admin(async_session: AsyncSession, email: str, *, is_approved: bool = True, is_verified: bool = True, is_active: bool = True) -> User:
    admin = User(
        name="Other Admin",
        email=email,
        hashed_password=get_password_hash("Password1!"),
        role="admin",
        is_verified=is_verified,
        is_approved=is_approved,
        is_active=is_active,
    )
    async_session.add(admin)
    await async_session.flush()
    return admin


async def _only_active_admin(async_session: AsyncSession, keep: User) -> None:
    """The test database may already hold other admins, so make `keep` the only active one."""
    await async_session.execute(update(User).where(User.role == "admin", User.id != keep.id).values(is_active=False))
    await async_session.flush()


async def test_role_change_with_two_admins_creates_a_request(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    await _add_admin(async_session, "second_admin_guard@test.com")

    response = await async_client.put(
        f"/users/{test_officer_user.id}",
        json={"role": "supervisor"},
        headers=admin_auth_headers,
    )
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "pending"
    assert body["action"] == "change_role"
    assert body["target_role"] == "supervisor"
    assert body["is_bypass"] is False

    # the role has not changed yet, and a request is waiting
    await async_session.refresh(test_officer_user)
    assert test_officer_user.role == "officer"
    result = await async_session.execute(select(ApprovalRequest).where(ApprovalRequest.target_user_id == test_officer_user.id))
    assert result.scalar_one().status == "pending"


async def test_last_admin_cannot_demote_themselves(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
):
    await _only_active_admin(async_session, test_admin_user)

    response = await async_client.put(
        f"/users/{test_admin_user.id}",
        json={"role": "officer"},
        headers=admin_auth_headers,
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "last_admin"

    await async_session.refresh(test_admin_user)
    assert test_admin_user.role == "admin"


async def test_last_admin_cannot_be_deactivated(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
):
    await _only_active_admin(async_session, test_admin_user)

    response = await async_client.post(f"/users/{test_admin_user.id}/deactivate", headers=admin_auth_headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "last_admin"

    await async_session.refresh(test_admin_user)
    assert test_admin_user.is_active is True


async def test_deactivated_admin_does_not_count_as_active(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
):
    # a second admin exists but is deactivated, so test_admin_user is still the last active admin
    await _add_admin(async_session, "inactive_admin_guard@test.com", is_active=False)
    await _only_active_admin(async_session, test_admin_user)

    response = await async_client.post(f"/users/{test_admin_user.id}/deactivate", headers=admin_auth_headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "last_admin"


async def test_unapproved_admin_does_not_count_as_active(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
):
    await _add_admin(async_session, "unapproved_admin_guard@test.com", is_approved=False)
    await _only_active_admin(async_session, test_admin_user)

    response = await async_client.post(f"/users/{test_admin_user.id}/deactivate", headers=admin_auth_headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "last_admin"


async def test_unverified_admin_does_not_count_as_active(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    admin_auth_headers: dict,
):
    await _add_admin(async_session, "unverified_admin_guard@test.com", is_verified=False)
    await _only_active_admin(async_session, test_admin_user)

    response = await async_client.post(f"/users/{test_admin_user.id}/deactivate", headers=admin_auth_headers)
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "last_admin"


async def test_sole_admin_role_change_is_audit_logged_as_bypass(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    test_officer_user: User,
    admin_auth_headers: dict,
):
    # make this admin the only active one so the change is a bypass
    await _only_active_admin(async_session, test_admin_user)

    response = await async_client.put(
        f"/users/{test_officer_user.id}",
        json={"role": "supervisor"},
        headers=admin_auth_headers,
    )
    assert response.status_code == 200
    assert response.json()["role"] == "supervisor"

    result = await async_session.execute(select(AuditLog).where(AuditLog.event_type == "role_change"))
    log = result.scalars().first()
    assert log is not None
    assert "bypass=true" in log.details
    assert "@" not in log.details
    assert test_officer_user.email not in log.details
