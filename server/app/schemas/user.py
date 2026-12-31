"""Pydantic schemas for user authentication, registration, password change, and account deletion."""
from datetime import datetime
import re
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_EMAIL_RE = re.compile(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$")
_PHONE_RE = re.compile(r"^0[0-9]{9}$")


def validate_password_strength(password: str) -> str:
    """Validate password rules per Table 3.56: 8..64 characters containing both letters and digits."""
    if len(password) < 8 or len(password) > 64:
        raise ValueError("Mật khẩu chưa đủ yêu cầu (từ 8 đến 64 ký tự, gồm cả chữ và số).")
    if not any(ch.isalpha() for ch in password) or not any(ch.isdigit() for ch in password):
        raise ValueError("Mật khẩu chưa đủ yêu cầu (phải chứa cả chữ cái và chữ số).")
    return password


class UserRegister(BaseModel):
    """Registration payload with email, strong password, optional phone, and policy consent."""

    email: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=8, max_length=64)
    confirm_password: Optional[str] = Field(None)
    full_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=20)
    accepted_terms: bool = Field(
        default=True,
        description="Must be True to confirm agreement with Terms of Use and Privacy Policy.",
    )

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        cleaned = v.strip().lower()
        if not _EMAIL_RE.match(cleaned):
            raise ValueError("Email không hợp lệ.")
        return cleaned

    @field_validator("password")
    @classmethod
    def check_password(cls, v: str) -> str:
        return validate_password_strength(v)

    @field_validator("phone")
    @classmethod
    def validate_phone_format(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if not cleaned:
            return None
        if not _PHONE_RE.match(cleaned):
            raise ValueError("Số điện thoại không hợp lệ (gồm 10 chữ số, bắt đầu bằng 0).")
        return cleaned

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        cleaned = v.strip()
        if len(cleaned) > 255:
            raise ValueError("Họ tên quá dài.")
        return cleaned or None

    @model_validator(mode="after")
    def verify_constraints(self) -> "UserRegister":
        if not self.accepted_terms:
            raise ValueError("Bạn cần đồng ý để tạo tài khoản.")
        if self.confirm_password is not None and self.confirm_password != self.password:
            raise ValueError("Mật khẩu xác nhận không trùng khớp với mật khẩu đã nhập.")
        return self


class UserLogin(BaseModel):
    """Login payload."""

    email: str = Field(...)
    password: str = Field(...)

    @field_validator("email")
    @classmethod
    def clean_login_email(cls, v: str) -> str:
        return v.strip().lower()


class ChangePasswordRequest(BaseModel):
    """Payload to change the authenticated user's password and revoke other sessions."""

    current_password: str = Field(..., min_length=1)
    new_password: str = Field(..., min_length=8, max_length=64)
    confirm_new_password: Optional[str] = Field(None)

    @field_validator("new_password")
    @classmethod
    def check_new_password(cls, v: str) -> str:
        return validate_password_strength(v)

    @model_validator(mode="after")
    def check_match(self) -> "ChangePasswordRequest":
        if self.confirm_new_password is not None and self.confirm_new_password != self.new_password:
            raise ValueError("Mật khẩu xác nhận không trùng khớp.")
        return self


class DeleteAccountRequest(BaseModel):
    """Password confirmation payload required before deleting a user account (FR-U04)."""

    password: str = Field(..., min_length=1)


class UserResponse(BaseModel):
    """Response returned on user registration."""

    id: int = Field(...)
    email: str = Field(...)
    full_name: Optional[str] = Field(None)
    phone: Optional[str] = Field(None)
    avatar_url: Optional[str] = Field(None)
    consent_at: Optional[datetime] = Field(None)
    created_at: datetime = Field(...)
    session_id: Optional[str] = Field(None)
    role: str = Field("user")
    message: Optional[str] = Field("User registered successfully")
    data: Optional[dict] = Field(None)

    model_config = ConfigDict(from_attributes=True)
