from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from server.app.core.auth import create_auth_session
from server.app.db.session import get_db
from server.app.schemas.admin import AdminLogin
from server.app.schemas.common import RoleLoginResponse
from server.app.services.admin_service import AdminService
from server.app.core.rate_limit import auth_rate_limiter

router = APIRouter()


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/auth/admin/login
# Headers:
#   Content-Type: application/json
# Đầu vào (Body raw JSON):
# {
#   "email": "admin@example.com",  // string (bắt buộc)
#   "password": "admin123"         // string (bắt buộc)
# }
# Status Code gợi ý:
#   - 200 OK                   : Đăng nhập quản trị viên thành công
#   - 401 Unauthorized         : Sai email hoặc mật khẩu
#   - 422 Unprocessable Content: Thiếu email hoặc mật khẩu
@router.post(
    "/login",
    response_model=RoleLoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Đăng nhập tài khoản Admin",
    description="Kiểm tra email và mật khẩu trong bảng admins.",
)
def login_admin(
    request: Request,
    admin_in: AdminLogin,
    db: Session = Depends(get_db),
) -> RoleLoginResponse:
    # 0. Giới hạn tần suất đăng nhập chống brute-force mật khẩu quản trị
    auth_rate_limiter.check(request, "auth_admin_login")
    # 1. Gọi service xác thực thông tin đăng nhập admin
    admin = AdminService.authenticate_admin(db=db, email=admin_in.email, password=admin_in.password)
    # 2. Kiểm tra nếu thông tin đăng nhập không hợp lệ
    if not admin:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    # 3. Chuẩn bị dữ liệu thông tin quản trị viên trả về
    admin_dict = {
        "id": admin.id,
        "email": admin.email,
        "full_name": admin.full_name,
        "is_active": admin.is_active,
        "created_at": admin.created_at.isoformat(),
    }
    # 4. Persist session token in auth_sessions and return it to client
    session_token = create_auth_session(db=db, actor_type="admin", actor_id=int(admin.id or 0))
    return RoleLoginResponse(
        message="Admin login successful",
        role="admin",
        session_id=session_token,
        id=admin.id,
        email=admin.email,
        full_name=admin.full_name,
        data=admin_dict,
    )
