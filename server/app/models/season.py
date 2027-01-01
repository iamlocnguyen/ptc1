"""ORM model for seasons (`seasons`)."""
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, CheckConstraint, Column, Identity, SmallInteger, String
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.ingredient_season import IngredientSeason


class Season(Base, table=True):
    """Normalized 5 seasons catalog (SPRING, SUMMER, AUTUMN, WINTER, ALL_YEAR)."""

    __tablename__ = "seasons"
    __table_args__ = (
        CheckConstraint("start_month IS NULL OR (start_month >= 1 AND start_month <= 12)", name="ck_seasons_start_month"),
        CheckConstraint("end_month IS NULL OR (end_month >= 1 AND end_month <= 12)", name="ck_seasons_end_month"),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    code: str = Field(
        sa_column=Column(String(30), nullable=False, unique=True, index=True),
    )
    name: str = Field(
        sa_column=Column(String(50), nullable=False),
    )
    start_month: Optional[int] = Field(
        default=None,
        sa_column=Column(SmallInteger, nullable=True),
    )
    end_month: Optional[int] = Field(
        default=None,
        sa_column=Column(SmallInteger, nullable=True),
    )

    ingredient_links: List["IngredientSeason"] = Relationship(
        back_populates="season",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
