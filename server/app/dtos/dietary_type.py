"""Pydantic DTOs for `dietary_types` (Table 3.38)."""
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class DietaryTypeResponse(BaseModel):
    id: int
    code: str = Field(..., max_length=50)
    name: str = Field(..., max_length=100)
    description: Optional[str] = None
    is_strict: bool = False
    is_active: bool = True
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
