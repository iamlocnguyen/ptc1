from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class OpinionBase(BaseModel):
    category_id: int = Field(..., gt=0)
    hide: bool = Field(False)


class OpinionCreate(OpinionBase):
    hide: bool = Field(True)


class OpinionIncrementRequest(BaseModel):
    category_id: int = Field(..., gt=0)
    delta: int = Field(default=1, ge=1, le=10)
    hide: bool = Field(default=False)


class OpinionResponse(BaseModel):
    id: int
    user_id: int
    category_id: int
    hide: bool
    score: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
