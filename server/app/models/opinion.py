from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    UniqueConstraint,
    func,
    text,
)
from sqlmodel import Field, Relationship
from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.user import User
    from server.app.models.category import Category


class Opinion(Base, table=True):
    """Bảng lưu điểm quan tâm/sở thích và tùy chọn ẩn/hiện danh mục của người dùng."""

    __tablename__ = "opinion"
    __table_args__ = (
        UniqueConstraint("user_id", "category_id", name="uq_opinion_user_cat"),
        CheckConstraint("score >= 0 AND score <= 100", name="ck_opinion_score_range"),
        Index("ix_opinion_user_hide", "user_id", "hide"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    )
    category_id: int = Field(
        sa_column=Column(ForeignKey("categories.id", ondelete="CASCADE"), index=True, nullable=False),
    )
    hide: bool = Field(
        default=False,
        sa_column=Column(Boolean, default=False, server_default=text("false"), nullable=False),
    )
    score: int = Field(
        default=0,
        sa_column=Column(Integer, default=0, server_default=text("0"), nullable=False),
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

    # --- CÁC QUAN HỆ ORM (RELATIONSHIPS) ---
    user: Optional["User"] = Relationship(back_populates="opinions")
    category: Optional["Category"] = Relationship()
