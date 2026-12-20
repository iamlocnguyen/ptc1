import re
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class UserRegister(BaseModel):
    email: str = Field(
        ...,
        min_length=3,
        max_length=255,
    )
    password: str = Field(
        ...,
        min_length=6,
        max_length=72,
    )
    confirm_password: Optional[str] = Field(
        None,
    )
    full_name: Optional[str] = Field(
        None,
        max_length=255,
    )
    phone: Optional[str] = Field(
        None,
        max_length=50,
    )

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        v = v.strip().lower()
        email_regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
        if not re.match(email_regex, v):
            raise ValueError("Địa chỉ email không đúng định dạng.")
        return v

    @field_validator("phone")
    @classmethod
    def validate_phone_format(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
        phone_regex = r"^(0|\+84)(3|5|7|8|9)[0-9]{8}$"
        if not re.match(phone_regex, v):
            raise ValueError("Số điện thoại không hợp lệ (phải là 10 chữ số chuẩn Việt Nam).")
        return v

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        v = v.strip()
        return v or None

    @model_validator(mode="after")
    def verify_password_match(self) -> "UserRegister":
        if self.confirm_password is not None and self.confirm_password != self.password:
            raise ValueError("Mật khẩu xác nhận không trùng khớp với mật khẩu đã nhập.")
        return self


class UserLogin(BaseModel):
    email: str = Field(..., )
    password: str = Field(..., )

    @field_validator("email")
    @classmethod
    def clean_login_email(cls, v: str) -> str:
        return v.strip().lower()


class UserResponse(BaseModel):
    id: int = Field(..., )
    email: str = Field(..., )
    full_name: Optional[str] = Field(None)
    phone: Optional[str] = Field(None)
    avatar_url: Optional[str] = Field(None)
    created_at: datetime = Field(...)
    session_id: Optional[str] = Field(None)
    role: str = Field("user")
    message: Optional[str] = Field("User registered successfully")
    data: Optional[dict] = Field(None)

    model_config = ConfigDict(from_attributes=True)
