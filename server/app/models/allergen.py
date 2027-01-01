"""ORM model for `allergens` (Table 3.34)."""
from datetime import datetime, timezone
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Column, DateTime, Identity, String, func
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.ingredient_allergen import IngredientAllergen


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
