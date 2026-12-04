"""Nguồn sự thật duy nhất (Single Source of Truth) cho mọi đường dẫn tài nguyên & thư mục trong `scripts/`."""

from __future__ import annotations

import sys
from pathlib import Path

# Neo theo vị trí file này (`scripts/_paths.py` -> parent.parent là root repo),
# tránh lệch cấp `parents[N]` khi script nằm ở thư mục con sâu hơn.
REPO_ROOT: Path = Path(__file__).resolve().parents[1]
SERVER_DIR: Path = REPO_ROOT / "server"

DOCS_DIR: Path = REPO_ROOT / "docs"
SPECS_DIR: Path = DOCS_DIR / "specs"
DIAGRAMS_DIR: Path = DOCS_DIR / "diagrams"
GUIDES_DIR: Path = DOCS_DIR / "guides"
REPORTS_DIR: Path = DOCS_DIR / "reports"
ACADEMIC_DIR: Path = DOCS_DIR / "academic"
MEDIA_DIR: Path = DOCS_DIR / "media"
DEMO_CAPTURES_DIR: Path = MEDIA_DIR / "demo-captures"

SCRIPTS_DIR: Path = REPO_ROOT / "scripts"
DATA_DIR: Path = SCRIPTS_DIR / "data"
WEATHER_DATA_DIR: Path = DATA_DIR / "weather"
SQL_DATA_DIR: Path = DATA_DIR / "sql"


def ensure_repo_paths() -> Path:
    """Bảo đảm gốc repo và `server/` có mặt trên `sys.path` khi script được gọi trực tiếp theo đường dẫn file.

    Args:
        Không có tham số đầu vào.

    Returns:
        Path trỏ tới thư mục gốc repository (`REPO_ROOT`).

    Raises:
        Không ném lỗi; giữ nguyên thứ tự ưu tiên `REPO_ROOT` rồi `SERVER_DIR`.
    """
    # Chèn theo thứ tự ngược để `REPO_ROOT` đứng ở vị trí đầu tiên trên `sys.path`.
    for candidate in (SERVER_DIR, REPO_ROOT):
        text = str(candidate)
        if text not in sys.path:
            sys.path.insert(0, text)
    return REPO_ROOT
