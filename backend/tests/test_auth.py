from datetime import datetime, timedelta, timezone

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from src.models.audit_log import AuditLog
from src.models.auth_token import AuthToken
from src.models.user import User
from src.routers.auth import generic_email_response
from src.services.authentication import create_auth_token, hash_token
from src.utils.security import get_password_hash, verify_password

pytestmark = pytest.mark.asyncio


@pytest.fixture
def mock_send_email(monkeypatch: pytest.MonkeyPatch):
    # stop registration tests from sending real emails
    async def fake_send_email(*args, **kwargs):
        return None

    monkeypatch.setattr("src.routers.auth.send_email", fake_send_email)


async def test_register_user(async_client: AsyncClient, async_session: AsyncSession):
    """Test user registration via /auth/register endpoint.

    Verifies that:
    - A new user can be created through the registration endpoint
    - The response includes user data without the password
    - The user is persisted in the database
    """
    response = await async_client.post(
        "/auth/register",
        json={
            "email": "registration_test_user@test.com",
            "name": "Registration Test User",
            "password": "Password1!",
            "role": "officer",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "User registered. Verification email sent."

    # Verify the user was actually created in the database
    result = await async_session.execute(select(User).filter(User.email == "registration_test_user@test.com"))
    db_user = result.scalar_one_or_none()
    assert db_user is not None
    assert db_user.name == "Registration Test User"
    assert db_user.email == "registration_test_user@test.com"
    assert db_user.is_verified is False

    # Verify that registration generates an audit log
    audit_result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.user_id == db_user.id,
            AuditLog.event_type == "user_register",
        )
    )
    audit_log = audit_result.scalar_one_or_none()

    assert audit_log is not None
    assert audit_log.details == "outcome=success"
    assert db_user.email not in audit_log.details


async def test_login_for_access_token(
    async_client: AsyncClient,
    test_admin_user: User,
    async_session: AsyncSession,
):
    """Test successful login via /auth/token endpoint.

    Verifies that:
    - Valid credentials return a JWT access token
    - Token type is "bearer"
    - Response follows OAuth2 token format
    """
    response = await async_client.post(
        "/auth/token",
        data={"username": "admin@test.com", "password": "adminpassword"},
    )
    assert response.status_code == 200
    data = response.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    # Verify successful login generates an audit log
    result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.user_id == test_admin_user.id,
            AuditLog.event_type == "login",
        )
    )
    audit_log = result.scalar_one_or_none()

    assert audit_log is not None
    assert audit_log.details == "outcome=success"


async def test_login_wrong_password(
    async_client: AsyncClient,
    test_admin_user: User,
    async_session: AsyncSession,
):
    """Test login failure with incorrect password.

    Verifies that authentication fails (401 Unauthorized) when
    the email is correct but the password is wrong.
    """
    response = await async_client.post(
        "/auth/token",
        data={"username": "admin@test.com", "password": "wrongpassword"},
    )
    assert response.status_code == 401
    # Verify failed login generates an audit log
    result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.user_id == test_admin_user.id,
            AuditLog.event_type == "login_failed",
        )
    )
    audit_log = result.scalar_one_or_none()

    assert audit_log is not None
    assert audit_log.details == "outcome=failure reason=invalid_credentials"


async def test_login_wrong_username(
    async_client: AsyncClient,
    test_admin_user: User,
    async_session: AsyncSession,
    caplog: pytest.LogCaptureFixture,
):
    """Test login failure with non-existent user."""
    result = await async_session.execute(select(AuditLog))
    audit_count_before = len(result.scalars().all())

    with caplog.at_level("WARNING", logger="src.routers.auth"):
        response = await async_client.post(
            "/auth/token",
            data={
                "username": "wronguser@test.com",
                "password": "adminpassword",
            },
        )

    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"

    audit_messages = [record.getMessage() for record in caplog.records if record.name == "src.routers.auth"]

    assert audit_messages == ["event_type=login_failed outcome=failure reason=unknown_account"]

    result = await async_session.execute(select(AuditLog))
    audit_count_after = len(result.scalars().all())

    assert audit_count_after == audit_count_before


