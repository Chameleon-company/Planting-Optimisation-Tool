"""Authentication Router

This module provides API endpoints for user authentication and authorization:
- Token-based login (OAuth2 password flow)
- User registration
- Current user information retrieval

All endpoints use JWT tokens for stateless authentication.
"""

import logging
from typing import List

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from limits import parse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.config import settings
from src.database import get_db_session
from src.dependencies import create_access_token, get_current_user, limiter, require_role
from src.models import User
from src.schemas.auth import ForgotPasswordRequest, ResetPasswordRequest, VerifyEmailRequest
from src.schemas.farm import FarmRead
from src.schemas.user import Role, Token, UserCreate, UserRead
from src.services import authentication as authentication_service
from src.services import farm as farm_service
from src.services.authentication import (
    create_auth_token,
    get_valid_token,
    invalidate_access_tokens,
    invalidate_user_tokens,
    mark_token_used,
)
from src.services.email_service import send_email
from src.utils.security import get_password_hash, validate_password, verify_password

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Auth"])

# failed login attempts allowed per account
LOGIN_ACCOUNT_LIMIT = parse("5/minute")


def generic_email_response() -> dict:
    # same answer whatever the account state so email endpoints cant be used to check if an email is registered
    return {"message": "If an account exists for that email, a link has been sent."}


def _login_key(username: str) -> str:
    return username.strip().lower()


def _account_login_blocked(username: str) -> bool:
    # checks the count without adding to it
    if not limiter.enabled:
        return False
    return not limiter.limiter.test(LOGIN_ACCOUNT_LIMIT, "login_account", _login_key(username))


def _record_failed_login(username: str) -> None:
    # only failed attempts count so real users logging in normally never get blocked
    if limiter.enabled:
        limiter.limiter.hit(LOGIN_ACCOUNT_LIMIT, "login_account", _login_key(username))


async def send_verification_email_for_user(db: AsyncSession, user: User) -> None:
    token = await create_auth_token(
        db=db,
        user_id=user.id,
        token_type="email_verification",
    )

    verification_link = f"{settings.frontend_base_url}/verify-email?token={token}"

    await send_email(
        recipient=user.email,
        subject="Verify your email",
        body=f"Please verify your email address by clicking this link:\n{verification_link}",
        html_body=f'<p>Please verify your email address:</p><p><a href="{verification_link}">{verification_link}</a></p>',
    )


@router.post("/resend-verification")
@limiter.limit("5/minute")
async def resend_verification_email(
    request: Request,
    payload: ForgotPasswordRequest,
    db: AsyncSession = Depends(get_db_session),
):
    result = await db.execute(select(User).where(User.email == payload.email.lower()))
    user = result.scalar_one_or_none()

    if not user:
        return generic_email_response()

    if user.is_verified:
        return generic_email_response()

    await invalidate_user_tokens(
        db,
        user_id=user.id,
        token_type="email_verification",
    )

    await send_verification_email_for_user(db, user)
    await db.commit()

    return generic_email_response()


@router.post("/logout")
async def logout(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db_session),
):
    """Log out the current user by invalidating all their access tokens.

    After logout, the user's old token will no longer work. A new login
    will generate a fresh token.

    Args:
        current_user: Authenticated user (injected from JWT token)
        db: Database session

    Returns:
        Message confirming logout

    Requires:
        Valid JWT token in Authorization header

    Example:
        POST /auth/logout
        Authorization: Bearer eyJhbGc...

        Response:
        {
            "message": "Logged out successfully"
        }
    """
    await invalidate_access_tokens(db, current_user.id)
    await db.commit()
    return {"message": "Logged out successfully"}


