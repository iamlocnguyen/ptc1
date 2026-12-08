import re
import unicodedata
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator
from server.app.core.url_validation import validate_image_url

MAX_LICENSE_LABEL_LEN = 24
MIN_LICENSE_LABEL_LEN = 2
MAX_LICENSES_PER_RESTAURANT = 8
MAX_ACTIVE_LICENSE_TYPES = 50

# Chặn ký tự điều khiển, zero-width và bidi override (chống spoofing & phá unique check)
_FORBIDDEN_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f-\x9f\u200b-\u200f\u202a-\u202e\u2060-\u206f\ufeff]")
# Cho phép chữ cái (kể cả tiếng Việt có dấu), số, khoảng trắng, và dấu - & . /
_ALLOWED_LABEL_CHARS_RE = re.compile(r"^[\w\s\-&./]+$", re.UNICODE)


def validate_license_label(raw: str) -> str:
    """Chuẩn hoá và kiểm tra hợp lệ tên hiển thị của nhãn giấy phép/chứng nhận.

    Args:
        raw: Chuỗi tên nhãn người dùng/Admin nhập.

    Returns:
        Chuỗi đã chuẩn hoá NFC, bỏ khoảng trắng đầu/cuối và gộp khoảng trắng thừa.

    Raises:
        ValueError: Nếu chuỗi rỗng, chứa ký tự điều khiển/không hợp lệ hoặc ngoài độ dài 2..24 ký tự.
    """
    if not isinstance(raw, str):
        raise ValueError("Tên nhãn chứng nhận phải là chuỗi ký tự.")
    if _FORBIDDEN_CONTROL_RE.search(raw):
        raise ValueError("Tên nhãn chứng nhận chứa ký tự điều khiển không hợp lệ.")
    normalized = unicodedata.normalize("NFC", raw).strip()
    normalized = re.sub(r"\s+", " ", normalized)
    if len(normalized) < MIN_LICENSE_LABEL_LEN:
        raise ValueError(f"Tên nhãn chứng nhận phải có ít nhất {MIN_LICENSE_LABEL_LEN} ký tự.")
    if len(normalized) > MAX_LICENSE_LABEL_LEN:
        raise ValueError(f"Tên nhãn chứng nhận không được vượt quá {MAX_LICENSE_LABEL_LEN} ký tự.")
    if not _ALLOWED_LABEL_CHARS_RE.match(normalized):
        raise ValueError("Tên nhãn chỉ được chứa chữ cái, chữ số, khoảng trắng và các ký tự - & . /")
    return normalized


class LicenseBadge(BaseModel):
    """Dữ liệu nhãn chứng nhận đã ánh xạ từ danh mục để trả ra API cho Mobile/Web."""

    code: str = Field(..., description="Mã bất biến của nhãn (VD: ATTP, PCCC, QUAN_SACH)")
    label: str = Field(..., description="Tên hiển thị của nhãn")
    image_url: Optional[str] = Field(None, description="URL ảnh biểu tượng/nhãn dùng chung (nếu có)")
    proof_image_url: Optional[str] = Field(None, description="URL ảnh minh chứng giấy phép riêng của từng quán (nếu có)")

    model_config = ConfigDict(from_attributes=True)


class ServiceLicenseTypeCreate(BaseModel):
    """Payload tạo mới một loại giấy phép / nhãn chứng nhận."""

    label: str = Field(..., min_length=MIN_LICENSE_LABEL_LEN, max_length=MAX_LICENSE_LABEL_LEN, description="Tên hiển thị của nhãn")
    image_url: Optional[str] = Field(None, max_length=1000, description="URL ảnh nhãn (tuỳ chọn)")
    sort_order: int = Field(100, ge=0, le=9999, description="Thứ tự ưu tiên hiển thị")

    @field_validator("label")
    @classmethod
    def check_label(cls, v: str) -> str:
        return validate_license_label(v)

    @field_validator("image_url", mode="before")
    @classmethod
    def check_image_url(cls, v: Optional[str]) -> Optional[str]:
        return validate_image_url(v)


class ServiceLicenseTypeUpdate(BaseModel):
    """Payload cập nhật tên hiển thị, ảnh, thứ tự hoặc trạng thái kích hoạt của nhãn."""

    label: Optional[str] = Field(None, min_length=MIN_LICENSE_LABEL_LEN, max_length=MAX_LICENSE_LABEL_LEN)
    image_url: Optional[str] = Field(None, max_length=1000)
    sort_order: Optional[int] = Field(None, ge=0, le=9999)
    is_active: Optional[bool] = Field(None)

    @field_validator("label")
    @classmethod
    def check_label(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        return validate_license_label(v)

    @field_validator("image_url", mode="before")
    @classmethod
    def check_image_url(cls, v: Optional[str]) -> Optional[str]:
        return validate_image_url(v)


class ServiceLicenseTypeResponse(BaseModel):
    """Phản hồi chi tiết một loại giấy phép / nhãn chứng nhận kèm số quán đang sử dụng."""

    id: int
    code: str
    label: str
    image_url: Optional[str] = None
    sort_order: int = 100
    is_active: bool = True
    usage_count: int = 0
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class ServiceLicenseDeleteResponse(BaseModel):
    """Phản hồi khi ẩn mềm hoặc xoá vĩnh viễn một loại nhãn chứng nhận."""

    id: int
    code: str
    label: str
    hard_deleted: bool
    affected_restaurants: int = 0
    message: str
