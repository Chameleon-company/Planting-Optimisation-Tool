"""Tests for the ApprovalRequest model, its enums and its read schema."""

import pytest
from pydantic import ValidationError
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from src.models.approval_request import ApprovalRequest
from src.models.user import User
from src.schemas.approval_request import ApprovalRequestRead
from src.schemas.constants import ApprovalAction, ApprovalStatus


async def _add_request(session: AsyncSession, *, target: User, requested_by: User, status: str = ApprovalStatus.PENDING.value, **extra) -> ApprovalRequest:
    request = ApprovalRequest(
        action=ApprovalAction.CHANGE_ROLE.value,
        target_user_id=target.id,
        target_role="supervisor",
        requested_by_id=requested_by.id,
        status=status,
        **extra,
    )
    session.add(request)
    await session.flush()
    return request


def test_status_values():
    assert {s.value for s in ApprovalStatus} == {"pending", "approved", "rejected", "withdrawn"}


def test_action_values_match_the_contract():
    assert {a.value for a in ApprovalAction} == {"approve_user", "change_role", "deactivate_user"}


async def test_new_request_gets_defaults(async_session: AsyncSession, test_admin_user: User, test_officer_user: User):
    request = ApprovalRequest(
        action=ApprovalAction.DEACTIVATE_USER.value,
        target_user_id=test_officer_user.id,
        requested_by_id=test_admin_user.id,
    )
    async_session.add(request)
    await async_session.flush()

    assert request.id is not None
    assert request.status == "pending"
    assert request.is_bypass is False
    assert request.target_role is None
    assert request.decided_by_id is None
    assert request.decided_at is None
    assert request.created_at is not None


async def test_second_pending_request_for_same_target_is_rejected(async_session: AsyncSession, test_admin_user: User, test_officer_user: User):
    await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)

    with pytest.raises(IntegrityError):
        async with async_session.begin_nested():
            await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)

    count = await async_session.scalar(select(func.count()).select_from(ApprovalRequest).where(ApprovalRequest.target_user_id == test_officer_user.id))
    assert count == 1


@pytest.mark.parametrize("status", ["approved", "rejected", "withdrawn"])
async def test_decided_request_does_not_block_a_new_pending_one(async_session: AsyncSession, test_admin_user: User, test_officer_user: User, status: str):
    await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user, status=status)
    new_request = await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)

    assert new_request.status == "pending"


async def test_several_decided_requests_can_exist_for_one_target(async_session: AsyncSession, test_admin_user: User, test_officer_user: User):
    await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user, status="approved")
    await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user, status="rejected")
    await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user, status="withdrawn")

    count = await async_session.scalar(select(func.count()).select_from(ApprovalRequest).where(ApprovalRequest.target_user_id == test_officer_user.id))
    assert count == 3


async def test_pending_requests_for_different_targets_are_allowed(async_session: AsyncSession, test_admin_user: User, test_officer_user: User, test_supervisor_user: User):
    await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)
    other = await _add_request(async_session, target=test_supervisor_user, requested_by=test_admin_user)

    assert other.id is not None


async def test_requests_are_removed_with_their_target_user(async_session: AsyncSession, test_admin_user: User, test_officer_user: User):
    await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)

    await async_session.execute(delete(User).where(User.id == test_officer_user.id))

    count = await async_session.scalar(select(func.count()).select_from(ApprovalRequest).where(ApprovalRequest.target_user_id == test_officer_user.id))
    assert count == 0


async def test_user_who_made_a_request_cannot_be_deleted(async_session: AsyncSession, test_admin_user: User, test_officer_user: User):
    await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user)

    with pytest.raises(IntegrityError):
        async with async_session.begin_nested():
            await async_session.execute(delete(User).where(User.id == test_admin_user.id))


async def test_user_who_decided_a_request_cannot_be_deleted(async_session: AsyncSession, test_admin_user: User, test_officer_user: User, test_supervisor_user: User):
    await _add_request(async_session, target=test_officer_user, requested_by=test_admin_user, status="approved", decided_by_id=test_supervisor_user.id)

    with pytest.raises(IntegrityError):
        async with async_session.begin_nested():
            await async_session.execute(delete(User).where(User.id == test_supervisor_user.id))


async def test_one_pending_per_target_is_a_partial_unique_index(async_session: AsyncSession):
    """The migration created the partial unique index, not a plain one."""
    result = await async_session.execute(text("SELECT indexdef FROM pg_indexes WHERE indexname = 'uq_approval_requests_one_pending_per_target'"))
    indexdef = result.scalar_one()

    assert "UNIQUE" in indexdef
    assert "target_user_id" in indexdef
    assert "pending" in indexdef


def test_read_schema_has_emails_and_no_names():
    fields = set(ApprovalRequestRead.model_fields)

    assert {"target_email", "requested_by_email"} <= fields
    assert not any("name" in field for field in fields)


def test_read_schema_validates_enum_values():
    data = {
        "id": 1,
        "action": "change_role",
        "target_user_id": 2,
        "target_email": "target@test.com",
        "target_role": "supervisor",
        "requested_by_id": 3,
        "requested_by_email": "admin@test.com",
        "status": "pending",
        "decided_by_id": None,
        "is_bypass": False,
        "created_at": "2026-12-01T00:00:00Z",
        "decided_at": None,
    }
    read = ApprovalRequestRead.model_validate(data)
    assert read.action is ApprovalAction.CHANGE_ROLE
    assert read.status is ApprovalStatus.PENDING

    with pytest.raises(ValidationError):
        ApprovalRequestRead.model_validate({**data, "status": "done"})
    with pytest.raises(ValidationError):
        ApprovalRequestRead.model_validate({**data, "action": "delete_user"})
