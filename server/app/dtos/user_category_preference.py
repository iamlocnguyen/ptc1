"""Pydantic DTOs for `user_category_preferences` (Table 3.49)."""
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class UserCategoryPreferenceBase(BaseModel):
    category_id: int = Field(..., gt=0)
    is_favourite: bool = Field(False)


class UserCategoryPreferenceUpsert(UserCategoryPreferenceBase):
    pass


class UserCategoryPreferenceIncrementRequest(BaseModel):
    category_id: int = Field(..., gt=0)
    delta: int = Field(default=1, ge=1, le=10)


class UserCategoryPreferenceResponse(BaseModel):
    id: int
    user_id: int
    category_id: int
    score: int = Field(50, ge=0, le=100)
    is_favourite: bool = Field(False)
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
