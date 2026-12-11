"""Approval Requests Router

Endpoints for reading and deciding approval requests (#606). Admin only.
All business logic is delegated to services.approval_requests.

Errors use detail = {"code": "...", "message": "..."}.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from src.database import get_db_session
from src.dependencies import require_role
from src.models.user import User
from src.schemas.approval_request import ApprovalRequestRead
from src.schemas.constants import ApprovalStatus, Role
from src.services import approval_requests as approval_service

router = APIRouter(prefix="/approval-requests", tags=["approval-requests"])


def _http_error(error: approval_service.ApprovalError) -> HTTPException:
    return HTTPException(status_code=error.status_code, detail={"code": error.code, "message": error.message})


@router.get("", response_model=List[ApprovalRequestRead])
async def list_approval_requests(
    request_status: Optional[ApprovalStatus] = Query(None, alias="status", description="Only return requests with this status."),
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Lists approval requests, newest first."""
    return await approval_service.list_requests(db, request_status)


@router.get("/{request_id}", response_model=ApprovalRequestRead)
async def read_approval_request(
    request_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Returns one approval request."""
    request = await approval_service.get_request(db, request_id)
    if request is None:
        raise _http_error(approval_service.ApprovalError(status.HTTP_404_NOT_FOUND, approval_service.NOT_FOUND, "Approval request not found"))
    return request


@router.post("/{request_id}/approve", response_model=ApprovalRequestRead)
async def approve_approval_request(
    request_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Approves a pending request made by a different admin, then runs the change."""
    try:
        return await approval_service.approve_request(db, request_id, current_user)
    except approval_service.ApprovalError as e:
        raise _http_error(e)


@router.post("/{request_id}/reject", response_model=ApprovalRequestRead)
async def reject_approval_request(
    request_id: int,
    db: AsyncSession = Depends(get_db_session),
    current_user: User = Depends(require_role(Role.ADMIN)),
):
    """Rejects a pending request. If the requester does it, the request is withdrawn."""
    try:
        return await approval_service.reject_request(db, request_id, current_user)
    except approval_service.ApprovalError as e:
        raise _http_error(e)
