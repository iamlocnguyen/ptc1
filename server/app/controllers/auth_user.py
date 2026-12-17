from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from server.app.core.auth import create_auth_session
from server.app.db.session import get_db
from server.app.schemas.user import UserRegister, UserLogin, UserResponse
from server.app.schemas.common import RoleLoginResponse
from server.app.services.user_service import UserService
from server.app.core.rate_limit import auth_rate_limiter

router = APIRouter()


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/auth/user/register
# Headers:
#   Content-Type: application/json
# Đầu vào (Body raw JSON):
# {
#   "email": "khachhang@example.com",     // string (bắt buộc, email hợp lệ)
#   "password": "user123",                 // string (bắt buộc, tối thiểu 6 ký tự)
#   "confirm_password": "user123",         // string (bắt buộc, khớp với password)
#   "full_name": "Nguyễn Văn A",           // string (tuỳ chọn)
#   "phone": "0987654321"                  // string (tuỳ chọn, đúng định dạng SĐT)
# }
# Status Code gợi ý:
#   - 201 Created              : Đăng ký tài khoản thành công
#   - 400 Bad Request          : Email đã được sử dụng hoặc confirm_password không khớp
#   - 422 Unprocessable Content: Thiếu trường bắt buộc hoặc sai định dạng dữ liệu
@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Đăng ký tài khoản User",
    description="Nhận thông tin đăng ký người dùng thông thường và lưu vào bảng users.",
)
def register_user(
    request: Request,
    user_in: UserRegister,
    db: Session = Depends(get_db),
) -> UserResponse:
    # 0. Giới hạn tần suất thao tác chống spam / brute-force
    auth_rate_limiter.check(request, "auth_user_register")
    # 1. Kiểm tra xem email đã được đăng ký trước đó hay chưa
    existing_user = UserService.get_user_by_email(db, user_in.email)
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered for user",
        )
    # 2. Tạo tài khoản người dùng mới
    user = UserService.create_user(db=db, user_in=user_in)
    session_id = create_auth_session(db=db, actor_type="user", actor_id=int(user.id or 0))
    return UserResponse(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        phone=user.phone,
        avatar_url=user.avatar_url,
        created_at=user.created_at,
        session_id=session_id,
        role="user",
        message="User registered successfully",
        data=None,
    )


# [POSTMAN GUIDE]
# POST http://localhost:8001/api/v1/auth/user/login
# Headers:
#   Content-Type: application/json
# Đầu vào (Body raw JSON):
# {
#   "email": "khachhang@example.com",  // string (bắt buộc)
#   "password": "user123"              // string (bắt buộc)
# }
# Status Code gợi ý:
#   - 200 OK                   : Đăng nhập thành công, trả về session_id và thông tin user
#   - 401 Unauthorized         : Sai email hoặc mật khẩu
#   - 422 Unprocessable Content: Thiếu trường bắt buộc (email hoặc password)
@router.post(
    "/login",
    response_model=RoleLoginResponse,
    status_code=status.HTTP_200_OK,
    summary="Đăng nhập tài khoản User",
    description="Kiểm tra email và mật khẩu trong bảng users.",
)
def login_user(
    request: Request,
    user_in: UserLogin,
    db: Session = Depends(get_db),
) -> RoleLoginResponse:
    # 0. Giới hạn tần suất đăng nhập chống brute-force mật khẩu
    auth_rate_limiter.check(request, "auth_user_login")
    # 1. Xác thực email và mật khẩu người dùng
    user = UserService.authenticate_user(db=db, email=user_in.email, password=user_in.password)
    # 2. Xử lý trường hợp sai thông tin đăng nhập
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
        )
    if getattr(user, "status", "active") == "banned":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Tài khoản của bạn đã bị khóa bởi quản trị viên.",
        )
    # 3. Đóng gói dữ liệu hồ sơ người dùng
    user_dict = {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "phone": user.phone,
        "avatar_url": user.avatar_url,
        "created_at": user.created_at.isoformat(),
    }
    # 4. Persist session token in auth_sessions and return login payload
    session_token = create_auth_session(db=db, actor_type="user", actor_id=int(user.id or 0))
    return RoleLoginResponse(
        message="User login successful",
        role="user",
        session_id=session_token,
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        data=user_dict,
    )
