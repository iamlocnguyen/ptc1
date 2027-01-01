"""ORM model for user category interest preferences (`user_category_preferences`)."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    SmallInteger,
    UniqueConstraint,
    func,
    text,
)
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.category import Category
    from server.app.models.user import User


class UserCategoryPreference(Base, table=True):
    """Stores a user's interest score (0..100, default 50) and favourite flag per category."""

    __tablename__ = "user_category_preferences"
    __table_args__ = (
        UniqueConstraint("user_id", "category_id", name="uq_user_category_pref"),
        CheckConstraint("score >= 0 AND score <= 100", name="ck_user_category_pref_score"),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    user_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True),
    )
    category_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("categories.id", ondelete="CASCADE"), nullable=False, index=True),
    )
    score: int = Field(
        default=50,
        sa_column=Column(SmallInteger, nullable=False, default=50, server_default=text("50")),
    )
    is_favourite: bool = Field(
        default=False,
        sa_column=Column(Boolean, nullable=False, default=False, server_default=text("false")),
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
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            onupdate=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            nullable=False,
        ),
    )

    user: Optional["User"] = Relationship(back_populates="category_preferences")
    category: Optional["Category"] = Relationship()

    @property
    def hide(self) -> bool:
        """Backward-compatible inverse of `is_favourite` for legacy Opinion consumers."""
        return not self.is_favourite
