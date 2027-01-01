"""ORM model for authentication sessions (`auth_sessions`)."""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import BigInteger, CheckConstraint, Column, DateTime, ForeignKey, Identity, String, func
from sqlmodel import Field

from server.app.dbs.base import Base


class AuthSession(Base, table=True):
    """Persistent authentication session owned by exactly one user or one admin."""

    __tablename__ = "auth_sessions"
    __table_args__ = (
        CheckConstraint(
            "(user_id IS NOT NULL AND admin_id IS NULL) OR (user_id IS NULL AND admin_id IS NOT NULL)",
            name="ck_auth_sessions_single_owner",
        ),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    token_hash: str = Field(
        sa_column=Column(String(64), nullable=False, unique=True, index=True),
    )
    user_id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=True, index=True),
    )
    admin_id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("admins.id", ondelete="CASCADE"), nullable=True, index=True),
    )
    expires_at: datetime = Field(
        sa_column=Column(DateTime(timezone=True), nullable=False, index=True),
    )
    revoked_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    last_seen_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            nullable=False,
        ),
    )

    @property
    def actor_type(self) -> str:
        """Return 'admin' or 'user' for backward-compatible callers."""
        return "admin" if self.admin_id is not None else "user"

    @property
    def actor_id(self) -> int:
        """Return the owning admin_id or user_id."""
        if self.admin_id is not None:
            return int(self.admin_id)
        return int(self.user_id)  # type: ignore[arg-type]
