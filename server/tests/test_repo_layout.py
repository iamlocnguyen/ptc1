"""Kiểm thử cấu trúc thư mục chuyên môn, liên kết Markdown, module import và đường dẫn dữ liệu (`REQ-109`)."""

from __future__ import annotations

import importlib
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import List
from urllib.parse import unquote

import pytest

from server.app.services.weather_service import WeatherService, _find_weather_data_file

REPO_ROOT = Path(__file__).resolve().parents[2]
LINK_RE = re.compile(r'\]\(([^)\s]+)\)|(?:src|href)="([^"]+)"')

EXPECTED_DOCS_ENTRIES = {
    "README.md",
    "specs",
    "diagrams",
    "guides",
    "reports",
    "academic",
    "media",
}

EXPECTED_SCRIPTS_ENTRIES = {
    "__init__.py",
    "_paths.py",
    "README.md",
    "env",
    "data",
    "seed",
    "diagrams",
    "ml",
    "media",
    "reports",
    "qa",
}


def exists_case_sensitive(target: Path) -> bool:
    """Kiểm tra đường dẫn tồn tại trong `REPO_ROOT` với so khớp phân biệt hoa-thường trên từng cấp.

    Args:
        target: Đường dẫn đích cần kiểm tra.

    Returns:
        `True` nếu nằm trong `REPO_ROOT`, tồn tại trên đĩa và khớp chính xác hoa-thường từng phần; ngược lại `False`.
    """
    # Dùng `os.path.normpath(os.path.abspath(...))` thay vì `Path.resolve()` để giữ nguyên
    # chữ hoa/thường gốc của link trên Windows NTFS trước khi đối chiếu từng phần.
    lexical = Path(os.path.normpath(os.path.abspath(target)))
    root_abs = Path(os.path.normpath(os.path.abspath(REPO_ROOT)))
    try:
        resolved = target.resolve()
        resolved.relative_to(REPO_ROOT.resolve())
        rel = lexical.relative_to(root_abs)
    except (OSError, ValueError):
        return False

    if not resolved.exists():
        return False

    current = root_abs
    for part in rel.parts:
        entries = {entry.name for entry in current.iterdir()}
        if part not in entries:
            return False
        current = current / part
    return True


def _collect_markdown_files() -> List[Path]:
    """Thu thập toàn bộ file Markdown hướng dẫn/đặc tả cần kiểm tra liên kết."""
    files = [REPO_ROOT / "README.md", REPO_ROOT / "scripts" / "README.md"]
    files.extend(sorted((REPO_ROOT / "docs").rglob("*.md")))
    return files


# ==============================================================================
# CASE ĐÚNG (POSITIVE TESTS)
# ==============================================================================


def test_docs_and_scripts_organized_by_specialty_s6_s7() -> None:
    """Xác nhận `docs/` và `scripts/` đã phân khu đúng chuyên môn, không còn file rời rạc ở gốc thư mục con."""
    docs_entries = {p.name for p in (REPO_ROOT / "docs").iterdir()}
    scripts_entries = {p.name for p in (REPO_ROOT / "scripts").iterdir() if p.name != "__pycache__"}

    assert docs_entries == EXPECTED_DOCS_ENTRIES
    assert scripts_entries == EXPECTED_SCRIPTS_ENTRIES
    assert not (REPO_ROOT / ".tmp").exists()
    assert (REPO_ROOT / "uploads").is_dir()


def test_all_markdown_links_resolve_case_sensitively_s5_s8() -> None:
    """Toàn bộ liên kết nội bộ trong `README.md`, `scripts/README.md` và `docs/**/*.md` đều tồn tại."""
    md_files = _collect_markdown_files()
    assert len(md_files) >= 12  # Chống xanh giả nếu thư mục docs bị rỗng

    checked = 0
    broken: List[str] = []
    for md_path in md_files:
        text = md_path.read_text(encoding="utf-8")
        for match in LINK_RE.finditer(text):
            raw = match.group(1) or match.group(2)
            if raw.startswith(("#", "http:", "https:", "mailto:", "data:")):
                continue
            target_rel = unquote(raw.split("#", 1)[0])
            target = md_path.parent / target_rel
            checked += 1
            if not exists_case_sensitive(target):
                broken.append(f"{md_path.relative_to(REPO_ROOT)} -> {raw}")

    assert checked >= 40
    assert broken == [], "Liên kết nội bộ bị gãy:\n" + "\n".join(broken)


