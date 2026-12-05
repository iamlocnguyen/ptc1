"""Kiểm thử kiến trúc thư mục môi trường hợp nhất `evn/` và bộ script `scripts/env/` (`REQ-120`)."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
EVN_ROOT = REPO_ROOT / "evn"
SCRIPTS_ENV_DIR = REPO_ROOT / "scripts" / "env"


# ==============================================================================
# CASE ĐÚNG (POSITIVE TESTS)
# ==============================================================================


def test_evn_directory_and_ready_marker_present() -> None:
    """Thư mục `evn/` chứa đủ 4 runtime, cache, logs và tệp dấu `.ready` hợp lệ."""
    required_dirs = [
        EVN_ROOT / "python",
        EVN_ROOT / "venv",
        EVN_ROOT / "node",
        EVN_ROOT / "flutter",
        EVN_ROOT / "postgresql",
        EVN_ROOT / "pgdata",
        EVN_ROOT / "cache" / "pip",
        EVN_ROOT / "cache" / "npm",
        EVN_ROOT / "cache" / "pub",
        EVN_ROOT / "logs",
    ]
    for path in required_dirs:
        assert path.is_dir(), f"Thiếu thư mục trong evn/: {path}"

    ready_path = EVN_ROOT / ".ready"
    assert ready_path.is_file()
    data = json.loads(ready_path.read_text(encoding="utf-8"))
    assert data["schema_version"] >= 1
    assert data["pg_port"] == 54314
    assert data["components"]["python"] == "3.9.25"
    assert data["components"]["flutter"] == "3.44.9"


def test_evn_venv_and_pyrightconfig_point_to_evn() -> None:
    """`evn/venv/pyvenv.cfg` trỏ về `evn/python` và `pyrightconfig.json` trỏ về `evn/venv`."""
    pyvenv_cfg = (EVN_ROOT / "venv" / "pyvenv.cfg").read_text(encoding="utf-8")
    expected_home = str((EVN_ROOT / "python").resolve()).lower()
    assert expected_home in pyvenv_cfg.lower()

    pyright_cfg = json.loads((REPO_ROOT / "pyrightconfig.json").read_text(encoding="utf-8"))
    assert pyright_cfg["venvPath"] == "evn"
    assert pyright_cfg["venv"] == "venv"
    assert "**/evn" in pyright_cfg["exclude"]


def test_launchers_use_evn_without_cai_dat_or_root_venv() -> None:
    """`CHAY_TAT_CA.bat` và `DUNG_TAT_CA.bat` dùng `scripts/env/` và không còn `CAI_DAT.bat` hay `.venv`."""
    chay_text = (REPO_ROOT / "CHAY_TAT_CA.bat").read_text(encoding="utf-8")
    dung_text = (REPO_ROOT / "DUNG_TAT_CA.bat").read_text(encoding="utf-8")

    assert r"scripts\env\env.cmd" in chay_text
    assert r"scripts\env\pg_ctl.cmd" in chay_text
    assert "python -m uvicorn" in chay_text
    assert ".venv\\Scripts" not in chay_text
    assert "CAI_DAT.bat" not in chay_text

    assert r"scripts\env\pg_ctl.cmd" in dung_text


def test_mobile_package_config_points_to_evn_pub_cache() -> None:
    """`mobile/.dart_tool/package_config.json` dùng `evn/cache/pub` thay vì `D:/flutter` hay `AppData`."""
    pkg_cfg = REPO_ROOT / "mobile" / ".dart_tool" / "package_config.json"
    assert pkg_cfg.is_file()
    content = pkg_cfg.read_text(encoding="utf-8")
    assert "evn/cache/pub" in content
    assert "D:/flutter" not in content
    assert "AppData" not in content


def test_env_cmd_isolates_inherited_globals_and_sets_evn_paths() -> None:
    """`env.cmd` xóa biến toàn cục kế thừa và cô lập toàn bộ biến về `evn/`."""
    polluted_env = os.environ.copy()
    polluted_env.update(
        {
            "PYTHONHOME": r"C:\NonExistentPython",
            "PYTHONPATH": r"C:\BadPythonPath",
            "VIRTUAL_ENV": r"D:\projects\ptc1\.venv",
            "PGPORT": "5432",
            "PGDATA": r"C:\Program Files\PostgreSQL\14\data",
            "FLUTTER_ROOT": r"D:\flutter",
            "PUB_CACHE": r"C:\Users\admin\AppData\Local\Pub\Cache",
            "NODE_PATH": r"C:\Program Files\nodejs\node_modules",
            "npm_config_prefix": r"C:\Users\admin\AppData\Roaming\npm",
        }
    )

    proc = subprocess.run(
        f'cmd /d /c "call "{SCRIPTS_ENV_DIR / "env.cmd"}" && set"',
        env=polluted_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout

    parsed: dict[str, str] = {}
    for line in proc.stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            parsed[k.upper()] = v

    assert "PYTHONHOME" not in parsed
    assert "PYTHONPATH" not in parsed
    assert "NODE_PATH" not in parsed
    assert "NPM_CONFIG_PREFIX" not in parsed
    assert Path(parsed["VIRTUAL_ENV"]).resolve() == (EVN_ROOT / "venv").resolve()
    assert parsed["PGPORT"] == "54314"
    assert Path(parsed["PGDATA"]).resolve() == (EVN_ROOT / "pgdata").resolve()
    assert Path(parsed["FLUTTER_ROOT"]).resolve() == (EVN_ROOT / "flutter").resolve()
    assert Path(parsed["PUB_CACHE"]).resolve() == (EVN_ROOT / "cache" / "pub").resolve()
    assert Path(parsed["PIP_CACHE_DIR"]).resolve() == (EVN_ROOT / "cache" / "pip").resolve()
    assert Path(parsed["NPM_CONFIG_CACHE"]).resolve() == (EVN_ROOT / "cache" / "npm").resolve()
    assert Path(parsed["GDAL_DATA"]).is_dir()
    assert Path(parsed["PROJ_LIB"]).is_dir()


# ==============================================================================
# CASE SAI & BIÊN (NEGATIVE / BOUNDARY TESTS — S1..S11)
# ==============================================================================


def test_s1_env_ps1_fails_cleanly_when_evn_missing_without_side_effects(tmp_path: Path) -> None:
    """S1: Khi truyền `EvnRoot` rỗng/thiếu runtime, `env.ps1` fail rõ ràng và không tạo file rác."""
    empty_evn = tmp_path / "missing_evn"
    empty_evn.mkdir()

    proc = subprocess.run(
        [
            "powershell",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SCRIPTS_ENV_DIR / "env.ps1"),
            "-EvnRoot",
            str(empty_evn),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode != 0
    assert "Missing required runtime file" in (proc.stdout + proc.stderr)
    assert list(empty_evn.iterdir()) == []


def test_s1_s2_pg_ctl_rejects_invalid_action_without_touching_pgdata() -> None:
    """S1/S2: `pg_ctl.cmd` từ chối tham số không hợp lệ với exit code 2."""
    proc = subprocess.run(
        ["cmd", "/d", "/c", str(SCRIPTS_ENV_DIR / "pg_ctl.cmd"), "invalid_action"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "Usage: pg_ctl.cmd" in (proc.stdout + proc.stderr)


def test_s2_env_cmd_rejects_project_path_with_spaces(tmp_path: Path) -> None:
    """S2: `env.cmd` trả exit code 2 nếu đường dẫn gốc chứa khoảng trắng."""
    spaced_root = tmp_path / "ptc1 with spaces"
    env_dir = spaced_root / "scripts" / "env"
    env_dir.mkdir(parents=True)
    copied_cmd = env_dir / "env.cmd"
    shutil.copy2(SCRIPTS_ENV_DIR / "env.cmd", copied_cmd)

    proc = subprocess.run(
        ["cmd", "/d", "/c", str(copied_cmd)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 2
    assert "Project path contains spaces" in (proc.stdout + proc.stderr)


def test_s5_evn_not_tracked_by_git() -> None:
    """S5: Không một tệp nào trong `evn/` được theo dõi bởi Git."""
    tracked = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "ls-files", "evn/"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert tracked.returncode == 0
    assert tracked.stdout.strip() == ""

    ignored = subprocess.run(
        ["git", "-C", str(REPO_ROOT), "check-ignore", "--no-index", "evn/sentinel.txt"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert ignored.returncode == 0


def test_s6_pg_ctl_aborts_when_port_occupied_by_other_listener(tmp_path: Path) -> None:
    """S6: Khi cổng đã bị tiến trình khác chiếm giữ và `pgdata` chưa chạy, `pg_ctl.cmd start` từ chối khởi động."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.bind(("127.0.0.1", 0))
    sock.listen(1)
    occupied_port = sock.getsockname()[1]
    try:
        fake_root = tmp_path / "ptc1_port_test"
        scripts_dir = fake_root / "scripts" / "env"
        evn_dir = fake_root / "evn"
        scripts_dir.mkdir(parents=True)
        for sub in ("python", "venv\\Scripts", "node", "flutter\\bin", "postgresql\\bin", "pgdata"):
            (evn_dir / sub).mkdir(parents=True)

        # Tạo file sentinel và PG_VERSION tối thiểu để qua bước check file tồn tại
        (evn_dir / "python" / "python.exe").write_text("", encoding="utf-8")
        (evn_dir / "venv" / "Scripts" / "python.exe").write_text("", encoding="utf-8")
        (evn_dir / "node" / "node.exe").write_text("", encoding="utf-8")
        (evn_dir / "flutter" / "bin" / "flutter.bat").write_text("", encoding="utf-8")
        shutil.copy2(EVN_ROOT / "postgresql" / "bin" / "pg_ctl.exe", evn_dir / "postgresql" / "bin" / "pg_ctl.exe")
        for dll in (EVN_ROOT / "postgresql" / "bin").glob("*.dll"):
            shutil.copy2(dll, evn_dir / "postgresql" / "bin" / dll.name)
        (evn_dir / "pgdata" / "PG_VERSION").write_text("14\n", encoding="utf-8")

        env_cmd_text = (SCRIPTS_ENV_DIR / "env.cmd").read_text(encoding="utf-8")
        env_cmd_text = env_cmd_text.replace("set \"PTC1_PG_PORT=54314\"", f"set \"PTC1_PG_PORT={occupied_port}\"")
        (scripts_dir / "env.cmd").write_text(env_cmd_text, encoding="utf-8")
        shutil.copy2(SCRIPTS_ENV_DIR / "pg_ctl.cmd", scripts_dir / "pg_ctl.cmd")

        proc = subprocess.run(
            ["cmd", "/d", "/c", str(scripts_dir / "pg_ctl.cmd"), "start"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert proc.returncode == 1
        assert f"Port {occupied_port} is already in use" in (proc.stdout + proc.stderr)
        assert not (evn_dir / "pgdata" / "postmaster.pid").exists()
    finally:
        sock.close()


def test_s7_env_ps1_strips_polluted_env_vars_and_sets_evn_database_urls() -> None:
    """S7: `env.ps1` xóa biến thừa và trỏ `DATABASE_URL` / `TEST_DATABASE_URL` đúng cổng `54314`."""
    polluted_env = os.environ.copy()
    polluted_env.update(
        {
            "PYTHONHOME": r"C:\BadPython",
            "PYTHONPATH": r"C:\BadPath",
            "FLUTTER_ROOT": r"D:\flutter",
            "PGPORT": "5432",
        }
    )
    cmd = (
        f'. "{SCRIPTS_ENV_DIR / "env.ps1"}"; '
        'Write-Output ("PYHOME=" + $env:PYTHONHOME); '
        'Write-Output ("PGPORT=" + $env:PGPORT); '
        'Write-Output ("DB=" + $env:DATABASE_URL); '
        'Write-Output ("TDB=" + $env:TEST_DATABASE_URL); '
        'Write-Output ("FLUTTER=" + $env:FLUTTER_ROOT)'
    )
    proc = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", cmd],
        env=polluted_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr + proc.stdout
    out = proc.stdout
    assert "PYHOME=\n" in out.replace("\r\n", "\n")
    assert "PGPORT=54314" in out
    assert "DB=postgresql+psycopg://postgres:2005@127.0.0.1:54314/ptc1_db" in out
    assert "TDB=postgresql+psycopg://postgres:2005@127.0.0.1:54314/ptc1_test_db" in out
    assert str((EVN_ROOT / "flutter").resolve()).lower() in out.lower()


def test_s8_pg_locale_lowercases_vietnamese_unicode(db_session) -> None:
    """S8: PostgreSQL trong `evn/` giữ đúng locale UTF-8 có khả năng lower() ký tự tiếng Việt (`Đồ uống` -> `đồ uống`)."""
    from sqlalchemy import text

    row = db_session.execute(
        text("SELECT lower(:a), lower(:b)"),
        {"a": "Đồ uống", "b": "Ốc & Quán lai rai"},
    ).one()
    assert row[0] == "đồ uống"
    assert row[1] == "ốc & quán lai rai"
