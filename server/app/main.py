import asyncio
import logging
from contextlib import asynccontextmanager
from typing import AsyncGenerator

import httpx
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse

from server.app.core.auth import purge_expired_sessions
from server.app.core.config import settings
from server.app.core.exceptions import AppException
from server.app.db.init_db import init_database
from server.app.db.session import SessionLocal
from server.app.services.map.map_service import map_service
from server.app.services.auth.user_history_service import UserHistoryService
from server.app.api.router import api_router

logger = logging.getLogger(__name__)

# Bảng tra cứu tên trường dữ liệu sang tiếng Việt thân thiện
FIELD_NAME_MAP = {
    "email": "Email",
    "password": "Mật khẩu",
    "confirm_password": "Xác nhận mật khẩu",
    "full_name": "Họ và tên",
    "phone": "Số điện thoại",
    "username": "Tên đăng nhập",
    "name": "Tên",
    "description": "Mô tả",
    "address": "Địa chỉ",
    "image_url": "Ảnh đại diện / URL ảnh",
    "code": "Mã định danh",
    "display_order": "Thứ tự hiển thị",
    "is_active": "Trạng thái hoạt động",
    "price": "Giá tiền",
    "spicy_level": "Độ cay",
    "calories": "Lượng calo",
    "opening_time": "Giờ mở cửa",
    "closing_time": "Giờ đóng cửa",
    "latitude": "Vĩ độ (latitude)",
    "longitude": "Kinh độ (longitude)",
    "lat": "Vĩ độ (lat)",
    "lon": "Kinh độ (lon)",
    "radius": "Bán kính tìm kiếm",
    "radius_km": "Bán kính tìm kiếm (km)",
    "limit": "Giới hạn số lượng",
    "skip": "Số bản ghi bỏ qua",
    "query": "Từ khóa tìm kiếm",
    "category_id": "Danh mục",
    "meal_type_id": "Bữa ăn",
    "temperature": "Nhiệt độ",
    "weather_condition": "Điều kiện thời tiết",
    "condition_code": "Mã thời tiết",
    "humidity": "Độ ẩm",
    "rating": "Đánh giá sao",
    "height_cm": "Chiều cao",
    "weight_kg": "Cân nặng",
    "birth_year": "Năm sinh",
    "gender": "Giới tính",
    "target_goal": "Mục tiêu dinh dưỡng",
    "activity_level": "Mức độ vận động",
    "spicy_tolerance": "Khẩu vị ăn cay",
    "budget_range": "Khung ngân sách",
    "ingredients": "Nguyên liệu",
    "dietary_tags": "Thẻ ăn kiêng",
    "allergens": "Chất gây dị ứng",
    "service_licenses": "Giấy phép kinh doanh",
    "favorite_category_ids": "Danh mục yêu thích",
    "dietary_preferences": "Chế độ ăn kiêng",
    "allergies": "Thành phần dị ứng",
}


def format_validation_error_message(err: dict) -> str:
    """Chuyển đổi từng lỗi Pydantic thô thành câu thông báo tiếng Việt trực quan, rõ ràng."""
    loc = err.get("loc", ())
    field_key = str(loc[-1]) if loc else ""
    field_label = FIELD_NAME_MAP.get(field_key, field_key)
    err_type = str(err.get("type", ""))
    raw_msg = str(err.get("msg", "")).strip()

    # Bỏ tiền tố lỗi mặc định của Pydantic nếu có
    if raw_msg.startswith("Value error, "):
        return raw_msg[len("Value error, "):].strip()

    if err_type == "missing":
        if field_key:
            return f"Thiếu trường {field_key}"
        return "Thiếu thông tin bắt buộc trong yêu cầu."

    if err_type == "string_too_short":
        min_length = err.get("ctx", {}).get("min_length")
        if min_length:
            return f"Trường '{field_label}' phải có tối thiểu {min_length} ký tự."
        return f"Trường '{field_label}' quá ngắn."

    if err_type == "string_too_long":
        max_length = err.get("ctx", {}).get("max_length")
        if max_length:
            return f"Trường '{field_label}' không được vượt quá {max_length} ký tự."
        return f"Trường '{field_label}' quá dài."

    if "greater_than" in err_type or "less_than" in err_type:
        return f"Trường '{field_label}' có giá trị không hợp lệ ({raw_msg})."

    if field_label:
        return f"Trường '{field_label}': {raw_msg}."
    return raw_msg

async def _history_cleanup_loop(interval_seconds: int = 86400, retention_days: int = 30) -> None:
    """Dọn định kỳ lịch sử tương tác quá hạn mỗi 24 giờ."""
    while True:
        try:
            with SessionLocal() as db:
                deleted = UserHistoryService.purge_expired_history(db, retention_days=retention_days)
                if deleted > 0:
                    logger.info("Đã dọn %d bản ghi user_history cũ hơn %d ngày.", deleted, retention_days)
                purged_sessions = purge_expired_sessions(db)
                if purged_sessions > 0:
                    logger.info("Purged %d expired auth_sessions.", purged_sessions)
        except Exception as exc:
            logger.warning("Lỗi dọn định kỳ user_history: %s", exc)
        await asyncio.sleep(interval_seconds)


