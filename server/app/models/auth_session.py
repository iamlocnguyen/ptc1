from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String
from sqlmodel import Field

from server.app.db.base import Base


class AuthSession(Base, table=True):
    """Persistent authentication session record for Admin and User actors."""

    __tablename__ = "auth_sessions"
    __table_args__ = (
        CheckConstraint(
            "actor_type IN ('admin', 'user')",
            name="ck_auth_sessions_actor_type",
        ),
        Index("ix_auth_sessions_actor", "actor_type", "actor_id"),
    )

    id: Optional[int] = Field(default=None, primary_key=True, index=True)
    # Store only SHA-256 hex digest of the bearer session token to protect against DB leaks.
    token_hash: str = Field(sa_type=String(64), unique=True, index=True, nullable=False)
    actor_type: str = Field(sa_type=String(16), index=True, nullable=False)
    actor_id: int = Field(sa_type=Integer, nullable=False)
    expires_at: datetime = Field(sa_type=DateTime(timezone=True), index=True, nullable=False)
    revoked_at: Optional[datetime] = Field(default=None, sa_type=DateTime(timezone=True), nullable=True)
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_type=DateTime(timezone=True),
        nullable=False,
    )
    last_seen_at: Optional[datetime] = Field(
        default=None,
        sa_type=DateTime(timezone=True),
        nullable=True,
    )
