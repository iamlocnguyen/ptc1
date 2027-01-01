"""ORM model for `context_rule_categories` (Table 3.45)."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, func
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.category import Category
    from server.app.models.context_rule import ContextRule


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