async def test_login_unverified_correct_password_returns_403(
    async_client: AsyncClient,
    async_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    sent_emails = []

    async def mock_send_email(
        recipient: str | None = None,
        subject: str = "",
        body: str | None = None,
        html_body: str | None = None,
        to_email: str | None = None,
        **kwargs,
    ):
        sent_emails.append(
            {
                "to_email": recipient or to_email,
                "subject": subject,
                "body": body or "",
                "html_body": html_body or "",
            }
        )

    monkeypatch.setattr(
        "src.routers.auth.send_email",
        mock_send_email,
    )

    response = await async_client.post(
        "/auth/register",
        json={
            "email": "unverified_login_test@test.com",
            "name": "Unverified Login Test",
            "password": "Password1!",
            "role": "officer",
        },
    )

    assert response.status_code == 200

    # Clear the registration email so the login resend is easier to assert.
    sent_emails.clear()

    login_response = await async_client.post(
        "/auth/token",
        data={
            "username": "unverified_login_test@test.com",
            "password": "Password1!",
        },
    )

    assert login_response.status_code == 403
    assert login_response.json()["detail"] == ("Email not verified. A new verification email has been sent.")

    email_body = sent_emails[0]["body"] + sent_emails[0]["html_body"]

    assert len(sent_emails) == 1
    assert sent_emails[0]["to_email"] == "unverified_login_test@test.com"
    assert "verify" in sent_emails[0]["subject"].lower()
    assert "/verify-email?token=" in email_body

    result = await async_session.execute(select(User).where(User.email == "unverified_login_test@test.com"))
    user = result.scalar_one()

    token_result = await async_session.execute(
        select(AuthToken).where(
            AuthToken.user_id == user.id,
            AuthToken.token_type == "email_verification",
            AuthToken.used_at.is_(None),
        )
    )
    tokens = token_result.scalars().all()

    assert len(tokens) == 1
    # Verify failed login generates a sanitized audit log
    audit_result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.user_id == user.id,
            AuditLog.event_type == "login_failed",
        )
    )
    audit_log = audit_result.scalar_one_or_none()

    assert audit_log is not None
    assert audit_log.details == "outcome=failure reason=email_not_verified"


async def test_login_unverified_wrong_password_returns_401(
    async_client: AsyncClient,
    async_session: AsyncSession,
):
    """Test that login with wrong credentials on an unverified account returns 401.

    Verifies that:
    - Wrong password returns 401 regardless of verification status
    - The unverified error (403) is not leaked when the password is incorrect
    """
    registration_response = await async_client.post(
        "/auth/register",
        json={
            "email": "unverified_wrong@test.com",
            "name": "Unverified Wrong Password",
            "password": "Password1!",
            "role": "officer",
        },
    )
    assert registration_response.status_code == 200

    response = await async_client.post(
        "/auth/token",
        data={"username": "unverified_wrong@test.com", "password": "wrongpassword"},
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect username or password"

    result = await async_session.execute(select(User).where(User.email == "unverified_wrong@test.com"))
    user = result.scalar_one()

    # Verify failed login generates a sanitized audit log
    audit_result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.user_id == user.id,
            AuditLog.event_type == "login_failed",
        )
    )
    audit_log = audit_result.scalar_one_or_none()

    assert audit_log is not None
    assert audit_log.details == "outcome=failure reason=invalid_credentials"


async def test_get_current_user(async_client: AsyncClient, admin_auth_headers: dict):
    """Test retrieving current user information via /auth/users/me.

    Verifies that:
    - An authenticated user can retrieve their own information
    - The correct user data is returned based on the JWT token
    - Password is not included in the response
    """
    response = await async_client.get("/auth/users/me", headers=admin_auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["email"] == "admin@test.com"
    assert "password" not in data  # Password should never be returned


async def test_login_pending_approval_generates_audit_log(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
):
    """Test that login pending approval generates a sanitized audit log."""
    test_admin_user.is_verified = True
    test_admin_user.is_approved = False
    test_admin_user.is_active = True
    await async_session.commit()

    response = await async_client.post(
        "/auth/token",
        data={
            "username": "admin@test.com",
            "password": "adminpassword",
        },
    )

    assert response.status_code == 403
    assert response.json()["detail"] == "Your account is awaiting admin approval."

    audit_result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.user_id == test_admin_user.id,
            AuditLog.event_type == "login_failed",
        )
    )
    audit_log = audit_result.scalar_one_or_none()

    assert audit_log is not None
    assert audit_log.details == "outcome=failure reason=pending_approval"


