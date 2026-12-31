"""ORM models for dietary types (`dietary_types`, `user_dietary_preferences`, `dish_dietary_types`)."""
from datetime import datetime, timezone
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Column, DateTime, ForeignKey, Identity, String, Text, func, text
from sqlmodel import Field, Relationship

from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.dish import Dish
    from server.app.models.user import User


class DietaryType(Base, table=True):
    """Catalog of dietary regimes (strict regimes exclude non-matching dishes)."""

    __tablename__ = "dietary_types"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    code: str = Field(
        sa_column=Column(String(50), nullable=False, unique=True, index=True),
    )
    name: str = Field(
        sa_column=Column(String(100), nullable=False),
    )
    description: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    is_strict: bool = Field(
        default=False,
        sa_column=Column(Boolean, nullable=False, default=False, server_default=text("false")),
    )
    is_active: bool = Field(
        default=True,
        sa_column=Column(Boolean, nullable=False, default=True, server_default=text("true")),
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

    dish_links: List["DishDietaryType"] = Relationship(
        back_populates="dietary_type",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )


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


class DishDietaryType(Base, table=True):
    """Many-to-many junction table between dishes and dietary types."""

    __tablename__ = "dish_dietary_types"

    dish_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("dishes.id", ondelete="CASCADE"), primary_key=True),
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

    dish: Optional["Dish"] = Relationship(back_populates="dietary_links")
    dietary_type: Optional["DietaryType"] = Relationship(back_populates="dish_links")
