"""ORM models for allergens and user allergies (`allergens`, `ingredient_allergens`, `user_allergies`, `user_allergens`)."""
from datetime import datetime, timezone
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, Identity, String, func
from sqlmodel import Field, Relationship

from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.ingredient import Ingredient
    from server.app.models.user import User


class Allergen(Base, table=True):
    """Master catalog of food allergen groups (e.g., seafood, peanut, dairy, egg)."""

    __tablename__ = "allergens"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    code: str = Field(
        sa_column=Column(String(40), nullable=False, unique=True, index=True),
    )
    name: str = Field(
        sa_column=Column(String(100), nullable=False),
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

    ingredient_links: List["IngredientAllergen"] = Relationship(
        back_populates="allergen",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )


class IngredientAllergen(Base, table=True):
    """Many-to-many junction table mapping ingredients to allergen groups."""

    __tablename__ = "ingredient_allergens"

    ingredient_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("ingredients.id", ondelete="CASCADE"), primary_key=True),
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

    ingredient: Optional["Ingredient"] = Relationship(back_populates="allergen_links")
    allergen: Optional["Allergen"] = Relationship(back_populates="ingredient_links")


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
