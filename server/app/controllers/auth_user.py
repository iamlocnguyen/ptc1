"""Authentication endpoints for end users: register, login, change password, delete account."""
from typing import Dict

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from server.app.core.auth import AuthPrincipal, create_auth_session, require_user
from server.app.core.rate_limit import auth_rate_limiter
from server.app.db.session import get_db
from server.app.schemas.common import RoleLoginResponse
from server.app.schemas.user import (
    ChangePasswordRequest,
    DeleteAccountRequest,
    UserLogin,
    UserRegister,
    UserResponse,
)
from server.app.services.auth.user_service import UserService

router = APIRouter()


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
def register_user(
    request: Request,
    user_in: UserRegister,
    db: Session = Depends(get_db),
) -> UserResponse:
    """Register a new user account with policy consent and issue a session token."""
    auth_rate_limiter.check(request, "auth_user_register")
    existing_user = UserService.get_user_by_email(db, user_in.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email không hợp lệ hoặc đã được sử dụng.",
        )
    user = UserService.create_user(db=db, user_in=user_in)
    session_id = create_auth_session(db=db, actor_type="user", actor_id=int(user.id or 0))
    return UserResponse(
        id=int(user.id or 0),
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        avatar_url=user.avatar_url,
        consent_at=user.consent_at,
        created_at=user.created_at,
        session_id=session_id,
        role="user",
        message="User registered successfully",
        data=None,
    )


@router.post(
    "/login",
    response_model=RoleLoginResponse,
    status_code=status.HTTP_200_OK,
)
def login_user(
    request: Request,
    user_in: UserLogin,
    db: Session = Depends(get_db),
) -> RoleLoginResponse:
    """Authenticate a user with brute-force lockout protection and issue a bearer session token."""
    auth_rate_limiter.check(request, "auth_user_login")
    user = UserService.authenticate_user(db=db, email=user_in.email, password=user_in.password)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Email hoặc mật khẩu không đúng.",
        )
    if (user.status or "ACTIVE").upper() in ("BANNED", "INACTIVE"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản của bạn đã bị khóa hoặc tạm ngừng hoạt động.",
        )
    user_dict = {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "phone": user.phone,
        "avatar_url": user.avatar_url,
        "created_at": user.created_at.isoformat(),
    }
    session_token = create_auth_session(db=db, actor_type="user", actor_id=int(user.id or 0))
    return RoleLoginResponse(
        message="User login successful",
        role="user",
        session_id=session_token,
        id=int(user.id or 0),
        email=user.email,
        full_name=user.full_name,
        data=user_dict,
    )


@router.post(
    "/change-password",
    status_code=status.HTTP_200_OK,
)
def change_password(
    payload: ChangePasswordRequest,
    principal: AuthPrincipal = Depends(require_user),
    db: Session = Depends(get_db),
) -> Dict[str, object]:
    """Change the current user's password and revoke all other active sessions (FR-U04)."""
    revoked_count = UserService.change_password(
        db=db,
        user_id=principal.actor_id,
        current_password=payload.current_password,
        new_password=payload.new_password,
        keep_session_id=principal.session_id,
    )
    return {
        "message": "Đã đổi mật khẩu thành công và đăng xuất các phiên khác.",
        "revoked_other_sessions": revoked_count,
    }


@router.delete(
    "/account",
    status_code=status.HTTP_200_OK,
)
def delete_own_account(
    payload: DeleteAccountRequest,
    principal: AuthPrincipal = Depends(require_user),
    db: Session = Depends(get_db),
) -> Dict[str, str]:
    """Permanently delete the authenticated user's account after password confirmation (FR-U04)."""
    UserService.delete_account(db=db, user_id=principal.actor_id, password=payload.password)
    return {"message": "Đã xóa tài khoản và toàn bộ dữ liệu cá nhân liên quan."}
