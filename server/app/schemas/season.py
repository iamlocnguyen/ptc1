from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class SeasonBase(BaseModel):
    code: str = Field(..., max_length=20)
    name: str = Field(..., max_length=50)
    description: Optional[str] = Field(None, max_length=255)
    start_date: Optional[str] = Field(
        None,
        max_length=5,
        pattern=r"^(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$",
    )
    end_date: Optional[str] = Field(
        None,
        max_length=5,
        pattern=r"^(0[1-9]|1[0-2])-(0[1-9]|[12][0-9]|3[01])$",
    )
    sort_order: int = Field(0, ge=0)
    is_active: bool = Field(True)


class SeasonResponse(SeasonBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
