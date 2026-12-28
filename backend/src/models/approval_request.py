"""Approval Request Model

SQLAlchemy model for user-management changes that need a second admin's approval.
Each row records who asked for what change to which user, and how it ended.
"""

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import DateTime, ForeignKey, Index, String, func, text
from sqlalchemy.orm import Mapped, mapped_column

from src.database import Base
from src.schemas.constants import ApprovalStatus


class ApprovalRequest(Base):
    """A request for a second admin to approve a user-management change.

    Attributes:
        id: Primary key
        action: What is being requested (an ApprovalAction value)
        target_user_id: The user the change applies to (rows are removed with the user)
        target_role: The role being requested, for approve_user and change_role (null otherwise)
        requested_by_id: The admin who asked for the change
        status: pending, approved, rejected or withdrawn (an ApprovalStatus value)
        decided_by_id: The admin who approved or rejected it (null while pending or withdrawn)
        is_bypass: True if the change was executed immediately because there was only one active admin
        created_at: When the request was made (UTC)
        decided_at: When it was decided (null while pending)

    Database Schema:
        - Table name: approval_requests
        - Foreign keys: target_user_id, requested_by_id, decided_by_id -> users.id
        - At most one pending request per target user, enforced by a partial unique index
          on target_user_id where status = 'pending'. Decided requests do not block new ones.
        - target_user_id cascades on delete; the other two do not, so a user who has made
          or decided a request cannot be hard-deleted and the history stays intact.
    """

    __tablename__ = "approval_requests"
    __table_args__ = (
        Index(
            "uq_approval_requests_one_pending_per_target",
            "target_user_id",
            unique=True,
            postgresql_where=text("status = 'pending'"),
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    action: Mapped[str] = mapped_column(String(50))
    target_user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    target_role: Mapped[Optional[str]] = mapped_column(String(50), nullable=True, default=None)
    requested_by_id: Mapped[int] = mapped_column(ForeignKey("users.id"))

    status: Mapped[str] = mapped_column(String(20), default=ApprovalStatus.PENDING.value, server_default=ApprovalStatus.PENDING.value)
    decided_by_id: Mapped[Optional[int]] = mapped_column(ForeignKey("users.id"), nullable=True, default=None)
    is_bypass: Mapped[bool] = mapped_column(default=False, server_default=text("false"))

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), server_default=func.now())
    decided_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True, default=None)
