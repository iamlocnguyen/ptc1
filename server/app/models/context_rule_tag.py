"""ORM model for `context_rule_tags` (Table 3.46)."""
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from sqlalchemy import BigInteger, Column, DateTime, ForeignKey, func
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.context_rule import ContextRule
    from server.app.models.tag import Tag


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