@pytest.mark.parametrize(
    "module_name",
    [
        "scripts._paths",
        "scripts.seed.enrich_food_data",
        "scripts.seed.generate_context_rules_and_50_menus",
        "scripts.seed.generate_dish_cloud_images",
        "scripts.seed.sync_restaurant_photos",
        "scripts.diagrams.render_erd",
        "scripts.diagrams.render_class_diagram",
        "scripts.diagrams.render_diagrams",
        "scripts.ml.train_weather_model",
        "scripts.media.build_showcase_video",
        "scripts.media.capture_demo_clips",
        "scripts.reports.export_manual_test_cases_excel",
        "scripts.reports.export_test_cases_excel",
        "scripts.reports.generate_de_cuong_docs",
        "scripts.qa.benchmark_recommendations",
        "scripts.qa.audit_flutter_playwright",
    ],
)
def test_organized_scripts_importable_without_side_effects_s3_s7(module_name: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Mọi module trong `scripts/<nhóm>/` đều import được độc lập CWD mà không tự chạy side-effect."""
    monkeypatch.chdir(tmp_path)
    mod = importlib.import_module(module_name)
    assert mod is not None
    # audit_flutter_playwright không được tự tạo thư mục đầu ra lúc import
    assert not (tmp_path / "playwright_audit").exists()


def test_weather_paths_cwd_independent_s3_s6(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """WeatherService tìm đúng tệp JSON trong `scripts/data/weather/` kể cả khi đổi CWD."""
    monkeypatch.chdir(tmp_path)
    flat_path = WeatherService.get_weather_flat_json_path()
    seasonal_path = WeatherService.get_weather_json_path()

    expected_dir = (REPO_ROOT / "scripts" / "data" / "weather").resolve()
    assert flat_path.is_file() and flat_path.resolve().parent == expected_dir
    assert seasonal_path.is_file() and seasonal_path.resolve().parent == expected_dir
    assert flat_path.name == "weather_4000_mau_so_flat_hourly.json"
    assert seasonal_path.name == "weather_4000_mau_so_2000_2025.json"


def test_evn_scripts_and_gitignore_rules_s9_s10() -> None:
    """`CAI_DAT.bat`/`setup.ps1` đã gỡ bỏ, `scripts/env/` đầy đủ và `.gitignore` chặn `/evn/` lẫn `docs/media/demo-captures/`."""
    assert not (REPO_ROOT / "CAI_DAT.bat").exists()
    assert not (REPO_ROOT / "setup.ps1").exists()
    assert (REPO_ROOT / "scripts" / "env" / "env.cmd").is_file()
    assert (REPO_ROOT / "scripts" / "env" / "env.ps1").is_file()
    assert (REPO_ROOT / "scripts" / "env" / "pg_ctl.cmd").is_file()
    assert (REPO_ROOT / "scripts" / "env" / "verify_env.ps1").is_file()
    assert (REPO_ROOT / "scripts" / "data" / "sql" / "database_dump.sql").is_file()

    ignored_evn = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "check-ignore", "--no-index", "evn/"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ignored_evn.returncode == 0

    ignored_demo = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "check-ignore", "--no-index", "docs/media/demo-captures/manifest.json"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ignored_demo.returncode == 0

    tracked_weather = subprocess.run(
        [
            "git",
            "-C",
            str(REPO_ROOT),
            "check-ignore",
            "--no-index",
            "scripts/data/weather/weather_4000_mau_so_2000_2025.json",
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert tracked_weather.returncode == 1


# ==============================================================================
# CASE SAI (NEGATIVE / BOUNDARY TESTS — S1..S11)
# ==============================================================================


def test_s1_missing_weather_json_returns_none_and_zero_without_db_writes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Khi tệp JSON thời tiết không tồn tại, `_find_weather_data_file` trả `None` và `seed_weather_patterns` trả `0`."""

    class _DummySession:
        def __init__(self) -> None:
            self.executed = False

        def execute(self, *args, **kwargs):  # pragma: no cover - phải không bao giờ chạm DB
            self.executed = True
            raise AssertionError("Không được ghi DB khi thiếu JSON thời tiết")

    monkeypatch.setattr(Path, "is_file", lambda self: False)
    monkeypatch.setattr(Path, "exists", lambda self: False)
    assert _find_weather_data_file("weather_4000_mau_so_flat_hourly.json") is None

    dummy = _DummySession()
    assert WeatherService.seed_weather_patterns(dummy, force=False) == 0  # type: ignore[arg-type]
    assert dummy.executed is False


def test_s2_s5_case_mismatch_and_path_traversal_rejected() -> None:
    """Đường dẫn sai hoa-thường hoặc thoát ra ngoài `REPO_ROOT` phải bị từ chối bởi `exists_case_sensitive`."""
    assert exists_case_sensitive(REPO_ROOT / "README.md") is True
    assert exists_case_sensitive(REPO_ROOT / "DOCS" / "README.md") is False
    assert exists_case_sensitive(REPO_ROOT.parent / "outside_file.md") is False
    assert exists_case_sensitive(REPO_ROOT / "docs" / "diagrams" / "does_not_exist.svg") is False


@pytest.mark.parametrize(
    "legacy_module",
    [
        "scripts.build_showcase_video",
        "scripts.capture_demo_clips",
        "scripts.render_erd",
        "scripts.enrich_food_data",
        "scripts.train_weather_model",
        "scripts.sync_restaurant_photos",
    ],
)
def test_s6_s9_legacy_unorganized_module_paths_raise_module_not_found(legacy_module: str) -> None:
    """Import tên module cũ ở gốc `scripts/` phải báo `ModuleNotFoundError` (không còn bản sao ma)."""
    sys.modules.pop(legacy_module, None)
    importlib.invalidate_caches()
    with pytest.raises(ModuleNotFoundError):
        importlib.import_module(legacy_module)
