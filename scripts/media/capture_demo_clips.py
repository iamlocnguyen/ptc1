"""Capture deterministic 30fps real-app frame sequences from Flutter Web PTC1."""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor
import functools
import glob
import hashlib
import http.server
import json
import logging
import os
import re
import shutil
import socket
import socketserver
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Callable, Sequence

from dotenv import load_dotenv
import psycopg
from playwright.sync_api import Page, Route, sync_playwright
from sqlalchemy.engine import make_url

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts._paths import DEMO_CAPTURES_DIR, REPO_ROOT, ensure_repo_paths
from server.app.core.url_validation import is_dish_asset_url

ensure_repo_paths()

VALID_SCENE_KEYS: tuple[str, ...] = (
    "scene_1_onboarding",
    "scene_2_home",
    "scene_3_search",
    "scene_4_explore",
    "scene_5_detail",
    "scene_6_memory",
    "scene_7_map",
)

DEFAULT_DEMO_DB_NAME = "ptc1_demo"
PROTECTED_DB_NAMES: tuple[str, ...] = (
    "ptc1_db",
    "ptc1_test_db",
    "postgres",
    "template0",
    "template1",
)
_DB_NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")

FORBIDDEN_DEMO_RESTAURANT_KEYWORDS: tuple[str, ...] = (
    "thịt chó",
    "thit cho",
    "tiểu hổ",
    "tieu ho",
    "thịt mèo",
    "thit meo",
)

HERO_CONTINUITY_RESTAURANT_ID = 164
HERO_CONTINUITY_RESTAURANT_NAME = "Dan Dan"
DEMO_MIN_FEED_RATING = 4.2
DEMO_CAPTURE_ISO_TIME = "2026-11-28T19:30:00+07:00"
VALID_TAP_KINDS: tuple[str, ...] = ("cta", "select", "submit", "navigate", "typing", "zoom")

logger = logging.getLogger(__name__)

_IMAGE_MAGIC_SIGNATURES: tuple[tuple[bytes, str], ...] = (
    (b"\xff\xd8\xff", "image/jpeg"),
    (b"\x89PNG\r\n\x1a\n", "image/png"),
    (b"GIF87a", "image/gif"),
    (b"GIF89a", "image/gif"),
)

# URL dự phòng mặc định trên Mobile (`SearchScreen._resolveRestaurantImageUrl` & `RestaurantDetailScreen`)
# để bộ nhớ đệm Playwright phục vụ tức thì kể cả khi quán không có `image_url` riêng.
_CLIENT_FALLBACK_IMAGE_URLS: tuple[str, ...] = (
    "https://images.unsplash.com/photo-1582878826629-29b7ad1cdc43?w=800&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1546069901-ba9599a7e63c?w=800&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1547592180-85f173990554?w=800&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1572490122747-3968b75cc699?w=800&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1509722747041-616f39b57569?w=800&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1534422298391-e4f8c172dddb?w=800&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1626645738196-c2a7c87a8f58?w=800&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1563805042-7684c019e1cb?w=800&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1562967914-608f82629710?w=800&auto=format&fit=crop&q=80",
    "https://images.unsplash.com/photo-1544025162-d76694265947?w=400",
)


def _sniff_image_mime(body: object) -> str | None:
    """Nhận diện MIME ảnh hợp lệ từ magic bytes đầu payload để chặn trang lỗi HTML/JSON.

    Mục đích:
        Đảm bảo bộ nhớ đệm ảnh demo không bao giờ lưu nhầm trang lỗi HTTP 200 hoặc buffer rỗng.
    Tham số:
        body: Chuỗi byte tải từ máy chủ ảnh CDN.
    Trả về:
        MIME string (`image/jpeg`, `image/png`, `image/webp`, `image/gif`) hoặc `None` nếu không hợp lệ.
    Lỗi/Throw:
        Không throw; đầu vào sai kiểu hoặc rỗng trả về `None`.
    """
    if not isinstance(body, (bytes, bytearray, memoryview)):
        return None
    raw = bytes(body[:16])
    if len(raw) < 4:
        return None
    if len(raw) >= 12 and raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "image/webp"
    for sig, mime in _IMAGE_MAGIC_SIGNATURES:
        if raw.startswith(sig):
            return mime
    return None


def _fetch_single_image_bytes(url: str, timeout_s: float = 10.0) -> tuple[str, tuple[bytes, str]] | None:
    """Tải 1 URL ảnh HTTP/HTTPS kèm retry ngắn và kiểm tra magic bytes."""
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "PTC1-DemoCapture/1.0"})
            with urllib.request.urlopen(req, timeout=timeout_s) as resp:
                status_code = getattr(resp, "status", 200)
                if status_code != 200:
                    raise ValueError(f"HTTP {status_code}")
                body = resp.read()
            mime = _sniff_image_mime(body)
            if mime is None:
                raise ValueError("Response payload is not a valid image")
            return url, (body, mime)
        except Exception as exc:
            if attempt < 2:
                time.sleep(0.45 * (attempt + 1))
                continue
            logger.warning("Bỏ qua preload ảnh lỗi (%s): %s", url, exc)
    return None


def _prefetch_demo_image_cache(
    urls: Sequence[object],
    max_workers: int = 12,
    timeout_s: float = 15.0,
) -> dict[str, tuple[bytes, str]]:
    """Tải song song danh sách URL ảnh vào RAM để Playwright phục vụ tức thì (0 ms) qua route.

    Mục đích:
        Triệt tiêu hoàn toàn độ trễ tải ảnh mạng gây ô xám/trắng trống ở Gacha lần 1 (Cảnh 4) và
        danh sách kết quả tìm kiếm `'Bún'` (Cảnh 3) khi bật `page.route` trên Chromium.
    Tham số:
        urls: Tập URL thô thu từ `ptc1_demo` và fallback client.
        max_workers: Số luồng tải song song (`>= 1`).
        timeout_s: Timeout mỗi HTTP request (`> 0`).
    Trả về:
        Dict ánh xạ `{url: (bytes, mime_type)}` chỉ gồm ảnh đã xác thực magic bytes.
    Lỗi/Throw:
        ValueError: Nếu `max_workers <= 0`, `timeout_s <= 0`, hoặc tham số là `bool`/`NaN`.
    """
    if isinstance(max_workers, bool) or not isinstance(max_workers, int) or max_workers <= 0:
        raise ValueError(f"max_workers={max_workers!r} must be a positive integer")
    if (
        isinstance(timeout_s, bool)
        or not isinstance(timeout_s, (int, float))
        or not (0.0 < float(timeout_s) < float("inf"))
    ):
        raise ValueError(f"timeout_s={timeout_s!r} must be a finite positive number")

    unique_urls: list[str] = []
    seen: set[str] = set()
    for raw in urls:
        if not isinstance(raw, str):
            continue
        clean = raw.strip()
        if not clean or clean in seen:
            continue
        parsed = urllib.parse.urlsplit(clean)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            continue
        seen.add(clean)
        unique_urls.append(clean)

    if not unique_urls:
        return {}

    cache: dict[str, tuple[bytes, str]] = {}
    with ThreadPoolExecutor(max_workers=min(max_workers, len(unique_urls))) as pool:
        for res in pool.map(lambda u: _fetch_single_image_bytes(u, timeout_s=float(timeout_s)), unique_urls):
            if res is not None:
                url_key, payload = res
                cache[url_key] = payload
    return cache


_DISH_TEMPLATE_SLUG_RE = re.compile(r"/d\d+_([a-z0-9_]+)\.(?:jpg|jpeg|png|webp)(?:$|\?)", re.IGNORECASE)


def _extract_dish_template_slug(url: str) -> str | None:
    """Trích tên mẫu món chuẩn hóa trong URL Cloudinary (vd `d773_bun_ca...jpg` -> `bun_ca...`)."""
    match = _DISH_TEMPLATE_SLUG_RE.search(url)
    return match.group(1).lower() if match else None


def plan_demo_image_dedup(
    restaurants: Sequence[tuple[int, str | None]],
    dishes: Sequence[tuple[int, int, str | None]],
    url_digests: dict[str, str] | None = None,
) -> tuple[dict[int, str | None], dict[int, str | None]]:
    """Lập kế hoạch khử trùng lặp ảnh trên `ptc1_demo` ở cấp nội dung byte, slug mẫu món và fallback card.

    Mục đích:
        Tránh 2 quán cùng hiển thị một ảnh giống hệt nhau (kể cả khi khác URL Cloudinary hoặc khi bị
        tái upload cùng file mẫu `dXXX_<slug>.jpg` hoặc bị set `NULL` hàng loạt khiến client rơi về
        cùng một URL ảnh dự phòng của SearchScreen). Mỗi quán bị trùng sẽ ưu tiên chuyển sang một ảnh
        món ăn khác biệt thuộc chính quán đó trước khi xét đặt về `NULL`.
    Tham số:
        restaurants: Danh sách `(restaurant_id, image_url)` đã sắp theo thứ tự ưu tiên hiển thị.
        dishes: Danh sách `(dish_id, restaurant_id, image_url)` của các món thuộc `ptc1_demo`.
        url_digests: Bảng băm tùy chọn `{url: sha256_hex}` giúp phát hiện 2 URL khác nhau có cùng byte ảnh.
    Trả về:
        `(restaurant_updates, dish_updates)` chỉ chứa các bản ghi thực sự cần cập nhật.
    Lỗi/Throw:
        ValueError: Nếu phần tử đầu vào sai định dạng tuple/ID âm.
    """
    digests = url_digests or {}

    def _norm(val: str | None) -> str | None:
        if not isinstance(val, str):
            return None
        clean = val.strip()
        return clean or None

    def _keys(url: str) -> tuple[str, ...]:
        digest_or_url = digests.get(url) or url
        slug = _extract_dish_template_slug(url)
        return (digest_or_url, f"slug:{slug}") if slug else (digest_or_url,)

    def _is_used(url: str, used: set[str]) -> bool:
        return any(k in used for k in _keys(url))

    def _mark_used(url: str, used: set[str]) -> None:
        used.update(_keys(url))

    own_dishes: dict[int, list[tuple[int, str]]] = {}
    for did, rid, raw_durl in sorted(dishes, key=lambda row: int(row[0])):
        if isinstance(did, bool) or isinstance(rid, bool) or int(did) < 0 or int(rid) < 0:
            raise ValueError(f"Invalid dish row id=({did!r}, {rid!r})")
        clean_d = _norm(raw_durl)
        if clean_d is not None:
            own_dishes.setdefault(int(rid), []).append((int(did), clean_d))

    used_sigs: set[str] = set()
    rest_updates: dict[int, str | None] = {}
    effective_rest: dict[int, str | None] = {}

    # Bước 1: giữ lại ảnh đầu tiên chưa trùng; nếu quán trùng URL/byte/slug mẫu, ưu tiên ảnh không phải asset món ăn (/ptc1/dishes/ hoặc /uploads/dishes/) để tuân thủ REQ-126 & ck_restaurants_image_url_not_dish
    for rid, raw_rurl in restaurants:
        if isinstance(rid, bool) or int(rid) < 0:
            raise ValueError(f"Invalid restaurant_id={rid!r}")
        r_int = int(rid)
        orig = _norm(raw_rurl)
        picked: str | None = None
        if orig is not None and not _is_used(orig, used_sigs) and not is_dish_asset_url(orig):
            picked = orig
        else:
            for _, cand_u in own_dishes.get(r_int, ()):
                if not _is_used(cand_u, used_sigs) and not is_dish_asset_url(cand_u):
                    picked = cand_u
                    break
        if picked is not None:
            _mark_used(picked, used_sigs)
        effective_rest[r_int] = picked
        if picked != orig:
            rest_updates[r_int] = picked

    # Bước 2: khử trùng lặp ảnh món ăn giữa các quán khác nhau (bỏ qua nếu trùng chính ảnh đại diện của cùng quán)
    dish_updates: dict[int, str | None] = {}
    for did, rid, raw_durl in sorted(dishes, key=lambda row: int(row[0])):
        d_url = _norm(raw_durl)
        if d_url is None:
            continue
        r_int = int(rid)
        rest_url = effective_rest.get(r_int)
        if rest_url and any(k in _keys(rest_url) for k in _keys(d_url)):
            continue
        if _is_used(d_url, used_sigs):
            dish_updates[int(did)] = None
        else:
            _mark_used(d_url, used_sigs)
    return rest_updates, dish_updates


def _safe_drop_demo_db(
    src_url: str,
    demo_db_name: str = DEFAULT_DEMO_DB_NAME,
    *,
    primary_failed: bool = False,
) -> None:
    """Dọn dẹp `ptc1_demo` kèm log rõ ràng, tuyệt đối không nuốt lỗi hay che mất exception gốc."""
    try:
        drop_demo_db(src_url, demo_db_name)
    except Exception:
        logger.exception("Cleanup failed while dropping isolated demo database %s", demo_db_name)
        if not primary_failed:
            raise


