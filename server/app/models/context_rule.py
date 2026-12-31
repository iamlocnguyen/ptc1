"""ORM models for context rules (`context_rules`, `context_rule_categories`, `context_rule_tags`)."""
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

from server.app.db.base import Base

if TYPE_CHECKING:
    from server.app.models.category import Category
    from server.app.models.meal_type import MealType
    from server.app.models.tag import Tag
    from server.app.models.weather_label import WeatherLabel


class ContextRuleCategory(Base, table=True):
    """Many-to-many junction table linking context rules to prioritized categories."""

    __tablename__ = "context_rule_categories"

    rule_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("context_rules.id", ondelete="CASCADE"), primary_key=True),
    )
    category_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("categories.id", ondelete="CASCADE"), primary_key=True),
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

    rule: Optional["ContextRule"] = Relationship(back_populates="category_links")
    category: Optional["Category"] = Relationship()


class ContextRuleTag(Base, table=True):
    """Many-to-many junction table linking context rules to prioritized dish tags."""

    __tablename__ = "context_rule_tags"

    rule_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("context_rules.id", ondelete="CASCADE"), primary_key=True),
    )
    tag_id: int = Field(
        sa_column=Column(BigInteger, ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True),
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

    rule: Optional["ContextRule"] = Relationship(back_populates="tag_links")
    tag: Optional["Tag"] = Relationship()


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
