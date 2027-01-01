"""ORM model for ingredient groups (`ingredient_groups`)."""
from datetime import datetime, timezone
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Column, DateTime, Identity, SmallInteger, String, Text, func, text
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.ingredient import Ingredient


class IngredientGroup(Base, table=True):
    """Master catalog of ingredient groups."""

    __tablename__ = "ingredient_groups"

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    name: str = Field(
        sa_column=Column(String(100), nullable=False, unique=True),
    )
    description: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    display_order: int = Field(
        default=0,
        sa_column=Column(SmallInteger, nullable=False, default=0, server_default=text("0")),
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

    ingredients: List["Ingredient"] = Relationship(
        back_populates="group",
        sa_relationship_kwargs={"passive_deletes": True},
    )
