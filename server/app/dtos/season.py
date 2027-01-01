from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class SeasonBase(BaseModel):
    code: str = Field(..., max_length=30)
    name: str = Field(..., max_length=50)
    start_month: Optional[int] = Field(None, ge=1, le=12)
    end_month: Optional[int] = Field(None, ge=1, le=12)


class SeasonResponse(SeasonBase):
    id: int

    model_config = ConfigDict(from_attributes=True)
