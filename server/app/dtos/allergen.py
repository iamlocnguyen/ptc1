"""Pydantic DTOs for `allergens` (Table 3.34)."""
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field


class AllergenResponse(BaseModel):
    id: int
    code: str = Field(..., max_length=40)
    name: str = Field(..., max_length=100)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