@router.post("/token", response_model=Token)
@limiter.limit("50/minute")
async def login_for_access_token(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db_session),
):
    """OAuth2 compatible token login endpoint.

    Authenticates a user using email (as username) and password, then returns
    a JWT access token for subsequent API requests.

    Raises:
        HTTPException: 401 if credentials are invalid
        HTTPException: 403 if email is unverified, the account is not yet
            approved by an admin, or the account has been deactivated
        HTTPException: 429 if the account has had too many failed attempts
    """
    # block this account if it has had too many failed attempts recently
    if _account_login_blocked(form_data.username):
        logger.warning("login blocked by per account rate limit")
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Try again later.",
        )

    try:
        user = await authentication_service.authenticate_user(
            db,
            email=form_data.username,
            password=form_data.password,
        )
    except ValueError as e:
        _record_failed_login(form_data.username)
        normalized_email = form_data.username.strip().lower()

        result = await db.execute(select(User).where(User.email == normalized_email))
        existing_user = result.scalar_one_or_none()

        if existing_user and not existing_user.is_verified:
            await invalidate_user_tokens(
                db,
                user_id=existing_user.id,
                token_type="email_verification",
            )
            await send_verification_email_for_user(db, existing_user)
            await db.commit()

            await authentication_service.log_audit_event(
                db=db,
                user_id=existing_user.id,
                event_type="login_failed",
                details="outcome=failure reason=email_not_verified",
            )

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Email not verified. A new verification email has been sent.",
            )

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(e),
        )

    if not user:
        _record_failed_login(form_data.username)

        normalized_email = form_data.username.strip().lower()
        result = await db.execute(select(User).where(User.email == normalized_email))
        existing_user = result.scalar_one_or_none()

        if existing_user:
            await authentication_service.log_audit_event(
                db=db,
                user_id=existing_user.id,
                event_type="login_failed",
                details="outcome=failure reason=invalid_credentials",
            )
        else:
            logger.warning("event_type=login_failed outcome=failure reason=unknown_account")

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_approved:
        await authentication_service.log_audit_event(
            db=db,
            user_id=user.id,
            event_type="login_failed",
            details="outcome=failure reason=pending_approval",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account is awaiting admin approval.",
        )

    if not user.is_active:
        await authentication_service.log_audit_event(
            db=db,
            user_id=user.id,
            event_type="login_failed",
            details="outcome=failure reason=account_deactivated",
        )
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been deactivated.",
        )

    access_token = create_access_token(data={"sub": str(user.id), "role": user.role}, token_version=user.token_version)

    await authentication_service.log_audit_event(
        db=db,
        user_id=user.id,
        event_type="login",
        details="outcome=success",
    )
    return {"access_token": access_token, "token_type": "bearer"}


@router.post("/register")
@limiter.limit("10/minute")
async def register_user(request: Request, user: UserCreate, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db_session)):
    """Register a new user account."""

    normalized_email = user.email.strip().lower()

    result = await db.execute(select(User).filter(User.email == normalized_email))
    existing_user = result.scalar_one_or_none()

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )

    hashed_password = get_password_hash(user.password)

    db_user = User(
        email=normalized_email,
        name=user.name,
        hashed_password=hashed_password,
        role=Role.OFFICER,  ## requested role is informational only admin
        ## never use it for perm checks
        requested_role=user.role,
        is_approved=False,
        is_verified=False,
    )
    db.add(db_user)
    await db.commit()
    await db.refresh(db_user)

    await authentication_service.log_audit_event(
        db=db,
        user_id=db_user.id,
        event_type="user_register",
        details="outcome=success",
    )

    token = await create_auth_token(
        db,
        user_id=db_user.id,
        token_type="email_verification",
        expires_minutes=settings.email_verification_expiry_minutes,
    )

    verification_link = f"{settings.frontend_base_url}/verify-email?token={token}"

    background_tasks.add_task(
        send_email,
        subject="Verify your account",
        recipient=db_user.email,
        body=f"Click this link to verify your account:\n{verification_link}",
        html_body=f'<p>Click this link to verify your account:</p><p><a href="{verification_link}">{verification_link}</a></p>',
    )

    return {"message": "User registered. Verification email sent."}


@router.get("/users/me", response_model=UserRead)
async def read_users_me(current_user: User = Depends(get_current_user)):
    """Get the currently authenticated user's information.

    Returns the profile of the user making the request based on their JWT token.

    Args:
        current_user: Authenticated user (injected from JWT token)

    Returns:
        UserRead: Current user's profile information

    Requires:
        Valid JWT token in Authorization header

    Example:
        GET /auth/users/me
        Authorization: Bearer eyJhbGc...

        Response:
        {
            "id": 1,
            "email": "user@example.com",
            "name": "John Doe",
            "role": "officer"
        }
    """
    return current_user


