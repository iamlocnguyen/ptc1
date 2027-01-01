"""ORM model for `user_allergies` (Table 3.36)."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, func
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.ingredient import Ingredient
    from server.app.models.user import User


class UserAllergy(Base, table=True):
    """Many-to-many table storing specific ingredients a user is allergic to."""

    __tablename__ = "user_allergies"

    user_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    )
    ingredient_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True),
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

    user: Optional["User"] = Relationship(back_populates="allergy_links")
    ingredient: Optional["Ingredient"] = Relationship()
