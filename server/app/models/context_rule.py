"""ORM model for `context_rules` (Table 3.44)."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    SmallInteger,
    String,
    func,
    text,
)
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.context_rule_category import ContextRuleCategory
    from server.app.models.context_rule_tag import ContextRuleTag
    from server.app.models.meal_type import MealType
    from server.app.models.weather_label import WeatherLabel


class ContextRule(Base, table=True):
    """Contextual recommendation rule activated by weather label, meal type, and temperature range."""

    __tablename__ = "context_rules"
    __table_args__ = (
        CheckConstraint(
            "min_temp IS NULL OR max_temp IS NULL OR min_temp <= max_temp",
            name="ck_context_rules_temp_range",
        ),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    rule_code: str = Field(
        sa_column=Column(String(100), nullable=False, unique=True, index=True),
    )
    rule_name: str = Field(
        sa_column=Column(String(255), nullable=False),
    )
    weather_label_id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("weather_labels.id", ondelete="SET NULL"), nullable=True, index=True),
    )
    meal_type_id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, ForeignKey("meal_types.id", ondelete="SET NULL"), nullable=True, index=True),
    )
    min_temp: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(Numeric(5, 2), nullable=True),
    )
    max_temp: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(Numeric(5, 2), nullable=True),
    )
    priority: int = Field(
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

    weather_label_ref: Optional["WeatherLabel"] = Relationship()
    meal_type_ref: Optional["MealType"] = Relationship()
    category_links: List["ContextRuleCategory"] = Relationship(
        back_populates="rule",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
    tag_links: List["ContextRuleTag"] = Relationship(
        back_populates="rule",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )

    @property
    def meal_period(self) -> str:
        return self.meal_type_ref.name if self.meal_type_ref else ""

    @property
    def weather_condition(self) -> str:
        return self.weather_label_ref.name if self.weather_label_ref else ""

    @property
    def suggested_tags(self) -> List[str]:
        return [link.tag.name for link in (self.tag_links or []) if link.tag is not None]

    @property
    def suggested_categories(self) -> Optional[str]:
        names = [link.category.name for link in (self.category_links or []) if link.category is not None]
        return ", ".join(names) if names else None
