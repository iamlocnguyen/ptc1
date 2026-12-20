"""Hệ thống ngoại lệ nghiệp vụ dùng chung (tương đương Exception hierarchy + @RestControllerAdvice trong Java)."""


class AppException(Exception):
    """Ngoại lệ gốc cho toàn bộ lỗi nghiệp vụ có mã HTTP và mã lỗi chuẩn hóa.

    Args:
        detail: Thông điệp lỗi tiếng Việt hiển thị cho client.
        status_code: Mã trạng thái HTTP trả về.
        code: Mã lỗi định danh ổn định để frontend/client xử lý.
    """

    def __init__(self, detail: str, status_code: int, code: str) -> None:
        super().__init__(detail)
        self.detail = detail
        self.status_code = status_code
        self.code = code


class BadRequestError(AppException):
    """Lỗi dữ liệu hoặc yêu cầu nghiệp vụ không hợp lệ (HTTP 400)."""

    def __init__(self, detail: str, code: str = "BAD_REQUEST") -> None:
        super().__init__(detail=detail, status_code=400, code=code)


class UnauthorizedError(AppException):
    """Lỗi chưa xác thực hoặc phiên đăng nhập không hợp lệ (HTTP 401)."""

    def __init__(self, detail: str, code: str = "UNAUTHORIZED") -> None:
        super().__init__(detail=detail, status_code=401, code=code)


class ForbiddenError(AppException):
    """Lỗi không đủ quyền thực hiện thao tác (HTTP 403)."""

    def __init__(self, detail: str, code: str = "FORBIDDEN") -> None:
        super().__init__(detail=detail, status_code=403, code=code)


class NotFoundError(AppException):
    """Lỗi không tìm thấy tài nguyên theo ID hoặc khóa tra cứu (HTTP 404)."""

    def __init__(self, detail: str, code: str = "NOT_FOUND") -> None:
        super().__init__(detail=detail, status_code=404, code=code)


class ConflictError(AppException):
    """Lỗi xung đột dữ liệu, ví dụ trùng mã duy nhất (HTTP 409)."""

    def __init__(self, detail: str, code: str = "CONFLICT") -> None:
        super().__init__(detail=detail, status_code=409, code=code)