# ============================================================================
# DUPLICATE USER TESTS
# ============================================================================


async def test_register_duplicate_email_fails(async_client: AsyncClient, async_session: AsyncSession):
    """Test that registering a user with an existing email fails.

    Verifies that:
    - First registration succeeds
    - Second registration with same email fails with 400
    - Error message indicates email is already registered
    """
    # First registration - should succeed
    response1 = await async_client.post(
        "/auth/register",
        json={
            "email": "duplicate_test_user@test.com",
            "name": "Duplicate Test First User",
            "password": "Password1!",
            "role": "officer",
        },
    )
    assert response1.status_code == 200

    # Second registration with same email - should fail
    response2 = await async_client.post(
        "/auth/register",
        json={
            "email": "duplicate_test_user@test.com",
            "name": "Duplicate Test Second User",
            "password": "Password2!",
            "role": "officer",
        },
    )
    assert response2.status_code == 400
    assert "already registered" in response2.json()["detail"].lower()


async def test_register_duplicate_name_succeeds(async_client: AsyncClient):
    """Test that two users can register with the same name.

    Verifies that:
    - Name is not a unique identifier — email is
    - Duplicate names are permitted as long as emails differ
    """
    response1 = await async_client.post(
        "/auth/register",
        json={
            "email": "same_name_first@test.com",
            "name": "John Smith",
            "password": "Password1!",
            "role": "officer",
        },
    )
    assert response1.status_code == 200

    response2 = await async_client.post(
        "/auth/register",
        json={
            "email": "same_name_second@test.com",
            "name": "John Smith",
            "password": "Password1!",
            "role": "officer",
        },
    )
    assert response2.status_code == 200