def extract_demo_clock_hhmm(iso_time: str = DEMO_CAPTURE_ISO_TIME) -> str:
    """Trích xuất chuỗi giờ `HH:MM` theo múi giờ Việt Nam (UTC+7) từ mốc ISO `DEMO_CAPTURE_ISO_TIME`.

    Mục đích:
        Cung cấp một nguồn sự thật duy nhất (`clock_hhmm`) lưu vào `manifest.json` để thanh
        status bar trên khung điện thoại 3D hiển thị khớp tuyệt đối với giờ mở cửa và lịch sử xem.
    Tham số:
        iso_time: Chuỗi thời gian chuẩn ISO-8601 (không rỗng).
    Trả về:
        Chuỗi định dạng `"HH:MM"` (ví dụ `"19:30"`).
    Lỗi/Throw:
        ValueError: Nếu `iso_time` không phải chuỗi, rỗng, hoặc sai định dạng ISO-8601.
    """
    if not isinstance(iso_time, str) or not iso_time.strip():
        raise ValueError("iso_time must be a non-empty ISO-8601 string")
    from datetime import datetime, timedelta, timezone

    vn_tz = timezone(timedelta(hours=7))
    parsed = datetime.fromisoformat(iso_time.strip().replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=vn_tz)
    else:
        parsed = parsed.astimezone(vn_tz)
    return parsed.strftime("%H:%M")

# Chỉ cho phép chữ (kể cả tiếng Việt), số, khoảng trắng và dấu câu phổ thông; loại bỏ kaomoji/ký hiệu lạ
_SAFE_NAME_RE = re.compile(r"^[\w\s\.,\-\(\)&\|'/!:+#*\u00C0-\u024F\u1E00-\u1EFF]+$", re.UNICODE)


def validate_demo_db_target(src_db_name: str, target_db_name: str) -> None:
    """Validate cloned demo database name and strictly forbid touching protected DBs."""
    src_clean = (src_db_name or "").strip()
    target_clean = (target_db_name or "").strip()
    if not target_clean or not _DB_NAME_RE.match(target_clean):
        raise ValueError(f"Invalid demo database name: {target_db_name!r}")
    if target_clean.casefold() in PROTECTED_DB_NAMES or target_clean.casefold() == src_clean.casefold():
        raise ValueError(f"Refusing to overwrite or drop protected database: {target_db_name!r}")


def _resolve_pg_tool(tool_name: str) -> str:
    """Resolve a PostgreSQL CLI binary, prioritizing portable `evn/` over global PATH.

    Purpose:
        Avoid PostgreSQL major-version mismatches (e.g. global PG 16 `pg_restore`
        against portable PG 14.15 `ptc1_db` with PostGIS 3.6 on port 54314).
    Args:
        tool_name: Base executable name (e.g. `pg_dump`, `pg_restore`, `dropdb`).
    Returns:
        Absolute path string to the resolved executable.
    Raises:
        FileNotFoundError: If no matching binary exists in override, `evn/`, PATH, or Program Files.
    """
    exe = f"{tool_name}.exe" if os.name == "nt" else tool_name
    env_bin = os.environ.get("PTC1_PG_BIN", "").strip()
    priority_candidates: list[Path] = []
    if env_bin:
        priority_candidates.append(Path(env_bin) / exe)
    # Prioritize portable evn/postgresql/bin (REQ-121/REQ-139) before system PATH
    priority_candidates.append(REPO_ROOT / "evn" / "postgresql" / "bin" / exe)
    for cand in priority_candidates:
        if cand.is_file():
            return str(cand)

    found = shutil.which(tool_name)
    if found:
        return found
    candidates = sorted(
        glob.glob(rf"C:\Program Files\PostgreSQL\*\bin\{tool_name}.exe"),
        reverse=True,
    )
    if candidates:
        return candidates[0]
    raise FileNotFoundError(f"PostgreSQL CLI tool not found: {tool_name}")


def _pg_env_and_conn(url) -> tuple[dict[str, str], list[str]]:
    env = {**os.environ, "PGPASSWORD": url.password or ""}
    conn = [
        "-h",
        url.host or "localhost",
        "-p",
        str(url.port or 5432),
        "-U",
        url.username or "postgres",
    ]
    return env, conn


def clone_demo_db(src_url: str, demo_db_name: str = DEFAULT_DEMO_DB_NAME) -> str:
    """Clone source PostgreSQL DB into an isolated temporary DB for deterministic demo capture."""
    if not src_url or not src_url.strip():
        raise ValueError("src_url must not be empty")
    url = make_url(src_url.strip())
    src_db = url.database or ""
    if not src_db:
        raise ValueError("Source DATABASE_URL does not specify a database name")
    validate_demo_db_target(src_db, demo_db_name)

    dropdb_bin = _resolve_pg_tool("dropdb")
    createdb_bin = _resolve_pg_tool("createdb")
    pg_dump_bin = _resolve_pg_tool("pg_dump")
    pg_restore_bin = _resolve_pg_tool("pg_restore")

    env, conn = _pg_env_and_conn(url)

    subprocess.run([dropdb_bin, *conn, "--if-exists", "--force", demo_db_name], env=env, check=True)
    subprocess.run([createdb_bin, *conn, "-T", "template0", demo_db_name], env=env, check=True)

    dump_proc = subprocess.Popen([pg_dump_bin, *conn, "-Fc", src_db], env=env, stdout=subprocess.PIPE)
    try:
        subprocess.run(
            [pg_restore_bin, *conn, "--no-owner", "--exit-on-error", "-d", demo_db_name],
            env=env,
            stdin=dump_proc.stdout,
            check=True,
        )
    finally:
        if dump_proc.stdout is not None:
            dump_proc.stdout.close()
        dump_code = dump_proc.wait()
    if dump_code != 0:
        raise RuntimeError(f"pg_dump failed with exit code {dump_code}")

    return url.set(database=demo_db_name).render_as_string(hide_password=False)


def drop_demo_db(src_url: str, demo_db_name: str = DEFAULT_DEMO_DB_NAME) -> None:
    """Drop the temporary isolated demo database safely after capture completes."""
    if not src_url or not src_url.strip():
        raise ValueError("src_url must not be empty")
    url = make_url(src_url.strip())
    validate_demo_db_target(url.database or "", demo_db_name)
    dropdb_bin = _resolve_pg_tool("dropdb")
    env, conn = _pg_env_and_conn(url)
    subprocess.run([dropdb_bin, *conn, "--if-exists", "--force", demo_db_name], env=env, check=True)


