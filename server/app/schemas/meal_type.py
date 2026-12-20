from datetime import datetime, time
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class MealTypeBase(BaseModel):
    code: str = Field(..., min_length=1, max_length=30)
    name: str = Field(..., min_length=1, max_length=100)
    description: Optional[str] = Field(None, max_length=500)
    start_time: Optional[time] = Field(None)
    end_time: Optional[time] = Field(None)
    sort_order: int = Field(0, ge=0)
    is_active: bool = Field(True)

    @field_validator("code")
    @classmethod
    def validate_code(cls, v: str) -> str:
        v = v.strip().lower()
        if not v:
            raise ValueError("Mã bữa ăn không được để trống.")
        return v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Tên bữa ăn không được để trống.")
        return v


class MealTypeCreate(MealTypeBase):
    pass


class MealTypeResponse(MealTypeBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
