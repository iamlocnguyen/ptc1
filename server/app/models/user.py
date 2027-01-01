"""ORM model for end users (`users`) with health profile and consent timestamps."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import List, Optional, TYPE_CHECKING

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    Identity,
    Numeric,
    SmallInteger,
    String,
    Text,
    func,
    text,
)
from sqlmodel import Field, Relationship

from server.app.dbs.base import Base

if TYPE_CHECKING:
    from server.app.models.user_allergen import UserAllergen
    from server.app.models.user_allergy import UserAllergy
    from server.app.models.user_category_preference import UserCategoryPreference
    from server.app.models.user_dietary_preference import UserDietaryPreference


class User(Base, table=True):
    """End-user account table including body metrics, nutrition goals, and data-consent timestamps."""

    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint(
            "phone IS NULL OR phone ~ '^0[0-9]{9}$'",
            name="ck_users_phone_format",
        ),
        CheckConstraint(
            "height_cm IS NULL OR (height_cm >= 50 AND height_cm <= 250)",
            name="ck_users_height",
        ),
        CheckConstraint(
            "weight_kg IS NULL OR (weight_kg >= 20 AND weight_kg <= 300)",
            name="ck_users_weight",
        ),
        CheckConstraint(
            "gender IS NULL OR gender IN ('MALE', 'FEMALE', 'OTHER')",
            name="ck_users_gender",
        ),
        CheckConstraint(
            "birth_year IS NULL OR (birth_year >= 1900 AND birth_year <= 2100)",
            name="ck_users_birth_year",
        ),
        CheckConstraint(
            "activity_level IS NULL OR activity_level IN ('LOW', 'MODERATE', 'HIGH', 'VERY_HIGH')",
            name="ck_users_activity_level",
        ),
        CheckConstraint(
            "target_goal IS NULL OR target_goal IN ('MAINTAIN_WEIGHT', 'LOSE_WEIGHT', 'GAIN_WEIGHT', 'HEALTHY_EATING')",
            name="ck_users_target_goal",
        ),
        CheckConstraint(
            "budget_range IS NULL OR budget_range IN ('LOW', 'MEDIUM', 'HIGH', 'UNLIMITED')",
            name="ck_users_budget_range",
        ),
        CheckConstraint(
            "status IN ('ACTIVE', 'INACTIVE', 'BANNED')",
            name="ck_users_status",
        ),
    )

    id: Optional[int] = Field(
        default=None,
        sa_column=Column(BigInteger, Identity(always=True), primary_key=True),
    )
    email: str = Field(
        sa_column=Column(String(255), nullable=False, unique=True, index=True),
    )
    hashed_password: str = Field(
        sa_column=Column(String(255), nullable=False),
    )
    failed_login_count: int = Field(
        default=0,
        sa_column=Column(SmallInteger, nullable=False, default=0, server_default=text("0")),
    )
    locked_until: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    full_name: Optional[str] = Field(
        default=None,
        sa_column=Column(String(255), nullable=True),
    )
    phone: Optional[str] = Field(
        default=None,
        sa_column=Column(String(20), nullable=True),
    )
    avatar_url: Optional[str] = Field(
        default=None,
        sa_column=Column(Text, nullable=True),
    )
    height_cm: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(Numeric(5, 2), nullable=True),
    )
    weight_kg: Optional[Decimal] = Field(
        default=None,
        sa_column=Column(Numeric(5, 2), nullable=True),
    )
    gender: Optional[str] = Field(
        default=None,
        sa_column=Column(String(20), nullable=True),
    )
    birth_year: Optional[int] = Field(
        default=None,
        sa_column=Column(SmallInteger, nullable=True),
    )
    activity_level: Optional[str] = Field(
        default=None,
        sa_column=Column(String(20), nullable=True),
    )
    target_goal: Optional[str] = Field(
        default=None,
        sa_column=Column(String(30), nullable=True),
    )
    budget_range: Optional[str] = Field(
        default=None,
        sa_column=Column(String(20), nullable=True),
    )
    status: str = Field(
        default="ACTIVE",
        sa_column=Column(String(20), nullable=False, default="ACTIVE", server_default=text("'ACTIVE'")),
    )
    onboarded_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
    )
    consent_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            nullable=False,
        ),
    )
    health_consent_at: Optional[datetime] = Field(
        default=None,
        sa_column=Column(DateTime(timezone=True), nullable=True),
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
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        sa_column=Column(
            DateTime(timezone=True),
            default=lambda: datetime.now(timezone.utc),
            onupdate=lambda: datetime.now(timezone.utc),
            server_default=func.now(),
            nullable=False,
        ),
    )

    category_preferences: List["UserCategoryPreference"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
    allergy_links: List["UserAllergy"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
    allergen_links: List["UserAllergen"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )
    dietary_links: List["UserDietaryPreference"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan", "passive_deletes": True},
    )

    @property
    def user_id(self) -> int:
        """Backward-compatible alias for UserProfileResponse."""
        return self.id  # type: ignore[return-value]

    @property
    def is_onboarded(self) -> bool:
        """True when the user has completed the initial profile survey."""
        return self.onboarded_at is not None

    @property
    def opinions(self) -> List["UserCategoryPreference"]:
        """Backward-compatible alias for category_preferences."""
        return self.category_preferences

    @property
    def options(self) -> List["UserCategoryPreference"]:
        """Backward-compatible alias for category_preferences."""
        return self.category_preferences

    @property
    def favorite_category_ids(self) -> List[int]:
        """Category IDs explicitly marked as favourite by the user."""
        return sorted(
            pref.category_id
            for pref in (self.category_preferences or [])
            if pref.is_favourite
        )

    @property
    def spicy_tolerance(self) -> Optional[str]:
        """Deprecated field retained as None for legacy client compatibility."""
        return None

    @property
    def allergies(self) -> List[str]:
        """Flattened list of allergen and ingredient names the user avoids."""
        names: List[str] = []
        seen = set()
        for link in (self.allergen_links or []):
            if link.allergen and link.allergen.name not in seen:
                seen.add(link.allergen.name)
                names.append(link.allergen.name)
        for link in (self.allergy_links or []):
            if link.ingredient and link.ingredient.name not in seen:
                seen.add(link.ingredient.name)
                names.append(link.ingredient.name)
        return names

    @property
    def dietary_preferences(self) -> List[str]:
        """Codes of dietary types selected by the user."""
        return [
            link.dietary_type.code
            for link in (self.dietary_links or [])
            if link.dietary_type is not None
        ]