async def test_register_email_is_normalized_to_lowercase(async_client: AsyncClient):
    response = await async_client.post(
        "/auth/register",
        json={
            "email": "CaseTest@Gmail.com",
            "name": "Email Test One",
            "password": "Password1!",
            "role": "officer",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "User registered. Verification email sent."


async def test_register_duplicate_email_different_case_fails(async_client: AsyncClient):
    first_response = await async_client.post(
        "/auth/register",
        json={
            "email": "CaseTestDup@Gmail.com",
            "name": "Duplicate Email First User",
            "password": "Password1!",
            "role": "officer",
        },
    )
    assert first_response.status_code == 200

    second_response = await async_client.post(
        "/auth/register",
        json={
            "email": "casetestdup@gmail.com",
            "name": "Duplicate Email Second User",
            "password": "Password2!",
            "role": "officer",
        },
    )
    assert second_response.status_code == 400
    assert "already registered" in second_response.json()["detail"].lower()


async def test_register_unique_email_still_succeeds(async_client: AsyncClient):
    response = await async_client.post(
        "/auth/register",
        json={
            "email": "differentcasecheck@gmail.com",
            "name": "Email Test Four",
            "password": "Password1!",
            "role": "officer",
        },
    )

    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "User registered. Verification email sent."


# ============================================================================
# PASSWORD VALIDATION TESTS
# ============================================================================


async def test_register_password_too_short(async_client: AsyncClient):
    """Test that registration fails with password shorter than 8 characters.

    Verifies that:
    - Password must be at least 8 characters
    - Returns 422 validation error
    """
    response = await async_client.post(
        "/auth/register",
        json={
            "email": "short_password_test@test.com",
            "name": "Short Password Test User",
            "password": "pass",  # Only 4 characters
            "role": "officer",
        },
    )
    assert response.status_code == 422
    errors = response.json()["errors"]
    assert any("password" in error["field"] for error in errors)


async def test_register_password_minimum_length(async_client: AsyncClient):
    """Test that password with exactly 8 characters is accepted.

    Verifies that:
    - Minimum password length of 8 characters is enforced
    - Registration succeeds with valid 8-character password
    """
    response = await async_client.post(
        "/auth/register",
        json={
            "email": "min_password_test@test.com",
            "name": "Minimum Password Test User",
            "password": "Password1!",  # Exactly 8 characters
            "role": "officer",
        },
    )
    assert response.status_code == 200
    data = response.json()
    assert data["message"] == "User registered. Verification email sent."


# ============================================================================
# AUTHENTICATION FAILURE TESTS
# ============================================================================


async def test_access_protected_endpoint_without_token(async_client: AsyncClient):
    """Test that accessing protected endpoint without token fails.

    Verifies that:
    - Protected endpoints require authentication
    - Returns 401 Unauthorized without valid token
    """
    response = await async_client.get("/users/")
    assert response.status_code == 401


async def test_access_protected_endpoint_with_invalid_token(async_client: AsyncClient):
    """Test that accessing protected endpoint with invalid token fails.

    Verifies that:
    - Invalid JWT tokens are rejected
    - Returns 401 Unauthorized
    """
    headers = {"Authorization": "Bearer invalid_token_here"}
    response = await async_client.get("/users/", headers=headers)
    assert response.status_code == 401


# ============================================================================
# EMAIL VERIFICATION + PASSWORD RESET TESTS
# ============================================================================


async def test_verify_email_success(async_client: AsyncClient, async_session: AsyncSession):
    """Test successful email verification.

    Verifies that:
    - A valid verification token can verify the user
    - The user is marked as verified in the database
    - The verification token is marked as used
    """
    response = await async_client.post(
        "/auth/register",
        json={
            "email": "verify_me@test.com",
            "name": "Verify Me",
            "password": "Password1!",
            "role": "officer",
        },
    )
    assert response.status_code == 200

    result = await async_session.execute(select(User).filter(User.email == "verify_me@test.com"))
    user = result.scalar_one()
    assert user.is_verified is False

    raw_token = await create_auth_token(
        async_session,
        user_id=user.id,
        token_type="email_verification",
    )

    response = await async_client.post(
        "/auth/verify-email",
        json={"token": raw_token},
    )
    assert response.status_code == 200

    result = await async_session.execute(select(User).filter(User.id == user.id))
    verified_user = result.scalar_one()
    assert verified_user.is_verified is True

    result = await async_session.execute(
        select(AuthToken).filter(
            AuthToken.user_id == user.id,
            AuthToken.token_type == "email_verification",
            AuthToken.token_hash == hash_token(raw_token),
        )
    )
    token_obj = result.scalar_one()
    assert token_obj.used_at is not None
    # Verify email verification generates an audit log
    audit_result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.user_id == user.id,
            AuditLog.event_type == "email_verified",
        )
    )
    audit_log = audit_result.scalar_one_or_none()

    assert audit_log is not None
    assert audit_log.details == "outcome=success"
    assert user.email not in audit_log.details


async def test_verify_email_invalid_token_fails(async_client: AsyncClient):
    """Test that email verification fails for an invalid token."""
    response = await async_client.post(
        "/auth/verify-email",
        json={"token": "invalid-token"},
    )
    assert response.status_code == 400
    assert "invalid" in response.json()["detail"].lower()


async def test_forgot_password_email_is_normalized(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
):
    """Test forgot-password accepts normalized email input."""
    response = await async_client.post(
        "/auth/forgot-password",
        json={"email": "  ADMIN@Test.com  "},
    )
    assert response.status_code == 200
    # Verify password reset request generates an audit log
    result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.user_id == test_admin_user.id,
            AuditLog.event_type == "password_reset_requested",
        )
    )
    audit_log = result.scalar_one_or_none()

    assert audit_log is not None
    assert audit_log.details == "outcome=success"


async def test_validate_reset_password_token_success(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
):
    """Test that a valid reset token is accepted before form submission."""
    raw_token = await create_auth_token(
        async_session,
        user_id=test_admin_user.id,
        token_type="password_reset",
    )

    response = await async_client.get(
        "/auth/reset-password/validate",
        params={"token": raw_token},
    )

    assert response.status_code == 200
    assert response.json()["message"] == "Reset token is valid"