def assert_isolated_demo_db_connection(
    demo_db_url: str,
    expected_db_name: str = DEFAULT_DEMO_DB_NAME,
) -> str:
    """Verify via live SELECT current_database() that demo_db_url connects to the isolated DB.

    Purpose:
        Prevent accidental writes to `ptc1_db` or `ptc1_test_db` before launching uvicorn.
    Args:
        demo_db_url: SQLAlchemy or libpq PostgreSQL connection URL for the cloned demo DB.
        expected_db_name: Expected isolated database name (defaults to `ptc1_demo`).
    Returns:
        The verified `current_database()` string returned by PostgreSQL.
    Raises:
        ValueError: If URL/expected name is empty, points to a protected DB, or mismatches.
    """
    if not demo_db_url or not demo_db_url.strip():
        raise ValueError("demo_db_url must not be empty")
    parsed = make_url(demo_db_url.strip())
    url_db = (parsed.database or "").strip()
    validate_demo_db_target("ptc1_db", expected_db_name)
    if url_db != expected_db_name:
        raise ValueError(f"demo_db_url database {url_db!r} does not match expected {expected_db_name!r}")

    pg_dsn = parsed.set(drivername="postgresql").render_as_string(hide_password=False)
    with psycopg.connect(pg_dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT current_database()")
            row = cur.fetchone()
            actual_db = str(row[0]) if row and row[0] else ""
    if actual_db.casefold() in PROTECTED_DB_NAMES or actual_db != expected_db_name:
        raise ValueError(
            f"Refusing to run capture on unexpected database {actual_db!r} (expected {expected_db_name!r})"
        )
    return actual_db


def _seed_demo_hero_reviews(
    demo_db_url: str,
    restaurant_id: int = HERO_CONTINUITY_RESTAURANT_ID,
    url_digests: dict[str, str] | None = None,
) -> None:
    """Chuẩn bị dữ liệu trình diễn sạch trên bản clone cô lập `ptc1_demo` (tuyệt đối không đụng `ptc1_db`).

    Mục đích:
        1. Loại bỏ phần hậu tố mô tả persona kiểm thử trong ngoặc `(...)` ở `users.full_name`
           trên `ptc1_demo` (vd: `"Hoàng Long (Gymer...)"` -> `"Hoàng Long"`) để tab Đánh giá
           hiển thị tên thực khách tự nhiên.
        2. Bổ sung 2 đánh giá `5★` cho `Dan Dan` (`restaurant_id=164`) trên `ptc1_demo`.
        3. Khử trùng lặp ảnh đại diện quán & ảnh món ăn trên `ptc1_demo` theo chính sách `DEC-025`
           bằng `plan_demo_image_dedup` (hỗ trợ đối chiếu cả chữ ký byte SHA-256) để các thẻ tìm kiếm
           không lặp lại cùng một tấm ảnh.
    Tham số:
        demo_db_url: Chuỗi kết nối PostgreSQL bắt buộc trỏ tới `ptc1_demo`.
        restaurant_id: ID quán trung tâm xuyên suốt video (mặc định `164`).
        url_digests: Bảng băm tùy chọn `{url: sha256_hex}` thu được sau khi preload ảnh.
    Trả về:
        None.
    Lỗi/Throw:
        ValueError: Nếu `demo_db_url` không kết nối đúng tới `DEFAULT_DEMO_DB_NAME` (`ptc1_demo`).
    """
    assert_isolated_demo_db_connection(demo_db_url, DEFAULT_DEMO_DB_NAME)
    parsed = make_url(demo_db_url.strip())
    pg_dsn = parsed.set(drivername="postgresql").render_as_string(hide_password=False)
    sample_reviews = (
        (
            1,
            restaurant_id,
            5,
            "Há cảo tôm tươi hấp xửng tre vỏ mỏng trong, tôm giòn ngọt tự nhiên. Quán sạch sẽ chuẩn HACCP, lên món rất nhanh!",
        ),
        (
            2,
            restaurant_id,
            5,
            "Dimsum nóng hổi, ít dầu mỡ khoảng 280 kcal nên ăn tối rất nhẹ bụng. Đáng thử khi ghé Gia Lâm.",
        ),
    )
    with psycopg.connect(pg_dsn) as conn:
        with conn.cursor() as cur:
            # 1. Làm sạch hậu tố mô tả persona trong ngoặc của user seed trên bản clone ptc1_demo
            cur.execute(
                """
                UPDATE users
                SET full_name = BTRIM(SPLIT_PART(full_name, '(', 1))
                WHERE full_name LIKE '%(%'
                  AND LENGTH(BTRIM(SPLIT_PART(full_name, '(', 1))) >= 2
                """
            )

            # 2. Seed 2 nhận xét thực khách cho Dan Dan trên bản clone ptc1_demo
            for uid, rid, stars, comment in sample_reviews:
                cur.execute(
                    """
                    INSERT INTO reviews (user_id, restaurant_id, rating, comment, created_at, updated_at)
                    SELECT %s, %s, %s, %s, TIMESTAMPTZ '2026-11-26T20:15:00+07:00', TIMESTAMPTZ '2026-11-26T20:15:00+07:00'
                    WHERE EXISTS (SELECT 1 FROM users WHERE id = %s)
                      AND EXISTS (SELECT 1 FROM restaurants WHERE id = %s)
                    ON CONFLICT (user_id, restaurant_id) DO NOTHING
                    """,
                    (uid, rid, stars, comment, uid, rid),
                )

            # 3. Khử trùng lặp ảnh đại diện quán theo thứ tự ưu tiên hiển thị trên ptc1_demo (DEC-025).
            #    Không xoá dishes.image_url về NULL để tránh ô placeholder xám trống trên thẻ quán HomeScreen.
            cur.execute("SELECT id, image_url FROM restaurants ORDER BY rating DESC NULLS LAST, id ASC")
            rest_rows = [(int(r[0]), r[1]) for r in cur.fetchall()]
            cur.execute("SELECT id, restaurant_id, image_url FROM dishes ORDER BY best_seller DESC NULLS LAST, id ASC")
            dish_rows = [(int(d[0]), int(d[1]), d[2]) for d in cur.fetchall()]
            rest_updates, _dish_updates_skipped = plan_demo_image_dedup(rest_rows, dish_rows, url_digests=url_digests)

            for rid_upd, new_url in rest_updates.items():
                cur.execute("UPDATE restaurants SET image_url = %s WHERE id = %s", (new_url, rid_upd))
            print(
                f"[capture_demo] Dedup applied: restaurant_updates={len(rest_updates)}, "
                f"kept_duplicate_dish_photos={len(_dish_updates_skipped)}"
            )
        conn.commit()


def _collect_demo_image_urls(demo_db_url: str) -> list[str]:
    """Thu thập toàn bộ URL ảnh thực tế trên `ptc1_demo` cộng với ảnh fallback client."""
    assert_isolated_demo_db_connection(demo_db_url, DEFAULT_DEMO_DB_NAME)
    parsed = make_url(demo_db_url.strip())
    pg_dsn = parsed.set(drivername="postgresql").render_as_string(hide_password=False)
    urls: list[str] = list(_CLIENT_FALLBACK_IMAGE_URLS)
    with psycopg.connect(pg_dsn) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT image_url FROM restaurants WHERE image_url IS NOT NULL AND BTRIM(image_url) <> ''")
            urls.extend(str(row[0]).strip() for row in cur.fetchall() if row[0])
            cur.execute("SELECT image_url FROM dishes WHERE image_url IS NOT NULL AND BTRIM(image_url) <> ''")
            urls.extend(str(row[0]).strip() for row in cur.fetchall() if row[0])
    return urls


def is_demo_safe_restaurant(name: str, dish_name: str = "") -> bool:
    """Return True if restaurant/dish names are clean, respectful, and free of kaomoji."""
    clean_name = unicodedata.normalize("NFC", (name or "").strip())
    if not clean_name:
        return False
    clean_dish = unicodedata.normalize("NFC", (dish_name or "").strip())
    combined_lower = f"{clean_name} {clean_dish}".lower()
    for kw in FORBIDDEN_DEMO_RESTAURANT_KEYWORDS:
        if kw in combined_lower:
            return False
    if not _SAFE_NAME_RE.match(clean_name):
        return False
    if clean_dish and not _SAFE_NAME_RE.match(clean_dish):
        return False
    return True


def _extract_restaurant_names(item: dict) -> tuple[str, str]:
    name = str(item.get("name") or "")
    rec = item.get("recommendation")
    dish_name = ""
    if isinstance(rec, dict):
        fd = rec.get("featured_dish")
        if isinstance(fd, dict):
            dish_name = str(fd.get("name") or "")
    return name, dish_name


def is_lucky_pick_safe(payload: dict) -> bool:
    """Check whether a lucky-pick JSON response points to a clean restaurant."""
    if not isinstance(payload, dict):
        return False
    res = payload.get("restaurant")
    if not isinstance(res, dict):
        return False
    name, dish_name = _extract_restaurant_names(res)
    return is_demo_safe_restaurant(name, dish_name)


def is_budget_fit_lucky_pick(
    payload: dict,
    min_price: float = 40000.0,
    max_price: float = 80000.0,
) -> bool:
    """Verify a lucky-pick response is demo-safe AND its featured dish fits [min_price, max_price].

    Purpose:
        Ensure Gacha spin #1 in Scene 3 respects the user's onboarding budget (`Vừa phải: 40k–80k`)
        without mutating any genuine database field (DEC-014).
    Args:
        payload: Parsed `/api/v1/recommendations/lucky-pick` JSON dictionary.
        min_price: Lower inclusive price bound in VND (>= 0).
        max_price: Upper inclusive price bound in VND (>= min_price).
    Returns:
        True when the restaurant & dish pass safety checks and `min_price <= price <= max_price`.
    Raises:
        ValueError: On boolean, NaN/infinite, negative, or inverted price bounds.
    """
    for b_name, b_val in (("min_price", min_price), ("max_price", max_price)):
        if isinstance(b_val, bool) or not isinstance(b_val, (int, float)) or not (0.0 <= float(b_val) < float("inf")):
            raise ValueError(f"{b_name}={b_val!r} must be a finite non-negative number")
    if float(min_price) > float(max_price):
        raise ValueError(f"min_price ({min_price}) must not exceed max_price ({max_price})")
    if not is_lucky_pick_safe(payload):
        return False
    res = payload.get("restaurant")
    if not isinstance(res, dict):
        return False
    rec = res.get("recommendation")
    if not isinstance(rec, dict):
        return False
    fd = rec.get("featured_dish")
    if not isinstance(fd, dict):
        return False
    price = fd.get("price")
    if isinstance(price, bool) or not isinstance(price, (int, float)):
        return False
    return float(min_price) <= float(price) <= float(max_price)


def filter_demo_api_payload(payload: object, min_rating: float = DEMO_MIN_FEED_RATING) -> object:
    """Filter unsafe/kaomoji or low-rated (< min_rating) items out of demo feed responses.

    Purpose:
        Keep 100% genuine database records (DEC-014) without mutating any field values,
        while preventing kaomoji, sensitive keywords, or 3.0-star outliers from appearing
        in flagship Home/Explore showcase frames. Items without a numeric `rating` field
        pass the rating check unchanged.
    Args:
        payload: Parsed JSON list/dict/primitive returned by backend API.
        min_rating: Minimum allowed numeric rating when `rating` is present on a restaurant item.
    Returns:
        Filtered JSON-compatible structure with original field values intact.
    Raises:
        ValueError: If `min_rating` is boolean or non-finite.
    """
    if isinstance(min_rating, bool) or not isinstance(min_rating, (int, float)) or not (0.0 <= float(min_rating) <= 5.0):
        raise ValueError(f"min_rating={min_rating!r} must be a number in [0.0, 5.0]")

    def _passes_item(item: dict) -> bool:
        name, dish_name = _extract_restaurant_names(item)
        if not is_demo_safe_restaurant(name, dish_name):
            return False
        rating_val = item.get("rating")
        if isinstance(rating_val, (int, float)) and not isinstance(rating_val, bool):
            if float(rating_val) < float(min_rating):
                return False
        return True

    if isinstance(payload, list):
        filtered = []
        for item in payload:
            if isinstance(item, dict) and "latitude" in item and "name" in item:
                if not _passes_item(item):
                    continue
            filtered.append(filter_demo_api_payload(item, min_rating=min_rating))
        return filtered
    if isinstance(payload, dict):
        out: dict = {}
        for k, v in payload.items():
            out[k] = filter_demo_api_payload(v, min_rating=min_rating)
        hero = out.get("hero_restaurant")
        if isinstance(hero, dict) and "name" in hero:
            if not _passes_item(hero):
                recs = out.get("recommended_restaurants")
                if isinstance(recs, list) and recs:
                    out["hero_restaurant"] = recs.pop(0)
                else:
                    out["hero_restaurant"] = None
        return out
    return payload


def validate_scene_keys(scene_keys: Sequence[str] | None) -> tuple[str, ...]:
    """Validate optional selective scene keys without side effects."""
    if scene_keys is None:
        return VALID_SCENE_KEYS
    keys = tuple(dict.fromkeys(scene_keys))
    if not keys:
        raise ValueError("scene_keys must not be empty")
    unknown = [k for k in keys if k not in VALID_SCENE_KEYS]
    if unknown:
        raise ValueError(f"Unknown scene keys: {unknown}. Valid: {VALID_SCENE_KEYS}")
    return keys


@dataclass(frozen=True)
class CaptureTapEvent:
    """Normalized touch/tap coordinate inside the mobile viewport."""

    t: float
    x_norm: float
    y_norm: float
    label: str = ""
    kind: str = "cta"


@dataclass(frozen=True)
class CaptureSceneResult:
    """Metadata for one captured app scene."""

    key: str
    fps: int
    duration_s: float
    frame_count: int
    tap_events: list[CaptureTapEvent]


class _QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


class _ThreadingTCPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True


def validate_capture_inputs(web_dir: Path, fps: int) -> None:
    """Validate built Flutter Web directory and target frame rate."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    if not web_dir.exists() or not web_dir.is_dir():
        raise FileNotFoundError(f"Flutter web build directory not found: {web_dir}")
    index_file = web_dir / "index.html"
    if not index_file.is_file() or index_file.stat().st_size == 0:
        raise FileNotFoundError(f"Missing or empty Flutter web index.html: {index_file}")


def validate_capture_manifest(captures_dir: Path, required_keys: tuple[str, ...]) -> dict:
    """Validate captured manifest.json and ensure every scene has non-empty JPEG frames."""
    manifest_path = captures_dir / "manifest.json"
    if not manifest_path.is_file():
        raise FileNotFoundError(f"Capture manifest not found: {manifest_path}")
    raw = json.loads(manifest_path.read_text(encoding="utf-8"))
    scenes_map = raw.get("scenes", {})
    if not isinstance(scenes_map, dict):
        raise ValueError("Invalid manifest structure: 'scenes' must be a dict")

    for key in required_keys:
        if key not in scenes_map:
            raise FileNotFoundError(f"Missing captured scene '{key}' in manifest")
        scene_dir = captures_dir / key
        if not scene_dir.is_dir():
            raise FileNotFoundError(f"Missing captured scene directory: {scene_dir}")
        frame_count = int(scenes_map[key].get("frame_count", 0))
        if frame_count <= 0:
            raise ValueError(f"Captured scene '{key}' has 0 frames")
        first_frame = scene_dir / "frame_0000.jpg"
        if not first_frame.is_file() or first_frame.stat().st_size == 0:
            raise FileNotFoundError(f"Missing or empty frame_0000.jpg in {scene_dir}")
    return raw


def _start_static_server(web_dir: Path) -> tuple[_ThreadingTCPServer, int]:
    handler = functools.partial(_QuietHandler, directory=str(web_dir))
    server = _ThreadingTCPServer(("127.0.0.1", 0), handler)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    return server, port


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _is_backend_healthy(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=2.0) as resp:
            return resp.status == 200
    except Exception:
        return False


def _start_isolated_backend(root_dir: Path, port: int, database_url: str) -> subprocess.Popen[bytes]:
    """Launch isolated FastAPI uvicorn process against `ptc1_demo` with portable `evn/` Python priority.

    Purpose:
        Start an independent demo API server whose clock (`PTC1_DEMO_ISO_NOW`) and
        database (`ptc1_demo`) never touch production `ptc1_db`.
    Args:
        root_dir: Repository root directory (`cwd` for uvicorn so `/uploads` mounts correctly).
        port: Local loopback port bound exclusively by this demo backend.
        database_url: Isolated `ptc1_demo` SQLAlchemy/PostgreSQL connection URI.
    Returns:
        Running `subprocess.Popen` handle once `/health` or `/docs` responds healthy.
    Raises:
        RuntimeError: If uvicorn exits early or does not become healthy within 25s.
    """
    # Prioritize portable evn/venv (REQ-121/REQ-139) before legacy .venv or sys.executable
    py_candidates = (
        root_dir / "evn" / "venv" / "Scripts" / "python.exe",
        root_dir / ".venv" / "Scripts" / "python.exe",
    )
    py_exe = next((str(p) for p in py_candidates if p.is_file()), sys.executable)
    env = {
        **os.environ,
        "DATABASE_URL": database_url,
        "AUTO_SEED_INITIAL_DATA": "false",
        "PTC1_DEMO_ISO_NOW": DEMO_CAPTURE_ISO_TIME,
    }
    popen_kwargs: dict[str, object] = {}
    if os.name == "nt":
        # Create a dedicated process group so `finally` cleanup can kill child workers cleanly
        popen_kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
    proc = subprocess.Popen(
        [py_exe, "-m", "uvicorn", "server.app.main:app", "--host", "127.0.0.1", "--port", str(port)],
        cwd=str(root_dir),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        **popen_kwargs,
    )
    deadline = time.monotonic() + 25.0
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"Demo backend uvicorn exited early with code {proc.returncode}")
        if _is_backend_healthy(port):
            return proc
        time.sleep(0.4)
    proc.terminate()
    proc.wait(timeout=5)
    raise RuntimeError(f"Demo backend did not become healthy on port {port} within 25s")


def _prewarm_demo_routes(
    backend_base_url: str,
    restaurant_ids: Sequence[int] = (HERO_CONTINUITY_RESTAURANT_ID, 338),
) -> None:
    """Pre-warm OSRM route cache for walk & motorbike so MapScene renders routes immediately."""
    for rid in restaurant_ids:
        for mode in ("motorbike", "walk"):
            url = (
                f"{backend_base_url}/api/v1/restaurants/{rid}/route"
                f"?user_lat=21.006256&user_lon=105.932365&mode={mode}"
            )
            try:
                with urllib.request.urlopen(url, timeout=8.0):
                    pass
            except Exception as exc:
                logger.debug("Prewarm route (%s, %s) skipped: %s", rid, mode, exc)


def _launch_browser(playwright_obj):
    for kwargs in (
        {"headless": True},
        {"headless": True, "channel": "msedge"},
        {"headless": True, "channel": "chrome"},
    ):
        try:
            return playwright_obj.chromium.launch(**kwargs)
        except Exception:
            continue
    return playwright_obj.chromium.launch(headless=True)


def _enable_semantics(page: Page) -> None:
    try:
        page.evaluate("""() => {
            const p = document.querySelector('flt-semantics-placeholder');
            if (p) {
                p.focus();
                p.click();
            }
        }""")
    except Exception as exc:
        logger.debug("Enable semantics skipped: %s", exc)


def _click_norm(
    page: Page,
    x_norm: float,
    y_norm: float,
    t_local: float,
    taps: list[CaptureTapEvent],
    label: str = "",
    kind: str = "cta",
) -> None:
    x = round(x_norm * 390.0)
    y = round(y_norm * 844.0)
    page.mouse.click(x, y)
    taps.append(CaptureTapEvent(t=round(t_local, 3), x_norm=x_norm, y_norm=y_norm, label=label, kind=kind))


def resample_frames_to_cfr(
    samples: list[tuple[float, bytes]],
    scene_dir: Path,
    duration_s: float,
    fps: int,
) -> int:
    """Resample timestamped JPEG samples into an exact CFR frame_XXXX.jpg sequence."""
    if fps <= 0:
        raise ValueError("fps must be positive")
    if duration_s <= 0:
        raise ValueError("duration_s must be positive")
    if not samples:
        raise RuntimeError(f"No frames captured for {scene_dir.name}")

    ordered = sorted(samples, key=lambda item: item[0])
    scene_dir.mkdir(parents=True, exist_ok=True)
    for old_file in scene_dir.glob("frame_*.jpg"):
        old_file.unlink()

    total_frames = max(1, int(round(duration_s * fps)))
    sample_idx = 0
    for out_idx in range(total_frames):
        target_t = out_idx / float(fps)
        while sample_idx + 1 < len(ordered) and ordered[sample_idx + 1][0] <= target_t:
            sample_idx += 1
        (scene_dir / f"frame_{out_idx:04d}.jpg").write_bytes(ordered[sample_idx][1])
    return total_frames


def _schedule_smooth_scroll(
    actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]],
    page: Page,
    start_t: float,
    x: int,
    y: int,
    total_dy: int,
    steps: int = 24,
    step_interval_s: float = 0.035,
) -> None:
    """Schedule eased one-way wheel ticks (smooth bell-curve velocity) for natural human scrolling."""
    n = max(1, steps)
    # Sử dụng phân bố vận tốc hình chuông sin^2 để bắt đầu êm, lướt mượt và giảm tốc tự nhiên khi dừng
    weights = [1.0 - abs(2.0 * ((i + 0.5) / n) - 1.0) + 0.18 for i in range(n)]
    w_sum = sum(weights) or 1.0
    for i, w in enumerate(weights):
        t_tick = start_t + i * step_interval_s
        dy_step = total_dy * (w / w_sum)

        def _tick(_t: float, _taps: list[CaptureTapEvent], _dy: float = dy_step, _first: bool = (i == 0)) -> None:
            if _first:
                page.mouse.move(x, y)
            page.mouse.wheel(0, _dy)

        actions.append((t_tick, _tick))


def _record_timed_segment(
    page: Page,
    scene_dir: Path,
    duration_s: float,
    fps: int,
    scheduled_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]],
) -> CaptureSceneResult:
    """Capture live Flutter Web frames via CDP Page.startScreencast and resample to CFR."""
    samples: list[tuple[float, bytes]] = []
    tap_events: list[CaptureTapEvent] = []
    actions = sorted(scheduled_actions, key=lambda item: item[0])
    next_action_idx = 0

    # Guarantee crisp frame 0 before any animation or screencast delta arrives
    samples.append((0.0, page.screenshot(type="jpeg", quality=93)))

    cdp = None
    recording = [True]
    start_t = time.monotonic()

    try:
        cdp = page.context.new_cdp_session(page)

        def _on_screencast_frame(params: dict) -> None:
            session_id = params.get("sessionId")
            if session_id is not None and cdp is not None:
                try:
                    cdp.send("Page.screencastFrameAck", {"sessionId": session_id})
                except Exception as exc:
                    logger.debug("screencastFrameAck failed: %s", exc)
            if not recording[0]:
                return
            raw_b64 = params.get("data")
            if raw_b64:
                now_rel = max(0.0, time.monotonic() - start_t)
                samples.append((now_rel, base64.b64decode(raw_b64)))

        cdp.on("Page.screencastFrame", _on_screencast_frame)
        cdp.send(
            "Page.startScreencast",
            {
                "format": "jpeg",
                "quality": 93,
                "maxWidth": 780,
                "maxHeight": 1688,
                "everyNthFrame": 1,
            },
        )
    except Exception:
        cdp = None

    try:
        while True:
            now = time.monotonic() - start_t
            while next_action_idx < len(actions) and now >= actions[next_action_idx][0]:
                _, fn = actions[next_action_idx]
                fn(now, tap_events)
                next_action_idx += 1

            if cdp is None:
                samples.append((now, page.screenshot(type="jpeg", quality=93)))
            else:
                page.wait_for_timeout(16)

            if time.monotonic() - start_t >= duration_s:
                break
    finally:
        recording[0] = False
        if cdp is not None:
            try:
                cdp.send("Page.stopScreencast")
            except Exception as exc:
                logger.debug("Page.stopScreencast failed: %s", exc)
            try:
                cdp.detach()
            except Exception as exc:
                logger.debug("CDP detach failed: %s", exc)

    total_frames = resample_frames_to_cfr(samples, scene_dir, duration_s, fps)
    return CaptureSceneResult(
        key=scene_dir.name,
        fps=fps,
        duration_s=duration_s,
        frame_count=total_frames,
        tap_events=tap_events,
    )


def _has_aria_text(page: Page, text: str, min_cy: float = 0.0, max_cy: float = 844.0) -> bool:
    """Check whether any visible Flutter semantics node in [min_cy, max_cy] matches text."""
    _enable_semantics(page)
    target = unicodedata.normalize("NFC", text).strip()
    try:
        return bool(
            page.evaluate(
                """([target, minCy, maxCy]) => {
                    const els = Array.from(document.querySelectorAll('flt-semantics, button, [role="button"], [role="tab"]'));
                    for (const el of els) {
                        const aria = (el.getAttribute('aria-label') || '').normalize('NFC').trim();
                        const txt = (el.innerText || '').normalize('NFC').trim();
                        if ((aria && aria.includes(target)) || (txt && txt.includes(target))) {
                            const r = el.getBoundingClientRect();
                            if (r.width > 2 && r.height > 2) {
                                const cy = r.top + r.height / 2;
                                if (cy >= minCy && cy <= maxCy) return true;
                            }
                        }
                    }
                    return false;
                }""",
                [target, min_cy, max_cy],
            )
        )
    except Exception:
        return False


def _try_click_aria(
    page: Page,
    text_candidates: tuple[str, ...],
    t_local: float,
    taps: list[CaptureTapEvent],
    fallback_norm: tuple[float, float] | None,
    label: str,
    exact: bool = False,
    y_frac: float = 0.5,
    min_cy: float = 0.0,
    max_cy: float = 844.0,
    max_cx: float = 390.0,
    kind: str = "cta",
) -> bool:
    """Click a visible Flutter semantics/button node matching text within [0..max_cx] x [min_cy..max_cy]."""
    _enable_semantics(page)
    for text in text_candidates:
        try:
            target = unicodedata.normalize("NFC", text).strip()
            coords = page.evaluate(
                """([target, exact, yFrac, minCy, maxCy, maxCx]) => {
                    const els = Array.from(document.querySelectorAll('flt-semantics, button, [role="button"], [role="tab"]'));
                    const matches = [];
                    for (const el of els) {
                        const aria = (el.getAttribute('aria-label') || '').normalize('NFC').trim();
                        const txt = (el.innerText || '').normalize('NFC').trim();
                        const hit = exact
                            ? (aria === target || txt === target)
                            : ((aria && aria.includes(target)) || (txt && txt.includes(target)));
                        if (!hit) continue;
                        const r = el.getBoundingClientRect();
                        if (r.width <= 2 || r.height <= 2) continue;
                        const cx = r.left + r.width / 2;
                        const cy = r.top + r.height * yFrac;
                        if (cx < 0 || cx > maxCx || cy < minCy || cy > maxCy) continue;
                        matches.push({ cx, cy, area: r.width * r.height });
                    }
                    matches.sort((a, b) => a.area - b.area);
                    return matches.length > 0 ? matches[0] : null;
                }""",
                [target, exact, y_frac, min_cy, max_cy, max_cx],
            )
            if coords:
                cx = float(coords["cx"])
                cy = float(coords["cy"])
                page.mouse.click(cx, cy)
                taps.append(
                    CaptureTapEvent(
                        t=round(t_local, 3),
                        x_norm=round(cx / 390.0, 4),
                        y_norm=round(cy / 844.0, 4),
                        label=label,
                        kind=kind,
                    )
                )
                return True
        except Exception:
            continue
    if fallback_norm is not None:
        _click_norm(page, fallback_norm[0], fallback_norm[1], t_local, taps, label=label, kind=kind)
        return True
    return False


def _fill_tab2_body_input_by_index(
    page: Page,
    input_index: int,
    value: str,
    t_local: float,
    taps: list[CaptureTapEvent],
    tap_label: str = "",
) -> bool:
    """Focus and type into the N-th visible `<input>` inside OnboardingSurveyDialog Tab 2.

    Purpose:
        Tab 2 (`Thể chất`) mounts three borderless numeric `TextField`s in visual reading order:
        0 -> `Chiều cao (cm)`, 1 -> `Cân nặng (kg)`, 2 -> `Năm sinh`. Targeting visible `<input>`
        elements sorted by `(row, left)` guarantees Flutter Web's text editing host receives keystrokes.
    """
    _enable_semantics(page)
    coords = page.evaluate(
        """(idx) => {
            const raw = Array.from(document.querySelectorAll('flt-semantics[role="textbox"], input:not([type="checkbox"]):not([type="radio"])'));
            const visible = [];
            for (const el of raw) {
                const r = el.getBoundingClientRect();
                if (r.width > 24 && r.height > 14 && r.top > 240 && r.bottom < 740 && r.left >= 10 && r.right <= 380) {
                    visible.push({ cx: r.left + r.width / 2, cy: r.top + r.height / 2, row: Math.round(r.top / 32), left: r.left });
                }
            }
            visible.sort((a, b) => (a.row - b.row) || (a.left - b.left));
            return idx >= 0 && idx < visible.length ? visible[idx] : null;
        }""",
        input_index,
    )
    if coords is None:
        # Fallback: exact measured centers of Tab 2 TextFields in 390x844 viewport
        fallback_pts = ((112.0, 461.0), (278.0, 461.0), (112.0, 551.0))
        if 0 <= input_index < len(fallback_pts):
            cx, cy = fallback_pts[input_index]
        else:
            return False
    else:
        cx = float(coords["cx"])
        cy = float(coords["cy"])

    page.mouse.click(cx, cy)
    page.wait_for_timeout(110)
    page.keyboard.press("Control+A")
    page.keyboard.type(value, delay=12)
    page.wait_for_timeout(60)
    if input_index == 2:
        try:
            page.evaluate("() => { if (document.activeElement && document.activeElement.blur) document.activeElement.blur(); }")
        except Exception as exc:
            logger.debug("Blur active element skipped: %s", exc)
    if tap_label:
        taps.append(
            CaptureTapEvent(
                t=round(t_local, 3),
                x_norm=round(cx / 390.0, 4),
                y_norm=round(cy / 844.0, 4),
                label=tap_label,
                kind="typing",
            )
        )
    return True


def _fill_register_input(page: Page, placeholder: str, value: str) -> None:
    _enable_semantics(page)
    page.wait_for_timeout(150)
    target = unicodedata.normalize("NFC", placeholder).strip()
    coords = page.evaluate(
        """(target) => {
            const els = Array.from(document.querySelectorAll('input, textarea'));
            for (const el of els) {
                const aria = (el.getAttribute('aria-label') || '').normalize('NFC').trim();
                const ph = (el.placeholder || '').normalize('NFC').trim();
                if (aria === target || ph === target || aria.includes(target) || ph.includes(target)) {
                    const r = el.getBoundingClientRect();
                    if (r.width > 2 && r.height > 2) {
                        return { cx: r.left + r.width / 2, cy: r.top + r.height / 2 };
                    }
                }
            }
            return null;
        }""",
        target,
    )
    if coords:
        page.mouse.click(float(coords["cx"]), float(coords["cy"]))
        page.wait_for_timeout(120)
        page.keyboard.press("Control+A")
        page.keyboard.type(value, delay=12)
        page.wait_for_timeout(120)
        return
    raise RuntimeError(f"Could not locate register input with placeholder/label: {placeholder!r}")


def _type_into_search_box(
    page: Page,
    query: str,
    t_local: float,
    taps: list[CaptureTapEvent],
    label: str = "type_search_query",
) -> None:
    """Focus the top SearchScreen input box and type a Vietnamese query string.

    Purpose:
        Drive live search filtering in `scene_3_search` with real keyboard events so Flutter's
        200ms debounce and `_applyFilter` trigger naturally.
    Args:
        page: Active Playwright Page (`390x844` mobile viewport).
        query: Search keyword to type (e.g. `"Bún"`).
        t_local: Scene-local timestamp in seconds.
        taps: Mutable tap event accumulator for `manifest.json`.
        label: Action label recorded in `CaptureTapEvent`.
    Returns:
        None.
    """
    _enable_semantics(page)
    coords = page.evaluate(
        """() => {
            const els = Array.from(document.querySelectorAll('flt-semantics[role="textbox"], input:not([type="checkbox"]):not([type="radio"])'));
            for (const el of els) {
                const r = el.getBoundingClientRect();
                if (r.width > 80 && r.height > 14 && r.top >= 0 && r.bottom <= 110) {
                    return { cx: r.left + r.width / 2, cy: r.top + r.height / 2 };
                }
            }
            return null;
        }"""
    )
    cx = float(coords["cx"]) if coords else 210.0
    cy = float(coords["cy"]) if coords else 36.0
    page.mouse.click(cx, cy)
    page.wait_for_timeout(80)
    page.keyboard.type(query, delay=40)
    taps.append(
        CaptureTapEvent(
            t=round(t_local, 3),
            x_norm=round(cx / 390.0, 4),
            y_norm=round(cy / 844.0, 4),
            label=label,
            kind="typing",
        )
    )


def _click_dish_sheet_heart(
    page: Page,
    t_local: float,
    taps: list[CaptureTapEvent],
    label: str = "save_fav_dish",
) -> None:
    """Click the favourite-dish heart IconButton inside the open Dish Nutrition Bottom Sheet.

    Purpose:
        Save `Há cảo tôm tươi hấp xửng tre` in `scene_5_detail` so `scene_6_memory` displays
        both saved restaurant (`Dan Dan`) and saved dish (`Há cảo tôm tươi`) in 2-tier Favourites.
    Args:
        page: Active Playwright Page with the Dish Nutrition Bottom Sheet open.
        t_local: Scene-local timestamp in seconds.
        taps: Mutable tap event accumulator for `manifest.json`.
        label: Action label recorded in `CaptureTapEvent`.
    Returns:
        None.
    """
    _enable_semantics(page)
    coords = page.evaluate(
        """() => {
            const els = Array.from(document.querySelectorAll('flt-semantics[role="button"], button, [role="button"]'));
            const candidates = [];
            for (const el of els) {
                const r = el.getBoundingClientRect();
                if (r.width >= 18 && r.width <= 68 && r.height >= 18 && r.height <= 68) {
                    const cx = r.left + r.width / 2;
                    const cy = r.top + r.height / 2;
                    if (cx >= 310 && cx <= 385 && cy >= 380 && cy <= 680) {
                        candidates.push({ cx, cy });
                    }
                }
            }
            candidates.sort((a, b) => a.cy - b.cy);
            return candidates.length > 0 ? candidates[0] : null;
        }"""
    )
    cx = float(coords["cx"]) if coords else 352.0
    cy = float(coords["cy"]) if coords else 495.0
    page.mouse.click(cx, cy)
    taps.append(
        CaptureTapEvent(
            t=round(t_local, 3),
            x_norm=round(cx / 390.0, 4),
            y_norm=round(cy / 844.0, 4),
            label=label,
            kind="cta",
        )
    )


def _rewrite_api_url(url: str, backend_base_url: str | None) -> str:
    if not backend_base_url:
        return url
    parsed = urllib.parse.urlsplit(url)
    target = urllib.parse.urlsplit(backend_base_url)
    return urllib.parse.urlunsplit((target.scheme, target.netloc, parsed.path, parsed.query, parsed.fragment))


def _install_demo_safety_routes(
    page: Page,
    backend_base_url: str | None = None,
    image_cache: dict[str, tuple[bytes, str]] | None = None,
) -> None:
    """Route Flutter API/upload requests to isolated demo backend, filter unsafe items, and serve cached images.

    Purpose:
        Keep Flutter Web requests isolated to the temporary demo backend, serve local
        `/uploads/...` files (including WebP license proofs) with CORS headers for CanvasKit,
        and fulfill pre-fetched remote CDN images from RAM at 0ms.
    Args:
        page: Active Playwright `Page` instance.
        backend_base_url: Loopback URL of the isolated uvicorn backend (e.g. `http://127.0.0.1:51234`).
        image_cache: Optional pre-fetched map of `{url: (bytes, mime_type)}`.
    Returns:
        None.
    """
    seen_lucky_ids: list[int] = []
    cached_images = image_cache or {}
    uploads_root = (REPO_ROOT / "uploads").resolve()

    def _handle_local_uploads(route: Route) -> None:
        """Serve local `uploads/` assets (e.g., WebP license proofs) safely with CORS for CanvasKit."""
        if route.request.method == "OPTIONS":
            route.fulfill(
                status=204,
                headers={
                    "access-control-allow-origin": "*",
                    "access-control-allow-headers": "*",
                    "access-control-allow-methods": "GET,OPTIONS",
                },
            )
            return
        parsed_req = urllib.parse.urlsplit(route.request.url)
        raw_path = urllib.parse.unquote(parsed_req.path or "")
        # Reject raw traversal tokens before resolving (S3)
        if ".." in raw_path.replace("\\", "/").split("/"):
            route.fulfill(status=403, body=b"Forbidden")
            return
        rel_path = raw_path.lstrip("/")
        if not rel_path.startswith("uploads/"):
            route.continue_()
            return
        target = (REPO_ROOT / rel_path).resolve()
        try:
            target.relative_to(uploads_root)
        except ValueError:
            route.fulfill(status=403, body=b"Forbidden")
            return
        if target.is_file():
            body = target.read_bytes()
            mime = _sniff_image_mime(body)
            if mime is not None:
                route.fulfill(
                    status=200,
                    body=body,
                    headers={
                        "content-type": mime,
                        "access-control-allow-origin": "*",
                        "cache-control": "public, max-age=86400",
                    },
                )
                return
        if backend_base_url:
            target_url = _rewrite_api_url(route.request.url, backend_base_url)
            resp = route.fetch(url=target_url)
            route.fulfill(status=resp.status, headers=_forward_headers(resp), body=resp.body())
            return
        route.continue_()

    def _handle_cached_image(route: Route) -> None:
        if route.request.method == "OPTIONS":
            route.fulfill(
                status=204,
                headers={
                    "access-control-allow-origin": "*",
                    "access-control-allow-headers": "*",
                    "access-control-allow-methods": "GET,OPTIONS",
                },
            )
            return
        hit = cached_images.get(route.request.url)
        if hit is not None:
            body, mime = hit
            route.fulfill(
                status=200,
                body=body,
                headers={
                    "content-type": mime,
                    "access-control-allow-origin": "*",
                    "cache-control": "public, max-age=86400",
                },
            )
            return
        route.continue_()

    def _forward_headers(resp) -> dict[str, str]:
        headers = {k.lower(): v for k, v in resp.headers.items()}
        headers["access-control-allow-origin"] = "*"
        headers["access-control-allow-headers"] = "*"
        headers["access-control-allow-methods"] = "GET,POST,PUT,DELETE,OPTIONS"
        return headers

    def _handle_lucky_pick(route: Route) -> None:
        if route.request.method == "OPTIONS":
            route.fulfill(status=204, headers={
                "access-control-allow-origin": "*",
                "access-control-allow-headers": "*",
                "access-control-allow-methods": "GET,POST,PUT,DELETE,OPTIONS",
            })
            return

        base_url = _rewrite_api_url(route.request.url, backend_base_url)
        parsed = urllib.parse.urlsplit(base_url)
        qs = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
        base_seed = int(qs["seed"][0]) if "seed" in qs and qs["seed"][0].isdigit() else 101

        # Lấy trực tiếp từ 1 truy vấn /api/v1/recommendations/contextual thật (~140ms) thay vì quay vòng 48 request
        # để tránh trễ animation Gacha mà vẫn giữ nguyên 100% bản ghi thật từ Backend (DEC-014):
        # - Lần quay 1: chọn quán sạch nằm trong trần ngân sách [40k..80k] khác Dan Dan để minh họa "Lắc Quán Khác".
        # - Lần quay 2+: chọn đúng Dan Dan (id=164, 45.000đ, 487m, 280 kcal) để nối liền mạch sang Cảnh 5 -> 6 -> 7.
        want_hero = len(seen_lucky_ids) >= 1
        ctx_qs = {k: v for k, v in qs.items() if k != "exclude_restaurant_id"}
        ctx_path = parsed.path.replace("/lucky-pick", "/contextual")
        ctx_url = urllib.parse.urlunsplit(
            (parsed.scheme, parsed.netloc, ctx_path, urllib.parse.urlencode(ctx_qs, doseq=True), parsed.fragment)
        )
        ctx_resp = route.fetch(url=ctx_url)
        if ctx_resp.status == 200:
            try:
                ctx_payload = json.loads(ctx_resp.text())
                candidates: list[dict] = []
                if isinstance(ctx_payload.get("hero_restaurant"), dict):
                    candidates.append(ctx_payload["hero_restaurant"])
                if isinstance(ctx_payload.get("recommended_restaurants"), list):
                    candidates.extend(
                        r for r in ctx_payload["recommended_restaurants"] if isinstance(r, dict)
                    )
                chosen_res: dict | None = None
                if want_hero:
                    chosen_res = next(
                        (r for r in candidates if r.get("id") == HERO_CONTINUITY_RESTAURANT_ID),
                        None,
                    )
                    if chosen_res is None:
                        # Khi top 10 bị giới hạn 2 quán/danh mục theo opinion vừa chọn, truy vấn pool ngữ cảnh chung cùng tọa độ
                        # để lấy nguyên bản ghi Dan Dan thật (id=164, 487m, 45.000đ, 280 kcal) từ Backend
                        neutral_qs = {k: v for k, v in ctx_qs.items() if k != "user_id"}
                        neutral_url = urllib.parse.urlunsplit(
                            (parsed.scheme, parsed.netloc, ctx_path, urllib.parse.urlencode(neutral_qs, doseq=True), parsed.fragment)
                        )
                        neutral_resp = route.fetch(url=neutral_url)
                        if neutral_resp.status == 200:
                            neutral_data = json.loads(neutral_resp.text())
                            neutral_cands = []
                            if isinstance(neutral_data.get("hero_restaurant"), dict):
                                neutral_cands.append(neutral_data["hero_restaurant"])
                            if isinstance(neutral_data.get("recommended_restaurants"), list):
                                neutral_cands.extend(
                                    r for r in neutral_data["recommended_restaurants"] if isinstance(r, dict)
                                )
                            chosen_res = next(
                                (r for r in neutral_cands if r.get("id") == HERO_CONTINUITY_RESTAURANT_ID),
                                None,
                            )
                if chosen_res is None:
                    for cand in candidates:
                        cid = cand.get("id")
                        if not want_hero and cid == HERO_CONTINUITY_RESTAURANT_ID:
                            continue
                        if isinstance(cid, int) and cid in seen_lucky_ids:
                            continue
                        rating_v = cand.get("rating")
                        if isinstance(rating_v, (int, float)) and float(rating_v) < DEMO_MIN_FEED_RATING:
                            continue
                        probe = {"context": ctx_payload.get("context"), "restaurant": cand, "quote": ""}
                        if not is_lucky_pick_safe(probe):
                            continue
                        if not want_hero and not is_budget_fit_lucky_pick(probe, 40000.0, 80000.0):
                            continue
                        chosen_res = cand
                        break
                if chosen_res is not None:
                    cid = chosen_res.get("id")
                    if isinstance(cid, int):
                        seen_lucky_ids.append(cid)
                    lucky_out = {
                        "context": ctx_payload.get("context"),
                        "restaurant": chosen_res,
                        "quote": (
                            "Tín hiệu từ vũ trụ: Quán này đang chờ bạn ghé!"
                            if want_hero
                            else "Khỏi cần nghĩ nữa, hôm nay ăn quán này là chuẩn bài!"
                        ),
                    }
                    headers = _forward_headers(ctx_resp)
                    headers["content-type"] = "application/json; charset=utf-8"
                    route.fulfill(
                        status=200,
                        headers=headers,
                        body=json.dumps(lucky_out, ensure_ascii=False),
                    )
                    return
            except Exception as exc:
                logger.warning("Lucky-pick parse/contextual handling failed: %s", exc)

        raise RuntimeError("Gacha returned no demo-safe restaurant from contextual pool")

    def _handle_restaurant_feeds(route: Route) -> None:
        if route.request.method == "OPTIONS":
            route.fulfill(status=204, headers={
                "access-control-allow-origin": "*",
                "access-control-allow-headers": "*",
                "access-control-allow-methods": "GET,POST,PUT,DELETE,OPTIONS",
            })
            return

        target_url = _rewrite_api_url(route.request.url, backend_base_url)
        try:
            resp = route.fetch(url=target_url)
        except Exception as exc:
            logger.warning("Aborted feed request after transport error (%s): %s", target_url, exc)
            try:
                route.abort()
            except Exception:
                pass
            return
        if resp.status != 200:
            route.fulfill(response=resp)
            return
        try:
            raw = json.loads(resp.text())
            cleaned = filter_demo_api_payload(raw)
            headers = _forward_headers(resp)
            headers["content-type"] = "application/json; charset=utf-8"
            route.fulfill(
                status=200,
                headers=headers,
                body=json.dumps(cleaned, ensure_ascii=False),
            )
        except Exception:
            route.fulfill(response=resp)

    def _handle_generic_api(route: Route) -> None:
        if route.request.method == "OPTIONS":
            route.fulfill(status=204, headers={
                "access-control-allow-origin": "*",
                "access-control-allow-headers": "*",
                "access-control-allow-methods": "GET,POST,PUT,DELETE,OPTIONS",
            })
            return
        target_url = _rewrite_api_url(route.request.url, backend_base_url)
        try:
            resp = route.fetch(url=target_url)
        except Exception as exc:
            logger.warning("Aborted generic API request after transport error (%s): %s", target_url, exc)
            try:
                route.abort()
            except Exception:
                pass
            return
        headers = _forward_headers(resp)
        route.fulfill(status=resp.status, headers=headers, body=resp.body())

    def _handle_current_weather(route: Route) -> None:
        if route.request.method == "OPTIONS":
            route.fulfill(status=204, headers={
                "access-control-allow-origin": "*",
                "access-control-allow-headers": "*",
                "access-control-allow-methods": "GET,POST,PUT,DELETE,OPTIONS",
            })
            return
        target_url = _rewrite_api_url(route.request.url, backend_base_url)
        try:
            resp = route.fetch(url=target_url)
        except Exception as exc:
            logger.warning("Aborted weather request after transport error (%s): %s", target_url, exc)
            try:
                route.abort()
            except Exception:
                pass
            return
        if resp.status != 200:
            route.fulfill(response=resp)
            return
        try:
            wx = json.loads(resp.text())
            hh = int(extract_demo_clock_hhmm(DEMO_CAPTURE_ISO_TIME).split(":")[0])
            if isinstance(wx, dict) and (hh >= 18 or hh < 6):
                icon_val = str(wx.get("icon") or "")
                if icon_val.endswith("d"):
                    night_icon = icon_val[:-1] + "n"
                    wx["icon"] = night_icon
                    if isinstance(wx.get("icon_url"), str):
                        wx["icon_url"] = wx["icon_url"].replace(f"{icon_val}@", f"{night_icon}@")
            headers = _forward_headers(resp)
            headers["content-type"] = "application/json; charset=utf-8"
            route.fulfill(status=200, headers=headers, body=json.dumps(wx, ensure_ascii=False))
        except Exception:
            route.fulfill(response=resp)

    # IMPORTANT: Playwright evaluates page.route handlers in LIFO order (last registered wins).
    # Register generic port-rewrite routes FIRST so specific safety/filter handlers below take priority.
    if backend_base_url:
        page.route("http://localhost:8001/api/**", _handle_generic_api)
        page.route("http://127.0.0.1:8001/api/**", _handle_generic_api)
        page.route("http://localhost:8000/api/**", _handle_generic_api)
        page.route("http://127.0.0.1:8000/api/**", _handle_generic_api)
    page.route("**/api/v1/weather/current**", _handle_current_weather)
    page.route("**/api/v1/restaurants**", _handle_restaurant_feeds)
    page.route("**/api/v1/recommendations/curated-hub**", _handle_restaurant_feeds)
    page.route("**/api/v1/recommendations/contextual**", _handle_restaurant_feeds)
    page.route("**/api/v1/recommendations/lucky-pick**", _handle_lucky_pick)
    # Serve local /uploads/** (license proofs & badge icons) directly with CORS headers for CanvasKit
    page.route("**/uploads/**", _handle_local_uploads)
    if cached_images:
        page.route(lambda u: u in cached_images, _handle_cached_image)


def capture_all_demo_scenes(
    root_dir: Path,
    web_dir: Path,
    output_dir: Path,
    fps: int = 30,
    scene_keys: Sequence[str] | None = None,
    demo_email: str | None = None,
    demo_password: str | None = None,
) -> Path:
    """Clone isolated demo DB, run backend + Flutter Web, and capture 7 real Mobile scenes.

    Purpose:
        Execute the full end-to-end Mobile journey (`Onboarding` -> `Home` -> `Search` ->
        `Explore/Gacha` -> `RestaurantDetail + Donut Macro + Reviews` -> `Favourites & History` ->
        `Map Radius + OSRM Route + Satellite`) against an isolated temporary clone `ptc1_demo`.
    Args:
        root_dir: Repository root directory containing `.env` and `server/`.
        web_dir: Built Flutter Web release directory (`mobile/build/web`).
        output_dir: Destination folder for `manifest.json` and `scene_*/frame_XXXX.jpg`.
        fps: Target constant frame rate (default 30).
        scene_keys: Optional subset of `VALID_SCENE_KEYS` for selective re-capture.
        demo_email: Optional override email for the demo diner registration.
        demo_password: Optional override password for the demo diner registration.
    Returns:
        Path to the written `manifest.json`.
    Raises:
        ValueError / FileNotFoundError / RuntimeError: When inputs, DB isolation, or UI assertions fail.
    """
    selected_keys = validate_scene_keys(scene_keys)
    validate_capture_inputs(web_dir, fps)
    output_dir.mkdir(parents=True, exist_ok=True)

    load_dotenv(root_dir / ".env")
    src_db_url = os.environ.get("DATABASE_URL")
    if not src_db_url:
        raise RuntimeError("DATABASE_URL not found in environment or .env")

    email = demo_email or os.environ.get("PTC1_DEMO_EMAIL", "minhanh@ptc1.vn")
    password = demo_password or os.environ.get("PTC1_DEMO_PASSWORD", "MinhAnh@2026")
    full_name = "Minh Anh"
    phone = "0987654321"

    manifest_path = output_dir / "manifest.json"
    results: dict[str, dict] = {}
    if scene_keys is not None and manifest_path.is_file():
        try:
            existing = json.loads(manifest_path.read_text(encoding="utf-8"))
            if isinstance(existing.get("scenes"), dict):
                for k, v in existing["scenes"].items():
                    if k in VALID_SCENE_KEYS:
                        results[k] = v
        except Exception:
            pass

    def _flush_manifest() -> Path:
        head_commit_local = ""
        try:
            head_commit_local = (
                subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=str(root_dir), text=True).strip()
            )
        except Exception:
            head_commit_local = ""
        cur_manifest = {
            "fps": fps,
            "build_commit": head_commit_local,
            "clock_hhmm": extract_demo_clock_hhmm(DEMO_CAPTURE_ISO_TIME),
            "viewport": {"width": 390, "height": 844, "device_scale_factor": 2},
            "scenes": results,
        }
        part_m = output_dir / "manifest.json.part"
        part_m.write_text(json.dumps(cur_manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(part_m, manifest_path)
        return manifest_path

    demo_db_url = clone_demo_db(src_db_url, DEFAULT_DEMO_DB_NAME)
    demo_port = _find_free_port()
    backend_base_url = f"http://127.0.0.1:{demo_port}"
    backend_proc: subprocess.Popen[bytes] | None = None
    web_server: _ThreadingTCPServer | None = None

    primary_failed = False
    try:
        assert_isolated_demo_db_connection(demo_db_url, DEFAULT_DEMO_DB_NAME)
        all_urls = _collect_demo_image_urls(demo_db_url)
        image_cache = _prefetch_demo_image_cache(all_urls)
        unique_http = {u.strip() for u in all_urls if isinstance(u, str) and u.strip().startswith(("http://", "https://"))}
        print(f"[capture_demo] Prefetched {len(image_cache)}/{len(unique_http)} unique HTTP images into memory.")
        failed_imgs = sorted(unique_http - set(image_cache.keys()))
        if failed_imgs:
            print(f"[capture_demo] Failed image URLs ({len(failed_imgs)}), sample: {failed_imgs[:5]}")
        url_digests = {
            u: hashlib.sha256(body).hexdigest()
            for u, (body, _) in image_cache.items()
        }
        _seed_demo_hero_reviews(demo_db_url, HERO_CONTINUITY_RESTAURANT_ID, url_digests=url_digests)
        backend_proc = _start_isolated_backend(root_dir, demo_port, demo_db_url)
        _prewarm_demo_routes(backend_base_url, restaurant_ids=(HERO_CONTINUITY_RESTAURANT_ID, 338))
        web_server, web_port = _start_static_server(web_dir)
        app_url = f"http://127.0.0.1:{web_port}/"

        with sync_playwright() as pw:
            browser = _launch_browser(pw)
            try:
                context = browser.new_context(
                    viewport={"width": 390, "height": 844},
                    device_scale_factor=2,
                    locale="vi-VN",
                    timezone_id="Asia/Ho_Chi_Minh",
                    geolocation={"latitude": 21.006256, "longitude": 105.932365},
                    permissions=["geolocation"],
                    is_mobile=True,
                    has_touch=True,
                    service_workers="block",
                )
                context.add_init_script(
                    f"""(() => {{
                        const OrigDate = Date;
                        const targetStart = new OrigDate({json.dumps(DEMO_CAPTURE_ISO_TIME)}).getTime();
                        const realStart = OrigDate.now();
                        const delta = targetStart - realStart;
                        function ShiftedDate(...args) {{
                            if (new.target) {{
                                if (args.length === 0) return new OrigDate(OrigDate.now() + delta);
                                return new OrigDate(...args);
                            }}
                            return new OrigDate(OrigDate.now() + delta).toString();
                        }}
                        ShiftedDate.prototype = OrigDate.prototype;
                        Object.setPrototypeOf(ShiftedDate, OrigDate);
                        ShiftedDate.now = () => OrigDate.now() + delta;
                        ShiftedDate.parse = OrigDate.parse.bind(OrigDate);
                        ShiftedDate.UTC = OrigDate.UTC.bind(OrigDate);
                        window.Date = ShiftedDate;
                    }})();"""
                )
                page = context.new_page()
                _install_demo_safety_routes(page, backend_base_url=backend_base_url, image_cache=image_cache)

                # Mở app và chuẩn bị luồng đăng ký mới -> tự bật OnboardingSurveyDialog
                page.goto(app_url, wait_until="networkidle", timeout=45000)
                page.wait_for_timeout(2800)
                _enable_semantics(page)
                page.wait_for_timeout(400)

                # Chuyển sang tab Cá nhân -> mở modal Đăng ký
                _click_norm(page, 0.875, 0.968, 0.0, [], label="open_account_guest")
                page.wait_for_timeout(1200)
                _try_click_aria(
                    page,
                    ("Đăng nhập / Đăng ký", "Đăng nhập"),
                    0.0,
                    [],
                    fallback_norm=(0.50, 0.30),
                    label="open_auth_modal",
                )
                page.wait_for_timeout(900)
                _try_click_aria(
                    page,
                    ("Đăng ký",),
                    0.0,
                    [],
                    fallback_norm=(0.72, 0.59),
                    label="switch_to_register",
                    exact=True,
                )
                page.wait_for_timeout(700)

                _fill_register_input(page, "Nhập họ và tên", full_name)
                _fill_register_input(page, "Nhập email của bạn", email)
                _fill_register_input(page, "Nhập số điện thoại", phone)
                _fill_register_input(page, "Ít nhất 6 ký tự", password)
                _fill_register_input(page, "Nhập lại mật khẩu", password)
                page.wait_for_timeout(350)

                reg_ok = [False]
                profile_saved_payload: list[dict] = []

                def _on_onboarding_resp(resp) -> None:
                    try:
                        if resp.status in (200, 201) and "/register" in resp.url:
                            reg_ok[0] = True
                        if resp.status == 200 and "/profile" in resp.url and resp.request.method == "PUT":
                            try:
                                profile_saved_payload.append(json.loads(resp.text()))
                            except Exception:
                                profile_saved_payload.append({})
                    except Exception as exc:
                        print(f"[capture_demo] Bỏ qua lỗi đọc response onboarding: {exc}")

                page.on("response", _on_onboarding_resp)
                try:
                    if "scene_1_onboarding" in selected_keys:
                        onboarding_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]] = []

                        def _act(fn):
                            return lambda t_now, taps: fn(t_now, taps)

                        # Mỗi bước cách nhau >= 0.58s để chip nở rộng và layout Wrap ổn định; xong cả 3 danh mục trước mốc 3.0s
                        onboarding_actions.append((0.40, _act(lambda t, taps: _try_click_aria(
                            page, ("Đăng ký ngay",), t, taps, fallback_norm=(0.50, 0.91), label="submit_register", kind="submit"
                        ))))
                        onboarding_actions.append((1.55, _act(lambda t, taps: _try_click_aria(
                            page, ("Phở, Bún & Món nước",), t, taps, fallback_norm=None, label="pick_cat_pho", max_cy=700.0, kind="select"
                        ))))
                        onboarding_actions.append((2.15, _act(lambda t, taps: _try_click_aria(
                            page, ("Cơm & Xôi",), t, taps, fallback_norm=None, label="pick_cat_com", max_cy=700.0, kind="select"
                        ))))
                        onboarding_actions.append((2.75, _act(lambda t, taps: _try_click_aria(
                            page, ("Lẩu & Nướng",), t, taps, fallback_norm=None, label="pick_cat_lau", max_cy=700.0, kind="select"
                        ))))
                        onboarding_actions.append((3.78, _act(lambda t, taps: _try_click_aria(
                            page, ("2. Thể Chất", "Thể chất"), t, taps, fallback_norm=None, label="tab_body", max_cy=685.0, kind="navigate"
                        ))))
                        onboarding_actions.append((4.08, _act(lambda t, taps: _fill_tab2_body_input_by_index(
                            page, 0, "170", t, taps, tap_label="fill_height"
                        ))))
                        onboarding_actions.append((4.48, _act(lambda t, taps: (
                            _fill_tab2_body_input_by_index(page, 1, "70", t, taps, tap_label="fill_weight"),
                            _fill_tab2_body_input_by_index(page, 2, "2003", t, taps, tap_label=""),
                        ))))
                        onboarding_actions.append((5.48, _act(lambda t, taps: _try_click_aria(
                            page, ("Giảm cân / Đốt mỡ",), t, taps, fallback_norm=(0.32, 0.728), label="pick_goal", exact=True, min_cy=540.0, max_cy=770.0, kind="select"
                        ))))
                        onboarding_actions.append((6.78, _act(lambda t, taps: _try_click_aria(
                            page, ("3. Khẩu Vị", "Khẩu vị"), t, taps, fallback_norm=None, label="tab_taste", max_cy=685.0, kind="navigate"
                        ))))
                        onboarding_actions.append((7.38, _act(lambda t, taps: _try_click_aria(
                            page, ("Cay nhẹ", "Cay vừa"), t, taps, fallback_norm=(0.68, 0.35), label="pick_spicy_mild", max_cy=520.0, kind="select"
                        ))))
                        onboarding_actions.append((8.22, _act(lambda t, taps: _try_click_aria(
                            page, ("Sữa", "Sữa bò"), t, taps, fallback_norm=None, label="pick_allergy_milk", max_cy=740.0, kind="select"
                        ))))
                        onboarding_actions.append((9.65, _act(lambda t, taps: _try_click_aria(
                            page, ("Lưu & Hoàn tất",), t, taps, fallback_norm=None, label="save_onboarding", kind="submit"
                        ))))

                        res_onb = _record_timed_segment(
                            page,
                            output_dir / "scene_1_onboarding",
                            duration_s=13.5,
                            fps=fps,
                            scheduled_actions=onboarding_actions,
                        )
                        recorded_labels = {te.label for te in res_onb.tap_events if te.label}
                        missing_labels = {
                            "submit_register",
                            "pick_cat_pho",
                            "pick_cat_com",
                            "pick_cat_lau",
                            "tab_body",
                            "fill_height",
                            "fill_weight",
                            "pick_goal",
                            "tab_taste",
                            "pick_spicy_mild",
                            "pick_allergy_milk",
                            "save_onboarding",
                        } - recorded_labels
                        if missing_labels:
                            raise RuntimeError(f"scene_1_onboarding missed expected UI clicks: {sorted(missing_labels)}")
                        if _has_aria_text(page, "Chưa khảo sát"):
                            raise RuntimeError("scene_1_onboarding AccountScreen still shows 'Chưa khảo sát' for BMI")
                        results[res_onb.key] = {
                            **asdict(res_onb),
                            "tap_events": [asdict(te) for te in res_onb.tap_events],
                        }
                        _flush_manifest()
                    else:
                        # Khi chạy quay lẻ scene khác, hoàn tất đăng ký & lưu profile qua UI trước
                        _try_click_aria(page, ("Đăng ký ngay",), 0.0, [], fallback_norm=(0.50, 0.91), label="submit_register")
                        page.wait_for_timeout(1600)
                        _try_click_aria(page, ("Phở, Bún & Món nước",), 0.0, [], fallback_norm=None, label="pick_cat_pho", max_cy=685.0)
                        _try_click_aria(page, ("Cơm & Xôi",), 0.0, [], fallback_norm=None, label="pick_cat_com", max_cy=685.0)
                        _try_click_aria(page, ("Lẩu & Nướng",), 0.0, [], fallback_norm=None, label="pick_cat_lau", max_cy=685.0)
                        _try_click_aria(page, ("2. Thể Chất", "Thể chất"), 0.0, [], fallback_norm=None, label="tab_body", max_cy=685.0)
                        page.wait_for_timeout(450)
                        _fill_tab2_body_input_by_index(page, 0, "170", 0.0, [])
                        _fill_tab2_body_input_by_index(page, 1, "70", 0.0, [])
                        _fill_tab2_body_input_by_index(page, 2, "2003", 0.0, [])
                        page.mouse.move(195, 520)
                        page.mouse.wheel(0, 80)
                        page.wait_for_timeout(200)
                        _try_click_aria(page, ("Giảm cân / Đốt mỡ", "Giảm cân"), 0.0, [], fallback_norm=None, label="pick_goal", max_cy=750.0)
                        _try_click_aria(page, ("3. Khẩu Vị", "Khẩu vị"), 0.0, [], fallback_norm=None, label="tab_taste", max_cy=685.0)
                        page.wait_for_timeout(450)
                        _try_click_aria(page, ("Cay nhẹ", "Cay vừa"), 0.0, [], fallback_norm=(0.68, 0.35), label="pick_spicy_mild", max_cy=520.0)
                        _try_click_aria(page, ("Sữa", "Sữa bò"), 0.0, [], fallback_norm=None, label="pick_allergy_milk", max_cy=740.0)
                        _try_click_aria(page, ("Lưu & Hoàn tất",), 0.0, [], fallback_norm=None, label="save_onboarding")
                        page.wait_for_timeout(1500)
                finally:
                    try:
                        page.remove_listener("response", _on_onboarding_resp)
                    except Exception as exc:
                        print(f"[capture_demo] Bỏ qua lỗi gỡ listener onboarding: {exc}")

                if not reg_ok[0] or not profile_saved_payload:
                    raise RuntimeError(
                        f"Onboarding capture failed: reg_ok={reg_ok[0]}, profile_saved={bool(profile_saved_payload)}"
                    )
                saved_prof = profile_saved_payload[-1]
                if saved_prof and (
                    not saved_prof.get("target_goal")
                    or not saved_prof.get("allergies")
                    or not saved_prof.get("height_cm")
                    or not saved_prof.get("weight_kg")
                ):
                    raise RuntimeError(f"Onboarding profile incomplete: {saved_prof}")

                if "scene_2_home" in selected_keys:
                    # Scene 2: HomeScreen (Thẻ thời tiết động + Dải tag ngữ cảnh 'Ưu tiên: ...' + Quán đa dạng không trùng món)
                    page.goto(app_url, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(3200)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)

                    home_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]] = []
                    _schedule_smooth_scroll(home_actions, page, start_t=3.45, x=195, y=520, total_dy=272, steps=26, step_interval_s=0.036)

                    res_home = _record_timed_segment(
                        page,
                        output_dir / "scene_2_home",
                        duration_s=9.5,
                        fps=fps,
                        scheduled_actions=home_actions,
                    )
                    results[res_home.key] = {
                        **asdict(res_home),
                        "tap_events": [asdict(te) for te in res_home.tap_events],
                    }
                    _flush_manifest()

                if "scene_3_search" in selected_keys:
                    # Scene 3: SearchScreen (Top 5 Quán Tài Trợ Nổi Bật -> gõ từ khóa 'Bún' lọc tức thì)
                    page.goto(app_url, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(2600)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)

                    def _open_search_screen(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Tìm quán ăn", "Tìm món ăn", "Tìm kiếm"),
                            t_now,
                            taps,
                            fallback_norm=(0.45, 0.135),
                            label="open_search",
                            max_cy=220.0,
                            kind="navigate",
                        )

                    def _type_bun_query(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _type_into_search_box(page, "Bún", t_now, taps, label="type_search_bun")

                    res_search = _record_timed_segment(
                        page,
                        output_dir / "scene_3_search",
                        duration_s=8.5,
                        fps=fps,
                        scheduled_actions=[
                            (0.75, _open_search_screen),
                            (3.55, _type_bun_query),
                        ],
                    )
                    results[res_search.key] = {
                        **asdict(res_search),
                        "tap_events": [asdict(te) for te in res_search.tap_events],
                    }
                    _flush_manifest()

                opened_hero_from_gacha = False
                if "scene_4_explore" in selected_keys:
                    # Scene 4: ExploreScreen (Top quán & Chuẩn Calo <= 80k + Gacha 2 nhịp chốt Dan Dan -> Xem menu)
                    page.goto(app_url, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(2400)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)
                    _click_norm(page, 0.375, 0.968, 0.0, [], label="tab_explore")
                    page.wait_for_timeout(2600)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)

                    # Toàn bộ ảnh món & quán đã được nạp sẵn qua _prefetch_demo_image_cache + page.route
                    explore_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]] = []

                    def _tap_gacha(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(page, ("Lắc ngay",), t_now, taps, fallback_norm=(0.79, 0.174), label="open_gacha", kind="cta")

                    def _tap_respin(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(page, ("Lắc Quán Khác",), t_now, taps, fallback_norm=(0.50, 0.715), label="respin_gacha", kind="select")

                    def _tap_view_menu(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(page, ("Xem menu",), t_now, taps, fallback_norm=(0.74, 0.64), label="view_menu_gacha", kind="navigate")

                    explore_actions.extend([
                        (2.65, _tap_gacha),
                        (5.55, _tap_respin),
                        (8.55, _tap_view_menu),
                    ])

                    res_explore = _record_timed_segment(
                        page,
                        output_dir / "scene_4_explore",
                        duration_s=10.5,
                        fps=fps,
                        scheduled_actions=explore_actions,
                    )
                    _enable_semantics(page)
                    opened_hero_from_gacha = _has_aria_text(page, HERO_CONTINUITY_RESTAURANT_NAME)
                    results[res_explore.key] = {
                        **asdict(res_explore),
                        "tap_events": [asdict(te) for te in res_explore.tap_events],
                    }
                    _flush_manifest()

                if "scene_5_detail" in selected_keys:
                    # Scene 5: RestaurantDetailScreen của Dan Dan (Lưu quán + Mở Donut Macro Há cảo 280 kcal + Lưu món + Tab Đánh giá)
                    if not opened_hero_from_gacha:
                        detail_opened = [False]

                        def _on_detail_resp(resp) -> None:
                            try:
                                if resp.status == 200 and "/restaurants/" in resp.url and "/dishes" in resp.url:
                                    detail_opened[0] = True
                            except Exception as exc:
                                logger.debug("Detail response check skipped: %s", exc)

                        page.on("response", _on_detail_resp)
                        try:
                            page.goto(app_url, wait_until="networkidle", timeout=45000)
                            page.wait_for_timeout(2400)
                            _enable_semantics(page)
                            page.wait_for_timeout(400)
                            _click_norm(page, 0.625, 0.968, 0.0, [], label="tab_map_for_detail")
                            page.wait_for_timeout(3200)
                            _try_click_aria(page, ("Phóng to",), 0.0, [], fallback_norm=(0.908, 0.25), label="zoom_in_detail")
                            page.wait_for_timeout(700)
                            _try_click_aria(
                                page,
                                (HERO_CONTINUITY_RESTAURANT_NAME,),
                                0.0,
                                [],
                                fallback_norm=(0.64, 0.48),
                                label="tap_hero_pin_detail",
                                y_frac=0.28,
                            )
                            page.wait_for_timeout(1200)
                            _try_click_aria(page, ("Xem thực đơn",), 0.0, [], fallback_norm=(0.31, 0.895), label="open_hero_detail")
                            page.wait_for_timeout(2200)
                        finally:
                            try:
                                page.remove_listener("response", _on_detail_resp)
                            except Exception as exc:
                                logger.debug("remove_listener(_on_detail_resp) skipped: %s", exc)
                        if not detail_opened[0]:
                            raise RuntimeError("scene_5_detail failed to open Dan Dan RestaurantDetailScreen")
                    else:
                        page.wait_for_timeout(400)
                        _enable_semantics(page)

                    if not _has_aria_text(page, HERO_CONTINUITY_RESTAURANT_NAME):
                        raise RuntimeError("scene_5_detail expected Dan Dan RestaurantDetailScreen for continuity")

                    def _tap_fav_restaurant(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(page, ("Yêu thích",), t_now, taps, fallback_norm=(0.27, 0.945), label="save_fav_restaurant", kind="cta")

                    def _detail_tap_dish(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Há cảo tôm tươi",),
                            t_now,
                            taps,
                            fallback_norm=(0.45, 0.62),
                            label="open_dish_macro",
                            kind="cta",
                        )

                    def _save_dish_in_sheet(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _click_dish_sheet_heart(page, t_now, taps, label="save_fav_dish")

                    def _dismiss_dish_sheet(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        # Chạm vùng mờ phía trên bottom sheet để đóng mượt mà về trang chi tiết quán
                        page.mouse.click(195, 165)

                    def _switch_to_reviews_tab(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Đánh giá",),
                            t_now,
                            taps,
                            fallback_norm=(0.75, 0.12),
                            label="tab_reviews",
                            min_cy=50.0,
                            max_cy=780.0,
                            kind="navigate",
                        )

                    def _scroll_reviews_into_view(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        # Cuộn vừa đủ để hiển thị điểm tổng 4.6 ★ & thanh 5★ cùng nhận xét 5★ thực khách
                        page.mouse.move(195, 720)
                        page.mouse.down()
                        page.mouse.move(195, 290, steps=16)
                        page.mouse.up()

                    # Cuộn Tab 0 xuống cuối thực đơn tới mục Giấy phép & Chứng chỉ (DEC-052) để lộ ảnh ATTP & HACCP trước khi chuyển tab Đánh giá
                    detail_actions: list[tuple[float, Callable[[float, list[CaptureTapEvent]], None]]] = [
                        (1.10, _tap_fav_restaurant),
                        (2.95, _detail_tap_dish),
                        (5.05, _save_dish_in_sheet),
                        (7.10, _dismiss_dish_sheet),
                    ]
                    _schedule_smooth_scroll(
                        detail_actions,
                        page,
                        start_t=7.70,
                        x=195,
                        y=540,
                        total_dy=1150,
                        steps=20,
                        step_interval_s=0.025,
                    )
                    detail_actions.extend([
                        (10.60, _switch_to_reviews_tab),
                        (11.35, _scroll_reviews_into_view),
                    ])

                    res_detail = _record_timed_segment(
                        page,
                        output_dir / "scene_5_detail",
                        duration_s=14.5,
                        fps=fps,
                        scheduled_actions=detail_actions,
                    )
                    results[res_detail.key] = {
                        **asdict(res_detail),
                        "tap_events": [asdict(te) for te in res_detail.tap_events],
                    }
                    _flush_manifest()

                if "scene_6_memory" in selected_keys:
                    # Scene 6: Sổ tay Cá nhân (Yêu thích 2 tầng: Nhà hàng Dan Dan + Món ăn Há cảo tôm tươi -> Lịch sử Đã xem)
                    page.goto(app_url, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(2400)
                    _enable_semantics(page)
                    page.wait_for_timeout(350)
                    _click_norm(page, 0.875, 0.968, 0.0, [], label="tab_account_for_memory")
                    page.wait_for_timeout(1600)
                    _enable_semantics(page)

                    def _open_favourites(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Đã lưu", "Danh sách yêu thích", "Yêu thích"),
                            t_now,
                            taps,
                            fallback_norm=(0.28, 0.48),
                            label="open_favourites",
                            min_cy=240.0,
                            max_cy=790.0,
                            kind="navigate",
                        )

                    def _switch_fav_dishes_tab(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Món ăn",),
                            t_now,
                            taps,
                            fallback_norm=(0.24, 0.16),
                            label="tab_fav_dishes",
                            min_cy=80.0,
                            max_cy=260.0,
                            kind="navigate",
                        )

                    def _back_to_account(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _click_norm(page, 0.10, 0.042, t_now, taps, label="back_from_favourites", kind="navigate")

                    def _open_user_history(t_now: float, taps: list[CaptureTapEvent]) -> None:
                        _try_click_aria(
                            page,
                            ("Lịch sử", "Lịch sử đã xem & chỉ đường", "Lịch sử đã xem"),
                            t_now,
                            taps,
                            fallback_norm=(0.72, 0.48),
                            label="open_user_history",
                            min_cy=240.0,
                            max_cy=810.0,
                            kind="navigate",
                        )

                    res_mem = _record_timed_segment(
                        page,
                        output_dir / "scene_6_memory",
                        duration_s=9.5,
                        fps=fps,
                        scheduled_actions=[
                            (0.65, _open_favourites),
                            (2.95, _switch_fav_dishes_tab),
                            (5.35, _back_to_account),
                            (6.15, _open_user_history),
                        ],
                    )
                    results[res_mem.key] = {
                        **asdict(res_mem),
                        "tap_events": [asdict(te) for te in res_mem.tap_events],
                    }
                    _flush_manifest()

                if "scene_7_map" in selected_keys:
                    # Scene 7: Bản đồ GPS 100% thao tác thật: Mở bộ lọc bán kính -> Chọn 2 km -> Bấm Áp dụng ->
                    # Phóng to & chạm ghim Dan Dan (487 m) -> Chọn Xe máy -> Chỉ đường OSRM -> Bật lớp Vệ tinh.
                    route_ok = [False]

                    def _on_route_resp(resp) -> None:
                        try:
                            if resp.status == 200 and "/route" in resp.url:
                                route_ok[0] = True
                        except Exception as exc:
                            logger.debug("Route response check skipped: %s", exc)

                    page.goto(app_url, wait_until="networkidle", timeout=45000)
                    page.wait_for_timeout(2400)
                    _enable_semantics(page)
                    page.wait_for_timeout(400)
                    _click_norm(page, 0.625, 0.968, 0.0, [], label="tab_map_setup")
                    page.wait_for_timeout(3200)
                    _enable_semantics(page)

                    page.on("response", _on_route_resp)
                    try:
                        def _open_radius(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            _click_norm(page, 0.903, 0.045, t_now, taps, label="open_radius", kind="cta")

                        def _pick_2km(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            _try_click_aria(
                                page,
                                ("2 km",),
                                t_now,
                                taps,
                                fallback_norm=(0.70, 0.896),
                                label="pick_2km",
                                exact=True,
                                min_cy=680.0,
                                max_cy=805.0,
                                kind="select",
                            )

                        def _apply_radius(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            _try_click_aria(
                                page,
                                ("Áp dụng",),
                                t_now,
                                taps,
                                fallback_norm=(0.50, 0.954),
                                label="apply_2km",
                                min_cy=760.0,
                                kind="submit",
                            )

                        def _zoom_in_for_pin(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            _try_click_aria(
                                page,
                                ("Phóng to",),
                                t_now,
                                taps,
                                fallback_norm=(0.908, 0.225),
                                label="zoom_in_map",
                                kind="zoom",
                            )

                        def _pan_map_to_center_cluster(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            # Kéo bản đồ sang trái 195px để đưa ghim Dan Dan & tuyến đường ra hẳn bên trái cụm nút la bàn
                            page.mouse.move(300, 420)
                            page.mouse.down()
                            page.mouse.move(105, 420, steps=14)
                            page.mouse.up()

                        def _select_dandan_pin(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            if not _has_aria_text(page, HERO_CONTINUITY_RESTAURANT_NAME, min_cy=70.0, max_cy=700.0):
                                _try_click_aria(
                                    page,
                                    ("Phóng to",),
                                    t_now,
                                    [],
                                    fallback_norm=(0.908, 0.225),
                                    label="zoom_in_map_extra",
                                    kind="zoom",
                                )
                                page.wait_for_timeout(450)
                            _try_click_aria(
                                page,
                                (HERO_CONTINUITY_RESTAURANT_NAME,),
                                t_now,
                                taps,
                                fallback_norm=(0.55, 0.41),
                                label="tap_dandan_pin",
                                y_frac=0.28,
                                min_cy=70.0,
                                max_cy=720.0,
                                max_cx=325.0,
                                kind="select",
                            )

                        def _scroll_hero_sheet(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            page.mouse.move(195, 695)
                            for _ in range(5):
                                page.mouse.wheel(0, 32)
                                page.wait_for_timeout(25)

                        def _tap_motorbike(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            _try_click_aria(
                                page,
                                ("Xe máy",),
                                t_now,
                                taps,
                                fallback_norm=(0.50, 0.78),
                                label="pick_motorbike",
                                min_cy=480.0,
                                kind="select",
                            )

                        def _tap_directions(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            _try_click_aria(
                                page,
                                ("Chỉ đường",),
                                t_now,
                                taps,
                                fallback_norm=(0.74, 0.88),
                                label="tap_directions",
                                min_cy=520.0,
                                kind="cta",
                            )

                        def _toggle_satellite(t_now: float, taps: list[CaptureTapEvent]) -> None:
                            _try_click_aria(
                                page,
                                ("Bản đồ vệ tinh", "Lớp vệ tinh", "Vệ tinh", "Satellite"),
                                t_now,
                                taps,
                                fallback_norm=(0.908, 0.137),
                                label="toggle_satellite",
                                max_cy=220.0,
                                kind="select",
                            )

                        res_map = _record_timed_segment(
                            page,
                            output_dir / "scene_7_map",
                            duration_s=12.5,
                            fps=fps,
                            scheduled_actions=[
                                (0.35, _open_radius),
                                (0.90, _pick_2km),
                                (1.60, _apply_radius),
                                (2.40, _zoom_in_for_pin),
                                (2.90, _pan_map_to_center_cluster),
                                (3.60, _select_dandan_pin),
                                (4.45, _scroll_hero_sheet),
                                (4.95, _tap_motorbike),
                                (6.15, _tap_directions),
                                (9.40, _toggle_satellite),
                            ],
                        )
                        results[res_map.key] = {
                            **asdict(res_map),
                            "tap_events": [asdict(te) for te in res_map.tap_events],
                        }
                        _flush_manifest()
                    finally:
                        try:
                            page.remove_listener("response", _on_route_resp)
                        except Exception as exc:
                            logger.debug("remove_listener(_on_route_resp) skipped: %s", exc)

                    if not route_ok[0]:
                        raise RuntimeError("scene_7_map failed: OSRM /route did not return HTTP 200")

                context.close()
            finally:
                browser.close()
    except Exception:
        primary_failed = True
        raise
    finally:
        if web_server is not None:
            web_server.shutdown()
            web_server.server_close()
        if backend_proc is not None:
            backend_proc.terminate()
            try:
                backend_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                if os.name == "nt":
                    # Force-kill process tree so child uvicorn workers release ptc1_demo locks before DROP DATABASE
                    subprocess.run(
                        ["taskkill", "/PID", str(backend_proc.pid), "/T", "/F"],
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        check=False,
                    )
                else:
                    backend_proc.kill()
                backend_proc.wait(timeout=5)
        _safe_drop_demo_db(src_db_url, DEFAULT_DEMO_DB_NAME, primary_failed=primary_failed)

    return _flush_manifest()


if __name__ == "__main__":
    out_manifest = capture_all_demo_scenes(
        root_dir=REPO_ROOT,
        web_dir=REPO_ROOT / "mobile" / "build" / "web",
        output_dir=DEMO_CAPTURES_DIR,
        fps=30,
    )
    print(f"Captured demo scenes manifest: {out_manifest}")
