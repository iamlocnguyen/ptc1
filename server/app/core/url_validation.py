import re
from typing import Optional
from urllib.parse import urlsplit

# Chặn khoảng trắng và ký tự điều khiển bên trong URL (CRLF, tab, null-byte, zero-width)
_CTRL_OR_WS_RE = re.compile(r"[\x00-\x20\x7f-\x9f\u2028\u2029\u200b-\u200f\ufeff]")

MAX_AVATAR_URL_LENGTH = 1000
ALLOWED_AVATAR_URL_SCHEMES = {"http", "https"}


def validate_avatar_url(raw: Optional[str]) -> Optional[str]:
    """Chuẩn hoá và kiểm tra tính hợp lệ, an toàn của URL ảnh đại diện người dùng.

    - ``None``, chuỗi rỗng ``""`` hoặc chỉ chứa khoảng trắng → trả về ``None`` (xoá avatar về mặc định).
    - Chỉ chấp nhận scheme ``http`` hoặc ``https``, có hostname hợp lệ, không chứa userinfo,
      không chứa ký tự điều khiển / khoảng trắng bên trong / dấu ``\\``, độ dài <= 1000.
    """
    if raw is None:
        return None
    if not isinstance(raw, str):
        raise ValueError("avatar_url phải là chuỗi ký tự.")

    stripped = raw.strip()
    if not stripped:
        return None

    if len(stripped) > MAX_AVATAR_URL_LENGTH:
        raise ValueError(f"avatar_url không được vượt quá {MAX_AVATAR_URL_LENGTH} ký tự.")

    if _CTRL_OR_WS_RE.search(stripped):
        raise ValueError("avatar_url không được chứa khoảng trắng hoặc ký tự điều khiển.")

    if "\\" in stripped:
        raise ValueError("avatar_url không được chứa ký tự '\\'.")

    parts = urlsplit(stripped)
    if parts.scheme.lower() not in ALLOWED_AVATAR_URL_SCHEMES:
        raise ValueError("avatar_url chỉ chấp nhận giao thức http hoặc https.")

    if not parts.hostname:
        raise ValueError("avatar_url phải có tên miền (hostname) hợp lệ.")

    if parts.username is not None or parts.password is not None:
        raise ValueError("avatar_url không được chứa thông tin đăng nhập (user:pass@host).")

    return stripped