async def test_validate_reset_password_token_invalid_fails(async_client: AsyncClient):
    """Test that an invalid reset token is rejected on page load."""
    response = await async_client.get(
        "/auth/reset-password/validate",
        params={"token": "invalid-reset-token"},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid or expired token"


async def test_validate_reset_password_token_expired_fails(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
):
    """Test that an expired reset token is rejected on page load."""
    raw_token = "expired-reset-token-check"

    expired_token = AuthToken(
        user_id=test_admin_user.id,
        token_hash=hash_token(raw_token),
        token_type="password_reset",
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
    )
    async_session.add(expired_token)
    await async_session.commit()

    response = await async_client.get(
        "/auth/reset-password/validate",
        params={"token": raw_token},
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "Invalid or expired token"


async def test_reset_password_success_and_token_single_use(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
):
    """Test successful password reset and single-use token behavior.

    Verifies that:
    - A valid reset token updates the user's password
    - The reset token is marked as used
    - The same token cannot be reused
    """
    raw_token = await create_auth_token(
        async_session,
        user_id=test_admin_user.id,
        token_type="password_reset",
    )

    response = await async_client.post(
        "/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": "NewPassword1!",
        },
    )
    assert response.status_code == 200

    result = await async_session.execute(select(User).filter(User.id == test_admin_user.id))
    updated_user = result.scalar_one()
    assert verify_password("NewPassword1!", updated_user.hashed_password)

    result = await async_session.execute(
        select(AuthToken).filter(
            AuthToken.user_id == test_admin_user.id,
            AuthToken.token_type == "password_reset",
        )
    )
    token_obj = result.scalar_one()
    assert token_obj.used_at is not None

    # Verify password reset completion generates an audit log
    audit_result = await async_session.execute(
        select(AuditLog).where(
            AuditLog.user_id == test_admin_user.id,
            AuditLog.event_type == "password_reset_completed",
        )
    )
    audit_log = audit_result.scalar_one_or_none()

    assert audit_log is not None
    assert audit_log.details == "outcome=success"

    reuse_response = await async_client.post(
        "/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": "AnotherPass1!",
        },
    )
    assert reuse_response.status_code == 400
    assert "invalid" in reuse_response.json()["detail"].lower()


