"""Approval Request Service

Business logic for reading and deciding approval requests (#606).

A pending request is decided by approving or rejecting it. The status change is made with a
conditional UPDATE (only where the status is still "pending"), so only one caller can ever move
a request out of "pending", even if two admins act at the same moment. Every check runs before
that UPDATE, so a failed check never leaves a half-decided request behind.
"""

from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from src.models.approval_request import ApprovalRequest
from src.models.audit_log import AuditLog
from src.models.user import User
from src.schemas.approval_request import ApprovalRequestRead
from src.schemas.constants import ApprovalAction, ApprovalStatus, Role
from src.services import user as user_service
from src.services.approval_rules import LAST_ADMIN, OWN_REQUEST, Outcome, decide, is_active_admin, is_own_request

# Error codes for the API contract (see #606)
ALREADY_DECIDED = "already_decided"
TARGET_CHANGED = "target_changed"
NOT_FOUND = "not_found"


class ApprovalError(Exception):
    """An expected failure that the router turns into a 4xx response with a code and message."""

    def __init__(self, status_code: int, code: str, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def _not_found() -> ApprovalError:
    return ApprovalError(404, NOT_FOUND, "Approval request not found")


def _already_decided() -> ApprovalError:
    return ApprovalError(409, ALREADY_DECIDED, "This request has already been decided")


def _target_changed() -> ApprovalError:
    return ApprovalError(409, TARGET_CHANGED, "The user or the rules have changed since this request was made")


def _to_read(request: ApprovalRequest, target_email: str, requested_by_email: str) -> ApprovalRequestRead:
    return ApprovalRequestRead(
        id=request.id,
        action=request.action,
        target_user_id=request.target_user_id,
        target_email=target_email,
        target_role=request.target_role,
        requested_by_id=request.requested_by_id,
        requested_by_email=requested_by_email,
        status=request.status,
        decided_by_id=request.decided_by_id,
        is_bypass=request.is_bypass,
        created_at=request.created_at,
        decided_at=request.decided_at,
    )


def _select_with_emails():
    """Selects requests together with the target's and requester's email."""
    target = aliased(User)
    requester = aliased(User)
    return (
        select(ApprovalRequest, target.email, requester.email)
        .join(target, target.id == ApprovalRequest.target_user_id)
        .join(requester, requester.id == ApprovalRequest.requested_by_id)
        .execution_options(populate_existing=True)
    )


def _audit(db: AsyncSession, user_id: int, event_type: str, details: str) -> None:
    """Adds an audit entry to the current transaction. The caller commits. IDs only, never emails or names."""
    db.add(AuditLog(user_id=user_id, event_type=event_type, details=details))


async def list_requests(db: AsyncSession, status: ApprovalStatus | None = None) -> list[ApprovalRequestRead]:
    """Returns approval requests, newest first, optionally only those with the given status."""
    stmt = _select_with_emails()
    if status is not None:
        stmt = stmt.where(ApprovalRequest.status == status.value)
    stmt = stmt.order_by(ApprovalRequest.created_at.desc(), ApprovalRequest.id.desc())
    result = await db.execute(stmt)
    return [_to_read(request, target_email, requested_by_email) for request, target_email, requested_by_email in result.all()]


async def get_request(db: AsyncSession, request_id: int) -> ApprovalRequestRead | None:
    """Returns one approval request, or None if it does not exist."""
    result = await db.execute(_select_with_emails().where(ApprovalRequest.id == request_id))
    row = result.first()
    if row is None:
        return None
    request, target_email, requested_by_email = row
    return _to_read(request, target_email, requested_by_email)


async def _get_pending_request(db: AsyncSession, request_id: int) -> ApprovalRequest:
    result = await db.execute(select(ApprovalRequest).where(ApprovalRequest.id == request_id).execution_options(populate_existing=True))
    request = result.scalar_one_or_none()
    if request is None:
        raise _not_found()
    if request.status != ApprovalStatus.PENDING.value:
        raise _already_decided()
    return request


async def _claim(db: AsyncSession, request_id: int, *, status: ApprovalStatus, decided_by_id: int | None) -> None:
    """Moves a request out of "pending". Raises already_decided if another caller got there first."""
    result = await db.execute(
        update(ApprovalRequest)
        .where(ApprovalRequest.id == request_id, ApprovalRequest.status == ApprovalStatus.PENDING.value)
        .values(status=status.value, decided_by_id=decided_by_id, decided_at=datetime.now(timezone.utc))
    )
    if result.rowcount != 1:
        raise _already_decided()


def _check_target_still_matches(request: ApprovalRequest, target: User) -> None:
    """Raises target_changed if the requested change no longer makes sense for the target."""
    action = ApprovalAction(request.action)
    if action == ApprovalAction.APPROVE_USER and target.is_approved:
        raise _target_changed()
    if action == ApprovalAction.CHANGE_ROLE and target.role == request.target_role:
        raise _target_changed()
    if action == ApprovalAction.DEACTIVATE_USER and not target.is_active:
        raise _target_changed()


def _apply_action(db: AsyncSession, request: ApprovalRequest, target: User, actor_id: int) -> None:
    """Runs the requested change on the target and records the matching audit entry. The caller commits."""
    action = ApprovalAction(request.action)
    if action == ApprovalAction.APPROVE_USER:
        target.role = Role(request.target_role).value
        target.is_approved = True
        _audit(db, actor_id, "user_approve", f"target_user_id={target.id} role={target.role} bypass=false")
    elif action == ApprovalAction.CHANGE_ROLE:
        old_role = target.role
        target.role = Role(request.target_role).value
        _audit(db, actor_id, "role_change", f"target_user_id={target.id} old_role={old_role} new_role={target.role} bypass=false")
    else:
        target.is_active = False
        _audit(db, actor_id, "user_deactivate", f"target_user_id={target.id} bypass=false")


async def approve_request(db: AsyncSession, request_id: int, approver: User) -> ApprovalRequestRead:
    """Approves a pending request made by another admin and runs the change.

    Raises:
        ApprovalError: not_found, already_decided, own_request (403), target_changed or last_admin (409).
    """
    request = await _get_pending_request(db, request_id)

    if is_own_request(request.requested_by_id, approver.id):
        raise ApprovalError(403, OWN_REQUEST, "You cannot approve your own request")

    target = await user_service.get_user_by_id(db, request.target_user_id)
    if target is None:
        raise _target_changed()
    _check_target_still_matches(request, target)

    # re-check the rules against the system as it is now
    decision = decide(
        ApprovalAction(request.action),
        new_role=request.target_role,
        target_is_active_admin=is_active_admin(target.role, is_approved=target.is_approved, is_verified=target.is_verified, is_active=target.is_active),
        active_admin_count=await user_service.count_active_admins(db),
    )
    if decision.outcome == Outcome.DENIED:
        raise ApprovalError(409, LAST_ADMIN, "The last active admin cannot be deactivated or demoted")
    if decision.outcome not in (Outcome.REQUEST, Outcome.BYPASS):
        raise _target_changed()

    await _claim(db, request.id, status=ApprovalStatus.APPROVED, decided_by_id=approver.id)
    _apply_action(db, request, target, approver.id)
    _audit(db, approver.id, "approval_approved", f"request_id={request.id} action={request.action} target_user_id={target.id} requested_by_id={request.requested_by_id}")
    await db.commit()

    return await get_request(db, request.id)


async def reject_request(db: AsyncSession, request_id: int, actor: User) -> ApprovalRequestRead:
    """Rejects a pending request. If the requester does it, the request is withdrawn instead.

    Raises:
        ApprovalError: not_found or already_decided.
    """
    request = await _get_pending_request(db, request_id)

    withdrawn = is_own_request(request.requested_by_id, actor.id)
    if withdrawn:
        await _claim(db, request.id, status=ApprovalStatus.WITHDRAWN, decided_by_id=None)
        event_type = "approval_withdrawn"
    else:
        await _claim(db, request.id, status=ApprovalStatus.REJECTED, decided_by_id=actor.id)
        event_type = "approval_rejected"

    _audit(db, actor.id, event_type, f"request_id={request.id} action={request.action} target_user_id={request.target_user_id} requested_by_id={request.requested_by_id}")
    await db.commit()

    return await get_request(db, request.id)
