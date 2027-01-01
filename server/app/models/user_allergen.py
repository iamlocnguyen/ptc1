"""ORM model for `user_allergens` (Table 3.37)."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, func
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.allergen import Allergen
    from server.app.models.user import User


class UserAllergen(Base, table=True):
    """Many-to-many table storing allergen groups a user must avoid."""

    __tablename__ = "user_allergens"

    user_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
    )
    allergen_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("allergens.id", ondelete="CASCADE"), primary_key=True),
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

    user: Optional["User"] = Relationship(back_populates="allergen_links")
    allergen: Optional["Allergen"] = Relationship()