# Quản lý vòng đời khởi động và dọn dẹp tài nguyên của ứng dụng FastAPI
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Khởi tạo vòng đời ứng dụng: cấu hình HTTP client bản đồ và khởi tạo cơ sở dữ liệu."""
    # 1. Khởi tạo HTTP Client dùng chung cho dịch vụ bản đồ OSRM với timeout 5 giây
    shared_client = httpx.AsyncClient(timeout=5.0)
    # 2. Gán shared client vào singleton map_service
    map_service.set_route_client(shared_client)
    try:
        # 3. Khởi tạo cấu trúc bảng CSDL PostgreSQL và tự động nạp dữ liệu ban đầu
        init_database()
        logger.info("Khởi tạo PostgreSQL tables và seed dữ liệu ban đầu thành công.")
    except Exception as exc:
        logger.warning("Không thể tự động tạo bảng DB khi khởi động: %s", exc)
    cleanup_task = asyncio.create_task(_history_cleanup_loop())
    try:
        # 4. Nhường quyền điều khiển cho server FastAPI hoạt động phục vụ request
        yield
    finally:
        cleanup_task.cancel()
        try:
            await cleanup_task
        except asyncio.CancelledError:
            pass
        # 5. Dọn dẹp tài nguyên: Đóng HTTP client khi server dừng
        await shared_client.aclose()
        map_service.set_route_client(None)


# Hàm khởi tạo và đóng gói cấu hình cho toàn bộ ứng dụng FastAPI
def create_app() -> FastAPI:
    """Khởi tạo FastAPI app (đã tắt Swagger UI / OpenAPI docs theo chuẩn kiểm thử Postman trực tiếp)."""
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    # Cấu hình CORS để Web Frontend (Vue 3 / Vite) và Mobile App (Flutter) giao tiếp thông suốt
    app.add_middleware(
        CORSMiddleware,
        allow_origin_regex=r".*",
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Nén tự động mọi response JSON có kích thước từ 1000 bytes trở lên (giảm 70-85% payload mạng)
    app.add_middleware(GZipMiddleware, minimum_size=1000)

    # Phục vụ thư mục static lưu ảnh cục bộ dự phòng
    # Đăng ký rõ MIME .webp vì Python 3.9 trên Windows mặc định thiếu map này (dễ trả text/plain)
    import mimetypes
    import os
    from fastapi.staticfiles import StaticFiles
    mimetypes.add_type("image/webp", ".webp")
    os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

    # Đăng ký tập hợp các endpoint API phiên bản 1 (v1) với tiền tố /api/v1
    app.include_router(api_router, prefix="/api/v1")

    # Xử lý ngoại lệ nghiệp vụ dùng chung (tương đương @RestControllerAdvice trong Java/Spring)
    @app.exception_handler(AppException)
    async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
        """Chuyển đổi AppException thành JSON chuẩn {detail, code} với HTTP status code tương ứng."""
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "detail": exc.detail,
                "code": exc.code,
            },
        )

    # Xử lý ngoại lệ validate dữ liệu đầu vào: Loại bỏ JSON lồng phức tạp, trả về thông báo trực quan
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        """Xử lý ngoại lệ dữ liệu không hợp lệ (422) và trả về thông báo tiếng Việt trực quan, rõ ràng."""
        errors = exc.errors()
        missing_fields: list[str] = []
        other_messages: list[str] = []

        for err in errors:
            err_type = str(err.get("type", ""))
            loc = err.get("loc", ())
            field_key = str(loc[-1]) if loc else ""

            if err_type == "missing":
                if field_key and field_key not in missing_fields:
                    missing_fields.append(field_key)
            else:
                msg = format_validation_error_message(err)
                if msg and msg not in other_messages:
                    other_messages.append(msg)

        message_parts = []
        if missing_fields:
            missing_text = ", ".join(f"thiếu trường {k}" for k in missing_fields)
            missing_text = missing_text[0].upper() + missing_text[1:] if missing_text else ""
            message_parts.append(missing_text)
        if other_messages:
            message_parts.extend(other_messages)

        detail_msg = ". ".join(message_parts) if message_parts else "Dữ liệu yêu cầu không hợp lệ. Vui lòng kiểm tra lại."
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "detail": detail_msg,
                "code": "VALIDATION_ERROR",
            },
        )

    # [POSTMAN GUIDE]
    # GET http://localhost:8001/
    # Headers: (Không yêu cầu)
    # Đầu vào: Không có
    # Status Code gợi ý:
    #   - 200 OK: Trả về trạng thái hoạt động của hệ thống
    @app.get("/")
    def root():
        return {
            "app": settings.APP_NAME,
            "version": settings.APP_VERSION,
            "status": "online",
        }

    return app

# Đối tượng ứng dụng FastAPI chính để Uvicorn nạp và thực thi
app = create_app()
