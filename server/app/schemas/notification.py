from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class NotificationBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=200, description="Tiêu đề thông báo")
    message: str = Field(..., min_length=1, description="Nội dung thông báo")
    is_active: bool = Field(True, description="Trạng thái kích hoạt thông báo")

    @field_validator("title")
    @classmethod
    def normalize_title(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Tiêu đề thông báo không được để trống.")
        return v

    @field_validator("message")
    @classmethod
    def normalize_message(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Nội dung thông báo không được để trống.")
        return v


class NotificationCreate(NotificationBase):
    pass


class NotificationUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=1, max_length=200, description="Tiêu đề thông báo")
    message: Optional[str] = Field(None, min_length=1, description="Nội dung thông báo")
    is_active: Optional[bool] = Field(None, description="Trạng thái kích hoạt")

    @field_validator("title")
    @classmethod
    def normalize_title(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Tiêu đề thông báo không được để trống.")
            return v
        return None

    @field_validator("message")
    @classmethod
    def normalize_message(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if not v:
                raise ValueError("Nội dung thông báo không được để trống.")
            return v
        return None


class NotificationResponse(NotificationBase):
    id: int
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