async def test_reset_password_rejects_same_current_password(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
):
    """Test that reset-password rejects the user's current password."""
    current_password = "SamePass1!"
    test_admin_user.hashed_password = get_password_hash(current_password)
    async_session.add(test_admin_user)
    await async_session.commit()

    raw_token = await create_auth_token(
        async_session,
        user_id=test_admin_user.id,
        token_type="password_reset",
    )

    response = await async_client.post(
        "/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": current_password,
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "New password must be different from the current password"


async def test_reset_password_expired_token_fails(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
):
    """Test that reset-password fails for an expired token."""
    raw_token = "expired-reset-token"

    expired_token = AuthToken(
        user_id=test_admin_user.id,
        token_hash=hash_token(raw_token),
        token_type="password_reset",
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
    )
    async_session.add(expired_token)
    await async_session.commit()

    response = await async_client.post(
        "/auth/reset-password",
        json={
            "token": raw_token,
            "new_password": "ExpiredPass1!",
        },
    )
    assert response.status_code == 400
    assert "expired" in response.json()["detail"].lower() or "invalid" in response.json()["detail"].lower()


async def test_resend_verification_email_user_not_found(
    async_client: AsyncClient,
):
    response = await async_client.post(
        "/auth/resend-verification",
        json={"email": "missing@test.com"},
    )

    assert response.status_code == 200
    assert response.json() == generic_email_response()


async def test_resend_verification_email_already_verified(
    async_client: AsyncClient,
    async_session: AsyncSession,
    mock_send_email,
):
    response = await async_client.post(
        "/auth/register",
        json={
            "email": "verified@test.com",
            "name": "Verified User",
            "password": "Password1!",
            "role": "officer",
        },
    )

    assert response.status_code == 200

    result = await async_session.execute(select(User).where(User.email == "verified@test.com"))
    user = result.scalar_one()
    user.is_verified = True
    await async_session.commit()

    resend_response = await async_client.post(
        "/auth/resend-verification",
        json={"email": "verified@test.com"},
    )

    assert resend_response.status_code == 200
    assert resend_response.json() == generic_email_response()


async def test_resend_verification_email_success(
    async_client: AsyncClient,
    async_session: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
):
    sent_emails = []

    async def mock_send_email(
        recipient: str,
        subject: str,
        body: str | None = None,
        html_body: str | None = None,
        **kwargs,
    ):
        sent_emails.append(
            {
                "recipient": recipient,
                "subject": subject,
                "body": body or "",
                "html_body": html_body or "",
            }
        )

    monkeypatch.setattr(
        "src.routers.auth.send_email",
        mock_send_email,
    )

    response = await async_client.post(
        "/auth/register",
        json={
            "email": "resend@test.com",
            "name": "Resend User",
            "password": "Password1!",
            "role": "officer",
        },
    )

    assert response.status_code == 200

    sent_emails.clear()

    resend_response = await async_client.post(
        "/auth/resend-verification",
        json={"email": "resend@test.com"},
    )

    assert resend_response.status_code == 200
    assert resend_response.json() == generic_email_response()

    assert len(sent_emails) == 1
    assert sent_emails[0]["recipient"] == "resend@test.com"

    result = await async_session.execute(select(User).where(User.email == "resend@test.com"))
    user = result.scalar_one()

    token_result = await async_session.execute(
        select(AuthToken).where(
            AuthToken.user_id == user.id,
            AuthToken.token_type == "email_verification",
            AuthToken.used_at.is_(None),
        )
    )

    tokens = token_result.scalars().all()

    assert len(tokens) == 1


async def test_resend_verification_same_response_for_every_account_state(
    async_client: AsyncClient,
    async_session: AsyncSession,
    mock_send_email,
):
    # set up one verified and one unverified account
    for email in ("state_verified@example.com", "state_unverified@example.com"):
        r = await async_client.post(
            "/auth/register",
            json={"email": email, "name": "State Test", "password": "Password1!", "role": "officer"},
        )
        assert r.status_code == 200

    result = await async_session.execute(select(User).where(User.email == "state_verified@example.com"))
    verified_user = result.scalar_one()
    verified_user.is_verified = True
    await async_session.flush()

    responses = []
    for email in ("state_unknown@example.com", "state_verified@example.com", "state_unverified@example.com"):
        resp = await async_client.post("/auth/resend-verification", json={"email": email})
        responses.append((resp.status_code, resp.json()))

    # unknown verified and unverified must all look exactly the same
    assert responses[0] == responses[1] == responses[2]
    assert responses[0] == (200, generic_email_response())


@pytest.mark.parametrize("submitted_role", ["officer", "supervisor", "admin"])
async def test_register_always_creates_officer(async_client: AsyncClient, async_session: AsyncSession, submitted_role: str, mock_send_email):
    r = await async_client.post(
        "/auth/register",
        json={
            "email": f"role_{submitted_role}@example.com",
            "name": f"{submitted_role} role test",
            "password": "Password1!",
            "role": submitted_role,
        },
    )
    assert r.status_code == 200
    # Verify the user was actually created in the database
    result = await async_session.execute(select(User).filter(User.email == f"role_{submitted_role}@example.com"))
    db_user = result.scalar_one_or_none()
    assert db_user is not None
    assert db_user.role == "officer"
    assert db_user.requested_role == submitted_role
    assert db_user.is_approved is False


async def test_register_as_admin_cannot_login_until_approved(async_client: AsyncClient, async_session: AsyncSession, mock_send_email):
    r = await async_client.post(
        "/auth/register",
        json={
            "email": "pending_admin@example.com",
            "name": "Can I login without approval",
            "password": "Password1!",
            "role": "admin",
        },
    )
    assert r.status_code == 200
    result = await async_session.execute(select(User).filter(User.email == "pending_admin@example.com"))
    db_user = result.scalar_one_or_none()
    assert db_user is not None
    db_user.is_verified = True
    await async_session.flush()
    login = await async_client.post(
        "/auth/token",
        data={"username": "pending_admin@example.com", "password": "Password1!"},
    )
    assert login.status_code == 403
    assert "approval" in login.json()["detail"]


async def test_verified_and_approved_user_cant_access_admin_resources(async_client: AsyncClient, async_session: AsyncSession, mock_send_email):
    r = await async_client.post(
        "/auth/register",
        json={
            "email": "requested_admin@example.com",
            "name": "can I access admin resources",
            "password": "Password1!",
            "role": "admin",
        },
    )
    assert r.status_code == 200
    result = await async_session.execute(select(User).filter(User.email == "requested_admin@example.com"))
    db_user = result.scalar_one_or_none()
    assert db_user is not None
    assert db_user.role == "officer"
    assert db_user.requested_role == "admin"
    db_user.is_verified = True
    db_user.is_approved = True
    await async_session.flush()
    login = await async_client.post(
        "/auth/token",
        data={"username": "requested_admin@example.com", "password": "Password1!"},
    )
    assert login.status_code == 200
    token = login.json()["access_token"]
    response = await async_client.get("/users/pending", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 403


async def test_logout_invalidates_token(async_client: AsyncClient, async_session: AsyncSession, test_admin_user: User):
    """Test that logout invalidates the user's access token.

    Verifies that:
    - A token works before logout
    - After logout, the same token is rejected with 401
    - The user's token version is updated on logout
    """
    # Login to get a token
    login_response = await async_client.post(
        "/auth/token",
        data={"username": "admin@test.com", "password": "adminpassword"},
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    # Token should work before logout
    response = await async_client.get(
        "/auth/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == "admin@test.com"

    # Call logout endpoint
    logout_response = await async_client.post(
        "/auth/logout",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert logout_response.status_code == 200
    assert logout_response.json()["message"] == "Logged out successfully"

    # Check that the token version was updated
    result = await async_session.execute(select(User).filter(User.id == test_admin_user.id))
    user = result.scalar_one()
    assert user.token_version == 1

    # Token should no longer work after logout
    response = await async_client.get(
        "/auth/users/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 401


async def test_logout_then_login_again(async_client: AsyncClient, async_session: AsyncSession, test_admin_user: User):
    """Test that a new token works after logout and re-login.

    Verifies that:
    - Old token is rejected after logout
    - New token obtained from new login works
    - New token is accepted by authenticated endpoints
    """
    # First login
    login_response1 = await async_client.post(
        "/auth/token",
        data={"username": "admin@test.com", "password": "adminpassword"},
    )
    assert login_response1.status_code == 200
    old_token = login_response1.json()["access_token"]

    # Logout
    logout_response = await async_client.post(
        "/auth/logout",
        headers={"Authorization": f"Bearer {old_token}"},
    )
    assert logout_response.status_code == 200

    # Old token should not work
    response = await async_client.get(
        "/auth/users/me",
        headers={"Authorization": f"Bearer {old_token}"},
    )
    assert response.status_code == 401

    # Second login
    login_response2 = await async_client.post(
        "/auth/token",
        data={"username": "admin@test.com", "password": "adminpassword"},
    )
    assert login_response2.status_code == 200
    new_token = login_response2.json()["access_token"]

    # New token should work
    response = await async_client.get(
        "/auth/users/me",
        headers={"Authorization": f"Bearer {new_token}"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == "admin@test.com"

    assert (await async_client.get("/auth/users/me", headers={"Authorization": f"Bearer {old_token}"})).status_code == 401
    assert (await async_client.post("/auth/logout", headers={"Authorization": f"Bearer {new_token}"})).status_code == 200
    assert (await async_client.get("/auth/users/me", headers={"Authorization": f"Bearer {old_token}"})).status_code == 401
    assert (await async_client.get("/auth/users/me", headers={"Authorization": f"Bearer {new_token}"})).status_code == 401


async def test_password_reset_invalidates_tokens(
    async_client: AsyncClient,
    async_session: AsyncSession,
    test_admin_user: User,
    monkeypatch: pytest.MonkeyPatch,
):
    """Test that password reset invalidates all existing access tokens.

    Verifies that:
    - Token works before password reset
    - After password reset, old token is rejected with 401
    - New token from new login with new password works
    - The token version is updated on password reset
    """
    sent_emails = []

    async def mock_send_email(
        recipient: str | None = None,
        subject: str = "",
        body: str | None = None,
        html_body: str | None = None,
        **kwargs,
    ):
        sent_emails.append(
            {
                "recipient": recipient,
                "subject": subject,
                "body": body or "",
                "html_body": html_body or "",
            }
        )

    monkeypatch.setattr("src.routers.auth.send_email", mock_send_email)

    # Login to get a token
    login_response = await async_client.post(
        "/auth/token",
        data={"username": "admin@test.com", "password": "adminpassword"},
    )
    assert login_response.status_code == 200
    old_token = login_response.json()["access_token"]

    # Token should work before password reset
    response = await async_client.get(
        "/auth/users/me",
        headers={"Authorization": f"Bearer {old_token}"},
    )
    assert response.status_code == 200

    # Trigger password reset
    forgot_response = await async_client.post(
        "/auth/forgot-password",
        json={"email": "admin@test.com"},
    )
    assert forgot_response.status_code == 200

    # Extract reset token from sent emails
    assert len(sent_emails) >= 1
    reset_email = sent_emails[-1]
    reset_token = reset_email["body"].split("token=")[-1].strip()

    # Reset password
    new_password = "NewPassword2!"
    reset_response = await async_client.post(
        "/auth/reset-password",
        json={"token": reset_token, "new_password": new_password},
    )
    assert reset_response.status_code == 200

    # Check that the token version was updated
    result = await async_session.execute(select(User).filter(User.id == test_admin_user.id))
    user = result.scalar_one()
    assert user.token_version == 1

    # Old token should no longer work after password reset
    response = await async_client.get(
        "/auth/users/me",
        headers={"Authorization": f"Bearer {old_token}"},
    )
    assert response.status_code == 401

    # New password should work for login
    new_login_response = await async_client.post(
        "/auth/token",
        data={"username": "admin@test.com", "password": new_password},
    )
    assert new_login_response.status_code == 200
    new_token = new_login_response.json()["access_token"]

    # New token should work
    response = await async_client.get(
        "/auth/users/me",
        headers={"Authorization": f"Bearer {new_token}"},
    )
    assert response.status_code == 200
    assert response.json()["email"] == "admin@test.com"


async def test_officer_logout_revokes_report_export(async_client: AsyncClient, test_officer_user: User):
    """Test that logout revokes an officer's token on an authenticated endpoint and a report export."""
    login = await async_client.post("/auth/token", data={"username": test_officer_user.email, "password": "officerpassword"})
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    export_path = "/reports/farm/1/export/docx"

    # Before logout the token is accepted. Farm 1 may not exist or belong to this
    # officer, so the export can return 403 or 404, but never 401.
    assert (await async_client.get("/auth/users/me", headers=headers)).status_code == 200
    assert (await async_client.get(export_path, headers=headers)).status_code != 401

    assert (await async_client.post("/auth/logout", headers=headers)).status_code == 200

    # After logout the same token is rejected on both endpoints.
    assert (await async_client.get("/auth/users/me", headers=headers)).status_code == 401
    assert (await async_client.get(export_path, headers=headers)).status_code == 401


async def test_admin_password_update_revokes_existing_token(async_client: AsyncClient, test_admin_user: User, test_officer_user: User, admin_auth_headers: dict):
    """Test that an admin changing a user's password revokes that user's existing tokens."""
    login = await async_client.post("/auth/token", data={"username": test_officer_user.email, "password": "officerpassword"})
    assert login.status_code == 200
    old_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    updated = await async_client.put(f"/users/{test_officer_user.id}", headers=admin_auth_headers, json={"password": "NewPassword2!"})
    assert updated.status_code == 200
    assert (await async_client.get("/auth/users/me", headers=old_headers)).status_code == 401
    login = await async_client.post("/auth/token", data={"username": test_officer_user.email, "password": "NewPassword2!"})
    assert login.status_code == 200
    assert (await async_client.get("/auth/users/me", headers={"Authorization": f"Bearer {login.json()['access_token']}"})).status_code == 200
