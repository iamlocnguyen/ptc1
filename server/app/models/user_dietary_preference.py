"""ORM model for `user_dietary_preferences` (Table 3.39)."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, func
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.dietary_type import DietaryType
    from server.app.models.user import User


class UserDietaryPreference(Base, table=True):
    """Many-to-many junction table between users and dietary types."""

    __tablename__ = "user_dietary_preferences"

    user_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    )
    dietary_type_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("dietary_types.id", ondelete="CASCADE"), primary_key=True),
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

    user: Optional["User"] = Relationship(back_populates="dietary_links")
    dietary_type: Optional["DietaryType"] = Relationship()
