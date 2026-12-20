import uuid
from typing import Dict, Optional
from pydantic import BaseModel, Field

from server.app.typedefs.common import JsonPrimitive


class LoginRequest(BaseModel):
    email: str = Field(..., )
    password: str = Field(..., )


class RoleLoginResponse(BaseModel):
    message: str = Field("Login successful")
    role: str = Field(...)
    session_id: str = Field(
        default_factory=lambda: uuid.uuid4().hex,
    )
    id: Optional[int] = Field(None)
    email: Optional[str] = Field(None)
    full_name: Optional[str] = Field(None)
    data: Dict[str, JsonPrimitive] = Field(...)
