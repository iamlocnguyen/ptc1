"""ORM model for `dietary_types` (Table 3.38)."""
from datetime import datetime, timezone
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Boolean, Column, DateTime, Identity, String, Text, func, text
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.dish_dietary_type import DishDietaryType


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
