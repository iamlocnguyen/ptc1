import uuid
from typing import Dict, Optional
from pydantic import BaseModel, Field

from server.app.typedefs.common import JsonPrimitive


class LoginRequest(BaseModel):
    email: str = Field(..., description="Email đăng nhập", examples=["user@example.com"])
    password: str = Field(..., description="Mật khẩu", examples=["SecretPass123"])


class RoleLoginResponse(BaseModel):
    message: str = Field("Login successful", description="Thông báo đăng nhập")
    role: str = Field(..., description="Vai trò tài khoản (user, admin)")
    session_id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
        description="Mã định danh phiên làm việc (Session ID)",
        examples=["4a8c9e2b1f0d4b8e9a1c2d3e4f5a6b7c"],
    )
    id: Optional[int] = Field(None, description="ID của tài khoản")
    email: Optional[str] = Field(None, description="Email tài khoản")
    full_name: Optional[str] = Field(None, description="Họ và tên")
    data: Dict[str, JsonPrimitive] = Field(..., description="Thông tin chi tiết của tài khoản đã đăng nhập")
