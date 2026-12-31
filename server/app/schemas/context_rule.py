from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator


class ContextRuleBase(BaseModel):
    rule_code: str = Field(..., min_length=1, max_length=100)
    rule_name: str = Field(..., min_length=1, max_length=255)
    weather_condition: str = Field(default="", max_length=100)
    min_temp: Optional[float] = Field(None, ge=-50.0, le=60.0)
    max_temp: Optional[float] = Field(None, ge=-50.0, le=60.0)
    meal_type_id: Optional[int] = Field(None, ge=1)
    priority: int = Field(0)
    suggested_tags: List[str] = Field(default_factory=list)
    suggested_categories: Optional[str] = Field(None, max_length=255)
    user_intent: Optional[str] = None
    is_active: bool = True

    @model_validator(mode="after")
    def validate_temp_range(self) -> "ContextRuleBase":
        if self.min_temp is not None and self.max_temp is not None and self.min_temp > self.max_temp:
            raise ValueError("min_temp phải nhỏ hơn hoặc bằng max_temp.")
        return self


class ContextRuleCreate(ContextRuleBase):
    pass


class ContextRuleUpdate(BaseModel):
    rule_code: Optional[str] = Field(None, min_length=1, max_length=100)
    rule_name: Optional[str] = Field(None, min_length=1, max_length=255)
    weather_condition: Optional[str] = Field(None, min_length=1, max_length=100)
    min_temp: Optional[float] = Field(None, ge=-50.0, le=60.0)
    max_temp: Optional[float] = Field(None, ge=-50.0, le=60.0)
    meal_type_id: Optional[int] = Field(None, ge=1)
    suggested_tags: Optional[List[str]] = None
    suggested_categories: Optional[str] = Field(None, max_length=255)
    user_intent: Optional[str] = None
    is_active: Optional[bool] = None


class ContextRuleResponse(ContextRuleBase):
    id: int
    meal_period: str = ""
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
