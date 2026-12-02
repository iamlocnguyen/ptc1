from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING
from sqlalchemy import (
    String,
    DateTime,
    ForeignKey,
    CheckConstraint,
    Index,
    Column,
    func,
)
from sqlmodel import Field, Relationship
from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.user import User
    from server.app.models.restaurant import Restaurant


class UserHistory(Base, table=True):
    """Bảng lưu lịch sử tương tác của người dùng với quán ăn (view, click_route, check_in)."""
    __tablename__ = "user_history"
    __table_args__ = (
        CheckConstraint(
            "action_type IN ('view', 'click_route', 'check_in')",
            name="ck_user_history_action_type",
        ),
        Index("ix_user_history_user_created", "user_id", "created_at"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    user_id: int = Field(
        sa_column=Column(ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False),
    )
    restaurant_id: int = Field(
        sa_column=Column(ForeignKey("restaurants.id", ondelete="CASCADE"), index=True, nullable=False),
    )
    action_type: str = Field(sa_column=Column(String(30), nullable=False))
    weather_label: Optional[str] = Field(default=None, sa_column=Column(String(100), nullable=True))
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            nullable=False,
        ),
    )

    user: Optional["User"] = Relationship()
    restaurant: Optional["Restaurant"] = Relationship()
