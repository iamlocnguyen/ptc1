from datetime import datetime
from typing import Optional, List, Literal
from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator
from server.app.core.url_validation import validate_avatar_url

Gender = Literal["male", "female", "other"]
ActivityLevel = Literal["sedentary", "light", "moderate", "active", "very_active"]
TargetGoal = Literal["maintain", "lose_weight", "gain_muscle", "eat_healthy"]
SpicyTolerance = Literal["none", "mild", "medium", "hot"]
BudgetRange = Literal["budget", "moderate", "premium"]


class UserProfileBase(BaseModel):
    full_name: Optional[str] = Field(None)
    phone: Optional[str] = Field(None, max_length=50)
    avatar_url: Optional[str] = Field(None, max_length=1000)
    height_cm: Optional[float] = Field(None, ge=50.0, le=260.0)
    weight_kg: Optional[float] = Field(None, ge=10.0, le=500.0)
    gender: Optional[Gender] = Field(None)
    birth_year: Optional[int] = Field(None, ge=1920, le=2026)
    activity_level: Optional[ActivityLevel] = Field(
        None
    )
    target_goal: Optional[TargetGoal] = Field(
        None
    )
    favorite_category_ids: List[int] = Field(
        default_factory=list
    )
    dietary_preferences: List[str] = Field(
        default_factory=list,
    )
    spicy_tolerance: Optional[SpicyTolerance] = Field(
        None
    )
    allergies: List[str] = Field(
        default_factory=list
    )
    budget_range: Optional[BudgetRange] = Field(
        None
    )


class UserProfileUpdate(BaseModel):
    full_name: Optional[str] = Field(None)
    phone: Optional[str] = Field(None, max_length=50)
    avatar_url: Optional[str] = Field(None)
    height_cm: Optional[float] = Field(None, ge=50.0, le=260.0)
    weight_kg: Optional[float] = Field(None, ge=10.0, le=500.0)
    gender: Optional[Gender] = Field(None)
    birth_year: Optional[int] = Field(None, ge=1920, le=2026)
    activity_level: Optional[ActivityLevel] = Field(None)
    target_goal: Optional[TargetGoal] = Field(None)
    favorite_category_ids: Optional[List[int]] = Field(None)
    dietary_preferences: Optional[List[str]] = Field(None)
    spicy_tolerance: Optional[SpicyTolerance] = Field(None)
    allergies: Optional[List[str]] = Field(None)
    budget_range: Optional[BudgetRange] = Field(None)
    complete_onboarding: bool = Field(
        False
    )

    @field_validator("avatar_url", mode="before")
    @classmethod
    def check_avatar_url(cls, value: Optional[str]) -> Optional[str]:
        return validate_avatar_url(value)


class UserProfileResponse(UserProfileBase):
    id: int
    user_id: int
    is_onboarded: bool = Field(False)
    onboarded_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def bmi(self) -> Optional[float]:
        """Chỉ số BMI (Body Mass Index) tính động: weight_kg / (height_m ^ 2)."""
        if self.height_cm and self.weight_kg and self.height_cm > 0:
            height_m = self.height_cm / 100.0
            return round(self.weight_kg / (height_m * height_m), 1)
        return None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def bmi_category(self) -> Optional[str]:
        """Phân loại thể trạng theo chuẩn WHO châu Á."""
        val = self.bmi
        if val is None:
            return None
        if val < 18.5:
            return "underweight"  # Gầy / Thiếu cân
        elif val < 23.0:
            return "normal"  # Bình thường / Thể trạng chuẩn
        elif val < 25.0:
            return "overweight"  # Thừa cân / Tiền béo phì
        else:
            return "obese"  # Béo phì

    model_config = ConfigDict(from_attributes=True)
