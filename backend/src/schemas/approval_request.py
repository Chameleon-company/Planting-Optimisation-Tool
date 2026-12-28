from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from src.schemas.constants import ApprovalAction, ApprovalStatus, Role

__all__ = ["ApprovalRequestRead"]


class ApprovalRequestRead(BaseModel):
    """Read-only view of an approval request. Shows emails, never names."""

    id: int = Field(..., description="The unique database ID of the request.")
    action: ApprovalAction = Field(..., description="The change that was requested.")
    target_user_id: int = Field(..., description="The user the change applies to.")
    target_email: str = Field(..., description="Email of the user the change applies to.")
    target_role: Optional[Role] = Field(None, description="The role being requested, if the action involves one.")
    requested_by_id: int = Field(..., description="The admin who asked for the change.")
    requested_by_email: str = Field(..., description="Email of the admin who asked for the change.")
    status: ApprovalStatus = Field(..., description="pending, approved, rejected or withdrawn.")
    decided_by_id: Optional[int] = Field(None, description="The admin who decided the request, if decided.")
    is_bypass: bool = Field(..., description="True if the change was executed immediately because there was only one active admin.")
    created_at: datetime = Field(..., description="When the request was made.")
    decided_at: Optional[datetime] = Field(None, description="When the request was decided, if decided.")

    model_config = ConfigDict(from_attributes=True)
