"""User Management Router

CRUD endpoints for user management with role-based access control.
All business logic is delegated to services.user.
"""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db_session
from src.dependencies import get_current_user, require_ownership_or_admin, require_role
from src.models.user import User
from src.schemas.approval_request import ApprovalRequestRead
from src.schemas.constants import ApprovalAction
from src.schemas.user import Role, UserApprove, UserCreate, UserRead, UserUpdate
from src.services import approval_requests as approval_service
from src.services import authentication as authentication_service
from src.services import user as user_service
from src.services.approval_rules import needs_second_admin

router = APIRouter(prefix="/users", tags=["users"])

# Error codes for the API contract (see #606). New 4xx responses use detail = {"code", "message"}.
OWN_CREDENTIALS_ONLY = "own_credentials_only"
ROLE_CHANGE_SEPARATE = "role_change_separate"
USE_DEACTIVATE = "use_deactivate"
NOT_FOUND = "not_found"

# Responses for endpoints that either make the change (200) or create a request for a second admin (202)
CHANGE_RESPONSES = {200: {"model": UserRead}, 202: {"model": ApprovalRequestRead}}


def _error(status_code: int, code: str, message: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail={"code": code, "message": message})


def _http_error(error: approval_service.ApprovalError) -> HTTPException:
    return _error(error.status_code, error.code, error.message)


def _accepted(request: ApprovalRequestRead) -> JSONResponse:
    """202: the change is waiting for a second admin."""
    return JSONResponse(status_code=status.HTTP_202_ACCEPTED, content=jsonable_encoder(request))


async def _submit(db: AsyncSession, action: ApprovalAction, target: User, actor: User, new_role: Role | None = None):
    """Runs an action that needs a second admin: 200 with the user if done now, 202 with the request if not."""
    try:
        result = await approval_service.submit_action(db, action, target, actor, new_role)
    except approval_service.ApprovalError as e:
        raise _http_error(e)
    if result.executed:
        await db.refresh(target)
        return UserRead.model_validate(target)
    return _accepted(result.request)


def mask_name(user: User, viewer_id: int, *, reveal: bool = False) -> UserRead:
    data = UserRead.model_validate(user)
    if not reveal and user.id != viewer_id:
        return data.model_copy(update={"name": None})
    return data


@router.post("/", response_model=UserRead, status_code=status.HTTP_201_CREATED)
async def create_user(
    user: UserCreate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    try:
        db_user = await user_service.create_user(db, user)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    await authentication_service.log_audit_event(
        db=db,
        user_id=current_user.id,
        event_type="user_create",
        details=f"User {current_user.email} created user {db_user.email} with role {db_user.role}",
    )
    return db_user


@router.get("/", response_model=List[UserRead])
async def read_users(
    skip: int = 0,
    limit: int = 100,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.SUPERVISOR)),
):
    users = await user_service.list_users(db, skip, limit)
    return [mask_name(u, current_user.id) for u in users]


@router.get("/pending", response_model=List[UserRead])
async def read_pending_users(
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Returns all users awaiting admin approval."""
    users = await user_service.list_pending_users(db)
    return [mask_name(u, current_user.id) for u in users]


@router.get("/{user_id}", response_model=UserRead)
async def read_user(
    user_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(get_current_user),
):
    require_ownership_or_admin(current_user, user_id)

    db_user = await user_service.get_user_by_id(db, user_id)
    if db_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return mask_name(db_user, current_user.id)


@router.put("/{user_id}", response_model=None, responses=CHANGE_RESPONSES)
async def update_user(
    user_id: int,
    user: UserUpdate,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Updates a user.

    A name change is made at once. Email and password can only be changed on your own account.
    A role change is sent for a second admin's approval (202), or made at once if you are the only
    active admin (200), and must be the only field in the request.
    """
    target = await user_service.get_user_by_id(db, user_id)
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")

    role_changed = user.role is not None and user.role != Role(target.role)
    if role_changed and any(value is not None for value in (user.email, user.name, user.password)):
        raise _error(status.HTTP_400_BAD_REQUEST, ROLE_CHANGE_SEPARATE, "Change the role in its own request, without other fields")

    if (user.email is not None or user.password is not None) and user_id != current_user.id:
        raise _error(status.HTTP_403_FORBIDDEN, OWN_CREDENTIALS_ONLY, "Email and password can only be changed on your own account")

    if role_changed:
        return await _submit(db, ApprovalAction.CHANGE_ROLE, target, current_user, user.role)

    try:
        # the role is not changing, so leave it out of the update
        db_user = await user_service.update_user(db, user_id, user.model_copy(update={"role": None}))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    if db_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    return UserRead.model_validate(db_user)


@router.post("/{user_id}/approve", response_model=None, responses=CHANGE_RESPONSES)
async def approve_user(
    user_id: int,
    payload: UserApprove,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Approves a pending registration and assigns the effective role.

    Officer is approved at once. Supervisor and admin need a second admin (202), unless you are the
    only active admin (200).
    """
    db_user = await user_service.get_user_by_id(db, user_id)
    if db_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if db_user.is_approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is already approved",
        )

    if needs_second_admin(ApprovalAction.APPROVE_USER, payload.role):
        return await _submit(db, ApprovalAction.APPROVE_USER, db_user, current_user, payload.role)

    if await approval_service.has_pending_request(db, user_id):
        raise _http_error(approval_service.ApprovalError(status.HTTP_409_CONFLICT, approval_service.REQUEST_PENDING, "This user already has a request waiting for a second admin"))

    db_user = await user_service.approve_user(db, user_id, payload.role)

    await authentication_service.log_audit_event(
        db=db,
        user_id=current_user.id,
        event_type="user_approve",
        details=f"User {current_user.email} approved {db_user.email} with role {db_user.role}",
    )
    return UserRead.model_validate(db_user)


@router.post("/{user_id}/deactivate", response_model=None, responses=CHANGE_RESPONSES)
async def deactivate_user(
    user_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Deactivates a user (they can no longer sign in).

    Needs a second admin's approval (202), or is made at once if you are the only active admin (200).
    The last active admin cannot be deactivated.
    """
    target = await user_service.get_user_by_id(db, user_id)
    if target is None:
        raise _error(status.HTTP_404_NOT_FOUND, NOT_FOUND, "User not found")
    return await _submit(db, ApprovalAction.DEACTIVATE_USER, target, current_user)


@router.post("/{user_id}/reject", status_code=status.HTTP_204_NO_CONTENT)
async def reject_user(
    user_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Rejects a pending registration by deleting the record.

    Refuses to act on an already-approved account. Refuses if a request for this user is waiting
    for a second admin (decide that request first).
    """
    db_user = await user_service.get_user_by_id(db, user_id)
    if db_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if db_user.is_approved:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot reject an already-approved user; use deactivate instead",
        )
    if await approval_service.has_pending_request(db, user_id):
        raise _http_error(approval_service.ApprovalError(status.HTTP_409_CONFLICT, approval_service.REQUEST_PENDING, "This user has a request waiting for a second admin"))

    rejected_email = db_user.email
    await user_service.delete_user(db, user_id)

    await authentication_service.log_audit_event(
        db=db,
        user_id=current_user.id,
        event_type="user_reject",
        details=f"User {current_user.email} rejected registration for {rejected_email}",
    )


@router.delete("/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_user(
    user_id: int,
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Users are no longer deleted. Use POST /users/{id}/deactivate instead."""
    raise _error(status.HTTP_410_GONE, USE_DEACTIVATE, "Users are deactivated, not deleted. Use POST /users/{id}/deactivate")