@router.get("/users/me/items", response_model=List[FarmRead])
async def read_own_items(
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.OFFICER)),
):
    """Returns all farms associated with the currently authenticated user.

    Example endpoint demonstrating officer-or-above access.

    This is a placeholder endpoint showing how to restrict access to users
    with the OFFICER role (or higher). In production, replace with actual
    business logic.

    Args:
        current_user: Authenticated user with role OFFICER or higher

    Returns:
        List of items owned by the current user

    Requires:
        Valid JWT token with role OFFICER or higher

    Note:
        This endpoint is restricted to users with role OFFICER or higher.
        Users with lower privileges will receive a 403 Forbidden response.
    """
    return await farm_service.list_farms_by_user(db, current_user)


@router.post("/verify-email")
async def verify_email(
    request: VerifyEmailRequest,
    db: AsyncSession = Depends(get_db_session),
):
    token_obj = await get_valid_token(
        db,
        token=request.token,
        token_type="email_verification",
    )

    if not token_obj:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired token",
        )

    # Get user
    result = await db.execute(select(User).filter(User.id == token_obj.user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    # Mark user verified
    user.is_verified = True

    # Mark token used
    await mark_token_used(db, token_obj)

    await db.commit()
    await authentication_service.log_audit_event(
        db=db,
        user_id=user.id,
        event_type="email_verified",
        details="outcome=success",
    )

    return {"message": "Email verified successfully"}


@router.post("/forgot-password")
@limiter.limit("10/minute")
async def forgot_password(
    request: Request,
    payload: ForgotPasswordRequest,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db_session),
):
    normalized_email = payload.email.strip().lower()
    result = await db.execute(select(User).filter(User.email == normalized_email))
    user = result.scalar_one_or_none()

    if user:
        await invalidate_user_tokens(db, user.id, "password_reset")

        token = await create_auth_token(
            db,
            user_id=user.id,
            token_type="password_reset",
            expires_minutes=settings.password_reset_expiry_minutes,
        )

        reset_link = f"{settings.frontend_base_url}/reset-password?token={token}"

        background_tasks.add_task(
            send_email,
            subject="Reset your password",
            recipient=user.email,
            body=f"Click this link to reset your password:\n{reset_link}",
            html_body=f'<p>Click this link to reset your password:</p><p><a href="{reset_link}">{reset_link}</a></p>',
        )

        await authentication_service.log_audit_event(
            db=db,
            user_id=user.id,
            event_type="password_reset_requested",
            details="outcome=success",
        )

    return generic_email_response()


@router.get("/reset-password/validate")
@limiter.limit("10/minute")
async def validate_reset_password_token(
    request: Request,
    token: str,
    db: AsyncSession = Depends(get_db_session),
):
    token_obj = await get_valid_token(
        db,
        token=token,
        token_type="password_reset",
    )

    if not token_obj:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired token",
        )

    return {"message": "Reset token is valid"}


@router.post("/reset-password")
@limiter.limit("10/minute")
async def reset_password(
    request: Request,
    payload: ResetPasswordRequest,
    db: AsyncSession = Depends(get_db_session),
):
    token_obj = await get_valid_token(
        db,
        token=payload.token,
        token_type="password_reset",
    )

    if not token_obj:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired token",
        )

    result = await db.execute(select(User).filter(User.id == token_obj.user_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found",
        )

    validate_password(payload.new_password)
    if verify_password(payload.new_password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from the current password",
        )

    user.hashed_password = get_password_hash(payload.new_password)

    # Invalidate all existing access tokens after password change (security-sensitive event)
    await invalidate_access_tokens(db, user.id)

    await mark_token_used(db, token_obj)
    await db.commit()
    await authentication_service.log_audit_event(
        db=db,
        user_id=user.id,
        event_type="password_reset_completed",
        details="outcome=success",
    )

    return {"message": "Password reset successfully"}
