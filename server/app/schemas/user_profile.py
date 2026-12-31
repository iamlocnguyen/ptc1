"""Pydantic schemas for user health/preference profile with backward-compatible enum adapters."""
from datetime import datetime
import re
from typing import List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from server.app.core.url_validation import validate_avatar_url

Gender = Literal["MALE", "FEMALE", "OTHER"]
ActivityLevel = Literal["LOW", "MODERATE", "HIGH", "VERY_HIGH"]
TargetGoal = Literal["MAINTAIN_WEIGHT", "LOSE_WEIGHT", "GAIN_WEIGHT", "HEALTHY_EATING"]
BudgetRange = Literal["LOW", "MEDIUM", "HIGH", "UNLIMITED"]

_PHONE_RE = re.compile(r"^0[0-9]{9}$")

_GENDER_ADAPTER = {
    "male": "MALE",
    "nam": "MALE",
    "female": "FEMALE",
    "nu": "FEMALE",
    "nữ": "FEMALE",
    "other": "OTHER",
}

_ACTIVITY_ADAPTER = {
    "sedentary": "LOW",
    "light": "LOW",
    "low": "LOW",
    "moderate": "MODERATE",
    "active": "HIGH",
    "high": "HIGH",
    "very_active": "VERY_HIGH",
    "very_high": "VERY_HIGH",
}

_GOAL_ADAPTER = {
    "maintain": "MAINTAIN_WEIGHT",
    "maintain_weight": "MAINTAIN_WEIGHT",
    "lose_weight": "LOSE_WEIGHT",
    "gain_muscle": "GAIN_WEIGHT",
    "gain_weight": "GAIN_WEIGHT",
    "eat_healthy": "HEALTHY_EATING",
    "healthy_eating": "HEALTHY_EATING",
}

_BUDGET_ADAPTER = {
    "budget": "LOW",
    "low": "LOW",
    "moderate": "MEDIUM",
    "medium": "MEDIUM",
    "high": "HIGH",
    "premium": "UNLIMITED",
    "unlimited": "UNLIMITED",
}


def _adapt_enum(value: object, mapping: dict, field_label: str) -> Optional[str]:
    if value is None:
        return None
    cleaned = str(value).strip().lower()
    if not cleaned:
        return None
    if cleaned in mapping:
        return mapping[cleaned]
    raise ValueError(f"Giá trị {field_label} không hợp lệ: {value}")


class UserProfileBase(BaseModel):
    full_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=20)
    avatar_url: Optional[str] = Field(None, max_length=1000)
    height_cm: Optional[float] = Field(None, ge=50.0, le=250.0)
    weight_kg: Optional[float] = Field(None, ge=20.0, le=300.0)
    gender: Optional[Gender] = Field(None)
    birth_year: Optional[int] = Field(None, ge=1900, le=2100)
    activity_level: Optional[ActivityLevel] = Field(None)
    target_goal: Optional[TargetGoal] = Field(None)
    favorite_category_ids: List[int] = Field(default_factory=list)
    dietary_preferences: List[str] = Field(default_factory=list)
    spicy_tolerance: Optional[str] = Field(None)
    allergies: List[str] = Field(default_factory=list)
    budget_range: Optional[BudgetRange] = Field(None)


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=20)
    avatar_url: Optional[str] = Field(None)
    height_cm: Optional[float] = Field(None, ge=50.0, le=250.0)
    weight_kg: Optional[float] = Field(None, ge=20.0, le=300.0)
    gender: Optional[Gender] = Field(None)
    birth_year: Optional[int] = Field(None, ge=1900, le=2100)
    activity_level: Optional[ActivityLevel] = Field(None)
    target_goal: Optional[TargetGoal] = Field(None)
    favorite_category_ids: Optional[List[int]] = Field(None)
    dietary_preferences: Optional[List[str]] = Field(None)
    dietary_type_ids: Optional[List[int]] = Field(None)
    spicy_tolerance: Optional[str] = Field(None)
    allergies: Optional[List[str]] = Field(None)
    allergen_ids: Optional[List[int]] = Field(None)
    allergy_ingredient_ids: Optional[List[int]] = Field(None)
    budget_range: Optional[BudgetRange] = Field(None)
    health_consent: Optional[bool] = Field(
        None,
        description="Explicit consent for processing sensitive health & allergy data.",
    )
    complete_onboarding: bool = Field(False)

    @field_validator("avatar_url", mode="before")
    @classmethod
    def check_avatar_url(cls, value: Optional[str]) -> Optional[str]:
        return validate_avatar_url(value)

    @field_validator("phone")
    @classmethod
    def check_phone(cls, value: Optional[str]) -> Optional[str]:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if not _PHONE_RE.match(cleaned):
            raise ValueError("Số điện thoại không hợp lệ (gồm 10 chữ số, bắt đầu bằng 0).")
        return cleaned

    @field_validator("birth_year")
    @classmethod
    def check_birth_year_not_future(cls, value: Optional[int]) -> Optional[int]:
        if value is not None and value > datetime.now().year:
            raise ValueError("Năm sinh không hợp lệ.")
        return value

    @field_validator("gender", mode="before")
    @classmethod
    def adapt_gender(cls, value: object) -> Optional[str]:
        return _adapt_enum(value, _GENDER_ADAPTER, "giới tính")

    @field_validator("activity_level", mode="before")
    @classmethod
    def adapt_activity(cls, value: object) -> Optional[str]:
        return _adapt_enum(value, _ACTIVITY_ADAPTER, "mức vận động")

    @field_validator("target_goal", mode="before")
    @classmethod
    def adapt_goal(cls, value: object) -> Optional[str]:
        return _adapt_enum(value, _GOAL_ADAPTER, "mục tiêu dinh dưỡng")

    @field_validator("budget_range", mode="before")
    @classmethod
    def adapt_budget(cls, value: object) -> Optional[str]:
        return _adapt_enum(value, _BUDGET_ADAPTER, "ngân sách")


class UserProfileResponse(UserProfileBase):
    id: int
    user_id: int
    is_onboarded: bool = Field(False)
    onboarded_at: Optional[datetime] = None
    consent_at: Optional[datetime] = None
    health_consent_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def bmi(self) -> Optional[float]:
        """Compute BMI dynamically from height_cm and weight_kg."""
        if self.height_cm and self.weight_kg and self.height_cm > 0:
            height_m = float(self.height_cm) / 100.0
            return round(float(self.weight_kg) / (height_m * height_m), 1)
        return None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def bmi_category(self) -> Optional[str]:
        """Classify BMI according to WHO Asian thresholds."""
        val = self.bmi
        if val is None:
            return None
        if val < 18.5:
            return "underweight"
        if val < 23.0:
            return "normal"
        if val < 25.0:
            return "overweight"
        return "obese"

    model_config = ConfigDict(from_attributes=True)
