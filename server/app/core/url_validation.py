import re
from typing import Annotated, Optional
from urllib.parse import urlsplit, urlunsplit
from pydantic import BeforeValidator

# Chặn khoảng trắng và ký tự điều khiển bên trong URL (CRLF, tab, null-byte, zero-width)
_CTRL_OR_WS_RE = re.compile(r"[\x00-\x20\x7f-\x9f\u2028\u2029\u200b-\u200f\ufeff]")

MAX_IMAGE_URL_LENGTH = 1000
MAX_AVATAR_URL_LENGTH = MAX_IMAGE_URL_LENGTH
ALLOWED_IMAGE_URL_SCHEMES = {"http", "https"}
ALLOWED_AVATAR_URL_SCHEMES = ALLOWED_IMAGE_URL_SCHEMES


def _normalize_http_url(
    raw: Optional[str],
    *,
    field_name: str = "image_url",
    max_length: int = MAX_IMAGE_URL_LENGTH,
) -> Optional[str]:
    """Chuẩn hoá và kiểm tra tính hợp lệ, an toàn của URL ảnh HTTP/HTTPS.

    - ``None``, chuỗi rỗng ``""`` hoặc chỉ chứa khoảng trắng → trả về ``None`` (xoá ảnh về mặc định).
    - Chỉ chấp nhận scheme ``http`` hoặc ``https``, có hostname hợp lệ, không chứa userinfo,
      không chứa ký tự điều khiển / khoảng trắng bên trong / dấu ``\\``, độ dài <= ``max_length``.
    """
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ValueError(f"{field_name} phải là chuỗi ký tự.")

    stripped = raw.strip()
    if not stripped:
        return None

    if len(stripped) > max_length:
        raise ValueError(f"{field_name} không được vượt quá {max_length} ký tự.")

    if _CTRL_OR_WS_RE.search(stripped):
        raise ValueError(f"{field_name} không được chứa khoảng trắng hoặc ký tự điều khiển.")

    if "\\" in stripped:
        raise ValueError(f"{field_name} không được chứa ký tự '\\'.")

    parts = urlsplit(stripped)
    if parts.scheme.lower() not in ALLOWED_IMAGE_URL_SCHEMES:
        raise ValueError(f"{field_name} chỉ chấp nhận giao thức http hoặc https.")

    if not parts.hostname:
        raise ValueError(f"{field_name} phải có tên miền (hostname) hợp lệ.")

    if parts.username is not None or parts.password is not None or "@" in parts.netloc:
        raise ValueError(f"{field_name} không được chứa thông tin đăng nhập (user:pass@host).")

    return stripped


def validate_avatar_url(raw: Optional[str]) -> Optional[str]:
    """Chuẩn hoá và kiểm tra tính hợp lệ, an toàn của URL ảnh đại diện người dùng."""
    return _normalize_http_url(raw, field_name="avatar_url")


def validate_image_url(raw: Optional[str], field_name: str = "image_url") -> Optional[str]:
    """Chuẩn hoá và kiểm tra tính hợp lệ, an toàn của URL ảnh cửa hàng / đối tượng."""
    return _normalize_http_url(raw, field_name=field_name)


OptionalImageUrl = Annotated[Optional[str], BeforeValidator(validate_image_url)]


def canonical_image_url_key(url: str) -> str:
    """Tạo khóa chuẩn hóa để phát hiện trùng lặp URL ảnh (hạ chữ thường scheme/host, bỏ fragment)."""
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    netloc = parts.netloc.lower()
    path = parts.path.rstrip("/") if parts.path != "/" else parts.path
    return urlunsplit((scheme, netloc, path, parts.query, ""))


def image_url_check_sql(column: str) -> str:
    """Biểu thức CHECK PostgreSQL cho cột URL ảnh HTTP/HTTPS hợp lệ."""
    return (
        f"{column} IS NULL OR ("
        f"char_length({column}) <= {MAX_IMAGE_URL_LENGTH} "
        f"AND {column} ~* '^https?://[^[:space:][:cntrl:]\\\\@/?#]+([/?#][^[:space:][:cntrl:]\\\\]*)?$'"
        f")"
    )
