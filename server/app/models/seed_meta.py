"""ORM model for seed version tracking (`seed_meta`)."""
from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, Column, DateTime, Integer, String, func
from sqlmodel import Field

from server.app.dbs.base import Base


class SeedMeta(Base, table=True):
    """Tracks applied seed data versions to prevent duplicate seeding."""

    __tablename__ = "seed_meta"
    __table_args__ = (
        CheckConstraint("version >= 1", name="ck_seed_meta_version"),
    )

    key: str = Field(
        sa_column=Column(String(100), primary_key=True),
    )
    version: int = Field(
        default=1,
        sa_column=Column(Integer, nullable=False, default=1),
    )
    applied_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            nullable=False,
        ),
    )
