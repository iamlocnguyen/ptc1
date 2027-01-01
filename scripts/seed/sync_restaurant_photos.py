"""
Script batch thu thập ảnh cửa hàng thật từ Google Maps (`maps_url`) qua Playwright,
chuẩn hóa WebP (<=1024px, xóa EXIF), chống trùng 2 lớp (DEC-025), tải lên Cloudinary
(`ptc1/restaurants/{id}-{sha[:12]}`) và cập nhật `restaurants.image_url` trong `ptc1_db`.

Tuyệt đối không vượt/giải CAPTCHA hay consent gate: khi phát hiện chặn bot, script
dừng an toàn và giữ nguyên `image_url` cũ trong DB.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import logging
import os
import random
import re
import signal
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Protocol, Set, Tuple
from urllib.parse import urlparse

import httpx
from PIL import Image
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

# Đảm bảo import được package `server` khi chạy trực tiếp từ repo root
_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from server.app.cores.config import settings
from server.app.cores.url_validation import validate_image_url
from server.app.dbs.session import SessionLocal
from server.app.models.restaurant import Restaurant
from server.app.services.media.image_upload_service import (
    ImageUploadService,
    MAX_FILE_SIZE,
    RESTAURANT_IMAGE_MAX_DIMENSION,
)
from server.app.services.restaurant.restaurant_service import RestaurantService

logger = logging.getLogger("sync_restaurant_photos")

EXIT_OK = 0
EXIT_CONFIG_ERROR = 2
EXIT_CAPTCHA_BLOCKED = 3
EXIT_CONSENT_CIRCUIT_BREAK = 4
EXIT_INFRA_ERROR = 5

DEFAULT_OUT_DIR = Path(".tmp") / "restaurant_photos"
RESTAURANT_CLOUD_PREFIX = "ptc1/restaurants/"

HERO_SELECTORS: Tuple[str, ...] = (
    'button[jsaction*="heroHeaderImage"] img',
    'button[aria-label*="Ảnh"] img',
    'button[aria-label*="Photo"] img',
    'div[role="img"] img',
)

_GPHOTO_HOST_RE = re.compile(r"^lh[3-6]\.googleusercontent\.com$")
_STORE_PATHS = ("/p/", "/gps-cs-s/", "/gps-proxy/", "/places/", "/geougc-cs/", "/grass-cs/")
_AVATAR_PATHS = ("/a/", "/a-/", "/ogw/")
_OPT_RE = re.compile(r"=([a-zA-Z0-9\-_]+)$")
_CAPTCHA_TEXT_MARKERS = (
    "unusual traffic",
    "lưu lượng truy cập bất thường",
    "not a robot",
    "không phải robot",
    "systems have detected unusual traffic",
)
_TERMINAL_RESUME_STATUSES = {
    "updated",
    "duplicate_source",
    "duplicate_hash",
    "no_photo",
    "skipped_no_maps_url",
    "skipped_already_synced",
    "rejected_too_small",
    "rejected_invalid_image",
    "stale_skipped",
}


class PhotoKind(str, Enum):
    STORE = "store"
    STREETVIEW = "streetview"
    AVATAR = "avatar"
    ICON = "icon"
    OTHER = "other"


class BlockKind(str, Enum):
    CAPTCHA = "captcha"
    CONSENT = "consent"
    RATE_LIMIT = "rate_limit"


class BlockedError(RuntimeError):
    """Ném ra khi Google Maps trả về CAPTCHA, rate limit (429) hoặc consent."""

    def __init__(self, kind: BlockKind, message: str = "") -> None:
        self.kind = kind
        super().__init__(message or f"Blocked by Google ({kind.value})")


class TooLargeError(ValueError):
    pass


class DownloadError(RuntimeError):
    pass


@dataclass(frozen=True)
class CandidatePhoto:
    url: str
    hires_url: str
    kind: PhotoKind
    via: str  # "hero" | "og" | "network"


@dataclass(frozen=True)
class UploadedAsset:
    public_id: str
    url: str


@dataclass(frozen=True)
class RestaurantRow:
    id: int
    name: str
    image_url: Optional[str]
    maps_url: Optional[str]


@dataclass
class SyncOptions:
    dry_run: bool = False
    limit: Optional[int] = None
    offset: int = 0
    ids: Optional[List[int]] = None
    concurrency: int = 1
    delay: float = 3.0
    include_streetview: bool = False
    resume: bool = False
    force: bool = False
    retry_no_photo: bool = False
    headed: bool = False
    out_dir: Path = DEFAULT_OUT_DIR
    max_bytes: int = MAX_FILE_SIZE
    min_side: int = 300
    consent_circuit_limit: int = 3


# ==============================================================================
# URL CLASSIFICATION & HIRES NORMALIZATION
# ==============================================================================
def parse_requested_size(url: str) -> Optional[int]:
    """Đọc kích thước nhỏ nhất được yêu cầu trong hậu tố Google (=s36 / =w408-h306-k-no)."""
    path = urlparse(url).path
    m = _OPT_RE.search(path)
    if not m:
        return None
    opts = m.group(1)
    dims = [int(x) for x in re.findall(r"(?:^|-)[swh](\d+)", opts)]
    return min(dims) if dims else None


def classify_image_url(url: str) -> PhotoKind:
    """Phân loại URL ảnh trên Google Maps để tách ảnh quán thật khỏi avatar, icon, map tĩnh."""
    p = urlparse(url)
    host = (p.hostname or "").lower()
    path = p.path or ""
    query = p.query or ""

    if (
        "streetviewpixels" in host
        or "panoid=" in query
        or path.startswith("/cbk")
        or (host.startswith("geo") and host.endswith("ggpht.com"))
    ):
        return PhotoKind.STREETVIEW

    if (
        host.endswith("gstatic.com")
        or path.endswith((".svg", ".ico"))
        or "maps/api/staticmap" in url
    ):
        return PhotoKind.ICON

    if not _GPHOTO_HOST_RE.match(host):
        return PhotoKind.OTHER

    if path.startswith(_AVATAR_PATHS):
        return PhotoKind.AVATAR

    m = _OPT_RE.search(path)
    opts = m.group(1) if m else ""
    size = parse_requested_size(url)
    if size is not None and size <= 128:
        return PhotoKind.AVATAR
    if "-p-" in f"-{opts}-" and (size or 0) < 200:
        return PhotoKind.AVATAR

    if path.startswith(_STORE_PATHS):
        return PhotoKind.STORE
    return PhotoKind.OTHER


def source_key(url: str) -> str:
    """Khóa nguồn chuẩn hóa bỏ hậu tố kích thước để phát hiện trùng ảnh gốc."""
    p = urlparse(url.strip())
    host = (p.hostname or "").lower()
    if _GPHOTO_HOST_RE.match(host):
        base_path = p.path.split("=", 1)[0]
        return f"gphoto:{base_path}"
    return f"{host}{p.path}"


def upscale_google_photo_url(url: str, width: int = 1600, height: int = 1200) -> str:
    """Nâng tham số kích thước Google Photo (=w1600-h1200-k-no) khi không có query ký tên."""
    p = urlparse(url)
    if p.query:
        # Giữ nguyên URL có query token (ví dụ gps-cs-s có chữ ký) để tránh 403
        return url
    if _OPT_RE.search(p.path):
        base = url.rsplit("=", 1)[0]
        return f"{base}=w{width}-h{height}-k-no"
    return url


# ==============================================================================
# BLOCK / CAPTCHA / CONSENT DETECTION & EXTRACTION
# ==============================================================================
def detect_block(page: Any, http_status: Optional[int]) -> Optional[BlockKind]:
    """Phát hiện trang chặn bot, CAPTCHA hoặc consent Google để dừng an toàn."""
    url = str(getattr(page, "url", "") or "")
    host = (urlparse(url).hostname or "").lower()

    if http_status == 429:
        return BlockKind.RATE_LIMIT
    if "/sorry/" in url or "google.com/sorry" in url:
        return BlockKind.CAPTCHA
    if host.startswith("consent."):
        return BlockKind.CONSENT

    try:
        if page.locator('iframe[src*="recaptcha"], #captcha-form, .g-recaptcha').count() > 0:
            return BlockKind.CAPTCHA
        if page.locator('form[action*="consent.google."]').count() > 0:
            return BlockKind.CONSENT
        body_text = (page.locator("body").inner_text(timeout=1500) or "")[:5000].lower()
        if any(marker in body_text for marker in _CAPTCHA_TEXT_MARKERS):
            return BlockKind.CAPTCHA
    except Exception:
        return None
    return None


def extract_photo_from_page(
    page: Any,
    sniffed_urls: Iterable[str],
    *,
    include_streetview: bool = False,
) -> Optional[CandidatePhoto]:
    """Trích xuất ứng viên ảnh cửa hàng hợp lệ từ DOM hero, og:image và network requests."""
    allowed: Set[PhotoKind] = {PhotoKind.STORE}
    if include_streetview:
        allowed.add(PhotoKind.STREETVIEW)

    pool: List[Tuple[str, str]] = []
    for sel in HERO_SELECTORS:
        try:
            loc = page.locator(sel)
            if loc.count() > 0:
                src = loc.first.get_attribute("src")
                if src:
                    pool.append((src.strip(), "hero"))
                    break
        except Exception:
            continue

    try:
        og = page.locator('meta[property="og:image"]')
        if og.count() > 0:
            content = og.first.get_attribute("content")
            if content:
                pool.append((content.strip(), "og"))
    except Exception:
        pass

    for net_url in sniffed_urls:
        if net_url:
            pool.append((net_url.strip(), "network"))

    seen: Set[str] = set()
    for url, via in pool:
        if not url.startswith("https://") or url in seen:
            continue
        seen.add(url)
        kind = classify_image_url(url)
        if kind in allowed:
            return CandidatePhoto(
                url=url,
                hires_url=upscale_google_photo_url(url),
                kind=kind,
                via=via,
            )
        if via == "hero" and kind == PhotoKind.OTHER:
            host = (urlparse(url).hostname or "").lower()
            if _GPHOTO_HOST_RE.match(host):
                return CandidatePhoto(
                    url=url,
                    hires_url=upscale_google_photo_url(url),
                    kind=kind,
                    via=via,
                )
    return None


# ==============================================================================
# PORTS (INTERFACES) & PRODUCTION IMPLEMENTATIONS
# ==============================================================================
class PhotoFetcher(Protocol):
    def fetch(self, maps_url: str, *, include_streetview: bool = False) -> Optional[CandidatePhoto]:
        ...


class HttpDownloader(Protocol):
    def download(self, url: str, *, max_bytes: int = MAX_FILE_SIZE) -> bytes:
        ...


class ImageStore(Protocol):
    def upload(self, webp_bytes: bytes, *, public_id: str) -> UploadedAsset:
        ...

    def destroy(self, public_id: str) -> None:
        ...

    def list_managed_assets(self, prefix: str = RESTAURANT_CLOUD_PREFIX) -> List[str]:
        ...


class RestaurantRepo(Protocol):
    def list_restaurants(
        self,
        *,
        offset: int = 0,
        limit: Optional[int] = None,
        ids: Optional[List[int]] = None,
    ) -> List[RestaurantRow]:
        ...

    def get_image_url(self, restaurant_id: int) -> Optional[str]:
        ...

    def set_image_url_if_unchanged(
        self,
        restaurant_id: int,
        *,
        old_image_url: Optional[str],
        new_image_url: Optional[str],
    ) -> bool:
        ...

    def list_referenced_restaurant_urls(self) -> Set[str]:
        ...


class PlaywrightMapsFetcher:
    """Thread-local Playwright sync API fetcher cho các link Google Maps Place."""

    def __init__(self, *, headed: bool = False, timeout_ms: int = 12000) -> None:
        self._headed = headed
        self._timeout_ms = timeout_ms
        self._local = threading.local()
        self._lock = threading.Lock()
        self._instances: List[Tuple[Any, Any]] = []

    def _launch_chromium(self, pw: Any):
        try:
            return pw.chromium.launch(headless=not self._headed)
        except Exception as first_exc:
            for channel in ("chrome", "msedge"):
                try:
                    return pw.chromium.launch(channel=channel, headless=not self._headed)
                except Exception:
                    continue
            local_app = os.environ.get("LOCALAPPDATA")
            if local_app:
                ms_pw = Path(local_app) / "ms-playwright"
                if ms_pw.exists():
                    for cand in sorted(ms_pw.glob("chromium-*/chrome-win64/chrome.exe"), reverse=True):
                        try:
                            return pw.chromium.launch(
                                executable_path=str(cand), headless=not self._headed
                            )
                        except Exception:
                            continue
            raise first_exc

    def _get_context(self):
        ctx = getattr(self._local, "context", None)
        if ctx is not None:
            return ctx
        from playwright.sync_api import sync_playwright

        pw = sync_playwright().start()
        browser = self._launch_chromium(pw)
        context = browser.new_context(
            locale="vi-VN",
            viewport={"width": 1280, "height": 840},
        )
        # Chặn tải font/video để giảm băng thông, giữ ảnh/DOM đầy đủ
        context.route(
            "**/*",
            lambda route: route.abort()
            if route.request.resource_type in ("font", "media")
            else route.continue_(),
        )
        self._local.pw = pw
        self._local.browser = browser
        self._local.context = context
        with self._lock:
            self._instances.append((browser, pw))
        return context

    def fetch(self, maps_url: str, *, include_streetview: bool = False) -> Optional[CandidatePhoto]:
        context = self._get_context()
        page = context.new_page()
        sniffed: List[str] = []

        def _on_request(req) -> None:
            u = req.url
            if "googleusercontent.com" in u or "ggpht.com" in u:
                sniffed.append(u)

        page.on("request", _on_request)
        try:
            resp = page.goto(maps_url, wait_until="domcontentloaded", timeout=self._timeout_ms)
            status_code = resp.status if resp is not None else None
            block = detect_block(page, status_code)
            if block is not None:
                raise BlockedError(block, f"Phát hiện {block.value} tại {maps_url}")

            # Chờ hero selector hoặc h1 xuất hiện
            combined_selector = ", ".join(HERO_SELECTORS + ("h1",))
            try:
                page.wait_for_selector(combined_selector, timeout=self._timeout_ms)
            except Exception:
                block_after = detect_block(page, status_code)
                if block_after is not None:
                    raise BlockedError(block_after, f"Phát hiện {block_after.value} sau timeout")

            # Cho Maps thêm một nhịp ngắn để render src của hero img nếu mới gắn h1
            try:
                page.wait_for_selector(", ".join(HERO_SELECTORS), timeout=2500)
            except Exception:
                pass

            return extract_photo_from_page(
                page, sniffed, include_streetview=include_streetview
            )
        finally:
            try:
                page.close()
            except Exception:
                pass

    def close(self) -> None:
        with self._lock:
            for browser, pw in self._instances:
                try:
                    browser.close()
                except Exception:
                    pass
                try:
                    pw.stop()
                except Exception:
                    pass
            self._instances.clear()


class HttpxDownloader:
    """Tải bytes ảnh giới hạn trần 10MB qua httpx streaming."""

    def __init__(self, timeout_s: float = 15.0) -> None:
        self._timeout_s = timeout_s

    def download(self, url: str, *, max_bytes: int = MAX_FILE_SIZE) -> bytes:
        try:
            with httpx.Client(
                follow_redirects=True,
                timeout=self._timeout_s,
                headers={"User-Agent": "Mozilla/5.0 (compatible; PTC1-PhotoSync/1.0)"},
            ) as client:
                with client.stream("GET", url) as resp:
                    if resp.status_code == 429:
                        raise BlockedError(BlockKind.RATE_LIMIT, f"HTTP 429 khi tải ảnh {url}")
                    if resp.status_code >= 400:
                        raise DownloadError(f"HTTP {resp.status_code} khi tải ảnh")
                    buf = bytearray()
                    for chunk in resp.iter_bytes(chunk_size=64 * 1024):
                        buf.extend(chunk)
                        if len(buf) > max_bytes:
                            raise TooLargeError("Ảnh vượt quá giới hạn 10MB")
                    if not buf:
                        raise DownloadError("Ảnh tải về rỗng")
                    return bytes(buf)
        except (BlockedError, TooLargeError, DownloadError):
            raise
        except Exception as exc:
            raise DownloadError(f"Lỗi mạng khi tải ảnh: {type(exc).__name__}") from exc


class CloudinaryImageStore:
    """Upload & dọn dẹp asset trên Cloudinary folder `ptc1/restaurants/`."""

    def __init__(self) -> None:
        import cloudinary
        import cloudinary.api
        import cloudinary.uploader

        cld_name = os.getenv("CLOUDINARY_CLOUD_NAME") or settings.CLOUDINARY_CLOUD_NAME
        cld_key = os.getenv("CLOUDINARY_API_KEY") or settings.CLOUDINARY_API_KEY
        cld_secret = os.getenv("CLOUDINARY_API_SECRET") or settings.CLOUDINARY_API_SECRET
        if not (cld_name and cld_key and cld_secret):
            raise RuntimeError("Thiếu cấu hình Cloudinary (CLOUDINARY_CLOUD_NAME/API_KEY/API_SECRET).")
        cloudinary.config(
            cloud_name=cld_name,
            api_key=cld_key,
            api_secret=cld_secret,
            secure=True,
        )
        self._uploader = cloudinary.uploader
        self._api = cloudinary.api

    def upload(self, webp_bytes: bytes, *, public_id: str) -> UploadedAsset:
        res = self._uploader.upload(
            webp_bytes,
            public_id=public_id,
            resource_type="image",
            overwrite=False,
            unique_filename=False,
        )
        secure_url = res.get("secure_url")
        if not secure_url:
            raise RuntimeError("Cloudinary không trả về secure_url")
        return UploadedAsset(public_id=res.get("public_id") or public_id, url=secure_url)

    def destroy(self, public_id: str) -> None:
        try:
            self._uploader.destroy(public_id, resource_type="image")
        except Exception as exc:
            logger.warning("Không thể xóa asset Cloudinary %s: %s", public_id, type(exc).__name__)

    def list_managed_assets(self, prefix: str = RESTAURANT_CLOUD_PREFIX) -> List[str]:
        public_ids: List[str] = []
        next_cursor = None
        while True:
            kw: Dict[str, Any] = {"type": "upload", "prefix": prefix, "max_results": 500}
            if next_cursor:
                kw["next_cursor"] = next_cursor
            res = self._api.resources(**kw)
            for item in res.get("resources", []):
                pid = item.get("public_id")
                if pid:
                    public_ids.append(pid)
            next_cursor = res.get("next_cursor")
            if not next_cursor:
                break
        return public_ids


class SqlAlchemyRestaurantRepo:
    """Repository truy vấn & cập nhật có điều kiện trên PostgreSQL `ptc1_db`."""

    def __init__(self, session_factory: Callable[[], Session] = SessionLocal) -> None:
        self._session_factory = session_factory

    def list_restaurants(
        self,
        *,
        offset: int = 0,
        limit: Optional[int] = None,
        ids: Optional[List[int]] = None,
    ) -> List[RestaurantRow]:
        with self._session_factory() as db:
            stmt = select(
                Restaurant.id,
                Restaurant.name,
                Restaurant.image_url,
                Restaurant.maps_url,
            ).order_by(Restaurant.id.asc())
            if ids:
                stmt = stmt.where(Restaurant.id.in_(ids))
            else:
                if offset > 0:
                    stmt = stmt.offset(offset)
                if limit is not None and limit > 0:
                    stmt = stmt.limit(limit)
            rows = db.execute(stmt).all()
            return [
                RestaurantRow(id=r.id, name=r.name, image_url=r.image_url, maps_url=r.maps_url)
                for r in rows
            ]

    def get_image_url(self, restaurant_id: int) -> Optional[str]:
        with self._session_factory() as db:
            return db.scalar(select(Restaurant.image_url).where(Restaurant.id == restaurant_id))

    def set_image_url_if_unchanged(
        self,
        restaurant_id: int,
        *,
        old_image_url: Optional[str],
        new_image_url: Optional[str],
    ) -> bool:
        validated = validate_image_url(new_image_url)
        with self._session_factory() as db:
            row = db.scalars(
                select(Restaurant).where(Restaurant.id == restaurant_id).with_for_update()
            ).first()
            if not row:
                return False
            if row.image_url != old_image_url:
                return False
            if validated is not None:
                RestaurantService._ensure_unique_image_url(
                    db=db,
                    image_url=validated,
                    exclude_restaurant_id=restaurant_id,
                )
            row.image_url = validated
            try:
                db.commit()
            except IntegrityError:
                db.rollback()
                raise
            return True

    def list_referenced_restaurant_urls(self) -> Set[str]:
        with self._session_factory() as db:
            urls = db.scalars(
                select(Restaurant.image_url).where(Restaurant.image_url.is_not(None))
            ).all()
            return {u.strip() for u in urls if u and u.strip()}


# ==============================================================================
# DEDUPER, SANITIZER, STATE STORE & PIPELINE
# ==============================================================================
class Deduper:
    """Khóa chống trùng lặp thread-safe theo nguyên tắc id nhỏ thắng trước."""

    def __init__(self, preload: Optional[Dict[str, int]] = None) -> None:
        self._lock = threading.Lock()
        self._owner: Dict[str, int] = dict(preload or {})

    def claim(self, key: str, rid: int) -> Optional[int]:
        with self._lock:
            owner = self._owner.setdefault(key, rid)
            return None if owner == rid else owner

    def release(self, key: str, rid: int) -> None:
        with self._lock:
            if self._owner.get(key) == rid:
                del self._owner[key]


def sanitize_restaurant_photo(raw_bytes: bytes) -> Tuple[bytes, int, int]:
    """Dùng ImageUploadService._sanitize_image_to_webp (max 1024px, xóa EXIF) và trả về (webp, w, h)."""
    webp_bytes = ImageUploadService._sanitize_image_to_webp(
        raw_bytes,
        max_dimension=RESTAURANT_IMAGE_MAX_DIMENSION,
        label="ảnh cửa hàng",
    )
    with Image.open(io.BytesIO(webp_bytes)) as im:
        return webp_bytes, im.width, im.height


class StateStore:
    """Lưu trạng thái append-only JSONL có fsync phục vụ --resume và report."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def write_event(self, restaurant_id: int, status: str, **extra: Any) -> Dict[str, Any]:
        record: Dict[str, Any] = {
            "restaurant_id": restaurant_id,
            "status": status,
            "ts": datetime.now(timezone.utc).isoformat(),
            **extra,
        }
        line = json.dumps(record, ensure_ascii=False) + "\n"
        with self._lock:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(line)
                f.flush()
                os.fsync(f.fileno())
        return record

    def load_latest_events(self) -> Dict[int, Dict[str, Any]]:
        if not self.path.exists():
            return {}
        latest: Dict[int, Dict[str, Any]] = {}
        with open(self.path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    rec = json.loads(line)
                    rid = int(rec["restaurant_id"])
                    latest[rid] = rec
                except Exception:
                    continue
        return latest


@dataclass
class SyncDeps:
    fetcher: PhotoFetcher
    downloader: HttpDownloader
    store: ImageStore
    repo: RestaurantRepo
    deduper: Deduper
    state: StateStore
    sanitizer: Callable[[bytes], Tuple[bytes, int, int]] = sanitize_restaurant_photo


def process_one_restaurant(
    row: RestaurantRow,
    deps: SyncDeps,
    opts: SyncOptions,
) -> Dict[str, Any]:
    """Xử lý đồng bộ ảnh cho 1 quán ăn; giữ nguyên image_url cũ khi không có ảnh/lỗi."""
    if not row.maps_url or not row.maps_url.strip().startswith(("http://", "https://")):
        return deps.state.write_event(row.id, "skipped_no_maps_url", name=row.name)

    if row.image_url and RESTAURANT_CLOUD_PREFIX in row.image_url and not opts.force:
        return deps.state.write_event(row.id, "skipped_already_synced", name=row.name)

    try:
        cand = deps.fetcher.fetch(
            row.maps_url.strip(), include_streetview=opts.include_streetview
        )
    except BlockedError as exc:
        deps.state.write_event(
            row.id,
            f"blocked_{exc.kind.value}",
            name=row.name,
            error=str(exc),
        )
        raise

    if cand is None:
        return deps.state.write_event(row.id, "no_photo", name=row.name)

    skey = source_key(cand.url)
    owner = deps.deduper.claim(f"src:{skey}", row.id)
    if owner is not None:
        return deps.state.write_event(
            row.id,
            "duplicate_source",
            name=row.name,
            winner_id=owner,
            via=cand.via,
            kind=cand.kind.value,
        )

    sha: Optional[str] = None
    try:
        raw_bytes = deps.downloader.download(cand.hires_url, max_bytes=opts.max_bytes)
        webp_bytes, w, h = deps.sanitizer(raw_bytes)
        if min(w, h) < opts.min_side:
            deps.deduper.release(f"src:{skey}", row.id)
            return deps.state.write_event(
                row.id,
                "rejected_too_small",
                name=row.name,
                width=w,
                height=h,
            )

        sha = hashlib.sha256(webp_bytes).hexdigest()
        sha_owner = deps.deduper.claim(f"sha:{sha}", row.id)
        if sha_owner is not None:
            deps.deduper.release(f"src:{skey}", row.id)
            return deps.state.write_event(
                row.id,
                "duplicate_hash",
                name=row.name,
                winner_id=sha_owner,
                sha256=sha,
                via=cand.via,
                kind=cand.kind.value,
            )

        if opts.dry_run:
            deps.deduper.release(f"sha:{sha}", row.id)
            deps.deduper.release(f"src:{skey}", row.id)
            return deps.state.write_event(
                row.id,
                "dry_run_ok",
                name=row.name,
                sha256=sha,
                via=cand.via,
                kind=cand.kind.value,
                width=w,
                height=h,
            )

        pid = f"ptc1/restaurants/{row.id}-{sha[:12]}"
        deps.state.write_event(
            row.id,
            "uploading",
            name=row.name,
            public_id=pid,
            sha256=sha,
        )
        uploaded = deps.store.upload(webp_bytes, public_id=pid)
        deps.state.write_event(
            row.id,
            "uploaded",
            name=row.name,
            public_id=uploaded.public_id,
            url=uploaded.url,
            sha256=sha,
        )
        try:
            ok = deps.repo.set_image_url_if_unchanged(
                row.id,
                old_image_url=row.image_url,
                new_image_url=uploaded.url,
            )
        except Exception:
            deps.store.destroy(uploaded.public_id)
            raise

        if not ok:
            deps.store.destroy(uploaded.public_id)
            deps.deduper.release(f"sha:{sha}", row.id)
            deps.deduper.release(f"src:{skey}", row.id)
            return deps.state.write_event(
                row.id,
                "stale_skipped",
                name=row.name,
                public_id=uploaded.public_id,
            )

        return deps.state.write_event(
            row.id,
            "updated",
            name=row.name,
            public_id=uploaded.public_id,
            new_url=uploaded.url,
            sha256=sha,
            via=cand.via,
            kind=cand.kind.value,
            source_key=skey,
        )
    except BlockedError:
        if sha:
            deps.deduper.release(f"sha:{sha}", row.id)
        deps.deduper.release(f"src:{skey}", row.id)
        raise
    except Exception as exc:
        if sha:
            deps.deduper.release(f"sha:{sha}", row.id)
        deps.deduper.release(f"src:{skey}", row.id)
        err_status = "rejected_invalid_image" if "HTTPException" in type(exc).__name__ else "error"
        return deps.state.write_event(
            row.id,
            err_status,
            name=row.name,
            error=f"{type(exc).__name__}: {exc}",
        )


def reconcile_pending_uploads(deps: SyncDeps, rows_by_id: Dict[int, RestaurantRow]) -> int:
    """Hoàn tất hoặc dọn rác các dòng đang dừng ở trạng thái `uploaded` từ lần chạy trước."""
    latest = deps.state.load_latest_events()
    fixed = 0
    for rid, rec in latest.items():
        if rec.get("status") != "uploaded":
            continue
        url = rec.get("url")
        pid = rec.get("public_id")
        current_db_url = deps.repo.get_image_url(rid)
        if current_db_url == url:
            deps.state.write_event(rid, "updated", new_url=url, public_id=pid, sha256=rec.get("sha256"))
            fixed += 1
            continue
        row = rows_by_id.get(rid)
        old_url = row.image_url if row else current_db_url
        try:
            ok = bool(
                url
                and deps.repo.set_image_url_if_unchanged(
                    rid, old_image_url=old_url, new_image_url=url
                )
            )
        except Exception:
            ok = False
        if ok:
            deps.state.write_event(rid, "updated", new_url=url, public_id=pid, sha256=rec.get("sha256"))
        else:
            if pid:
                deps.store.destroy(pid)
            deps.state.write_event(rid, "db_failed_reconciled", public_id=pid)
        fixed += 1
    return fixed


def write_backup_manifest(out_dir: Path, rows: List[RestaurantRow]) -> Path:
    """Ghi file backup URL cũ trước lần ghi DB đầu tiên; không ghi đè file cùng tên."""
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    backup_path = out_dir / f"backup-{ts}.json"
    if backup_path.exists():
        backup_path = out_dir / f"backup-{ts}-{os.getpid()}.json"
    payload = [
        {
            "id": r.id,
            "name": r.name,
            "old_image_url": r.image_url,
            "maps_url": r.maps_url,
        }
        for r in rows
    ]
    backup_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return backup_path


def write_csv_report(out_dir: Path, results: List[Dict[str, Any]]) -> Path:
    out_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    report_path = out_dir / f"report-{ts}.csv"
    fields = ["restaurant_id", "name", "status", "via", "kind", "sha256", "winner_id", "new_url", "error"]
    with open(report_path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for r in sorted(results, key=lambda x: int(x.get("restaurant_id", 0))):
            writer.writerow({k: r.get(k, "") for k in fields})
    return report_path


class LockFileGuard:
    """Chặn 2 tiến trình chạy đồng thời trên cùng `--out-dir`."""

    def __init__(self, out_dir: Path) -> None:
        self.lock_path = out_dir / ".sync.lock"
        self._acquired = False

    def __enter__(self) -> "LockFileGuard":
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            fd = os.open(str(self.lock_path), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(str(os.getpid()))
            self._acquired = True
        except FileExistsError as exc:
            raise RuntimeError(
                f"Đang có tiến trình khác giữ khóa {self.lock_path}. Dừng để tránh xung đột."
            ) from exc
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._acquired and self.lock_path.exists():
            try:
                self.lock_path.unlink()
            except Exception:
                pass


def run_sync(
    deps: SyncDeps,
    opts: SyncOptions,
    *,
    sleep_fn: Callable[[float], None] = time.sleep,
) -> Tuple[int, List[Dict[str, Any]]]:
    """Điều phối chạy batch an toàn với backup, resume, circuit breaker & lock."""
    with LockFileGuard(opts.out_dir):
        all_rows = deps.repo.list_restaurants(offset=opts.offset, limit=opts.limit, ids=opts.ids)
        rows_by_id = {r.id: r for r in all_rows}

        if not opts.dry_run:
            backup_path = write_backup_manifest(opts.out_dir, all_rows)
            if not backup_path.exists():
                return EXIT_INFRA_ERROR, []
            logger.info("Đã lưu backup %d quán tại %s", len(all_rows), backup_path)

        if opts.resume:
            reconcile_pending_uploads(deps, rows_by_id)

        latest_events = deps.state.load_latest_events() if opts.resume else {}
        if opts.resume:
            # Nạp lại khóa chống trùng từ các bản ghi đã thành công
            for rid, ev in latest_events.items():
                if ev.get("status") == "updated":
                    if ev.get("sha256"):
                        deps.deduper.claim(f"sha:{ev['sha256']}", rid)
                    if ev.get("source_key"):
                        deps.deduper.claim(f"src:{ev['source_key']}", rid)

        pending_rows: List[RestaurantRow] = []
        for r in all_rows:
            prev = latest_events.get(r.id)
            if prev:
                st = prev.get("status")
                if st in _TERMINAL_RESUME_STATUSES and not (opts.retry_no_photo and st == "no_photo"):
                    continue
            pending_rows.append(r)

        abort_event = threading.Event()
        exit_code_box = [EXIT_OK]
        consent_streak = [0]
        streak_lock = threading.Lock()
        results: List[Dict[str, Any]] = []
        results_lock = threading.Lock()

        def _worker(row: RestaurantRow, idx: int) -> None:
            if abort_event.is_set():
                return
            if idx > 0 and opts.delay > 0:
                jitter = random.uniform(opts.delay, opts.delay * 1.6)
                sleep_fn(jitter)
            if abort_event.is_set():
                return

            try:
                rec = process_one_restaurant(row, deps, opts)
                with streak_lock:
                    consent_streak[0] = 0
                with results_lock:
                    results.append(rec)
            except BlockedError as exc:
                if exc.kind == BlockKind.CONSENT:
                    with streak_lock:
                        consent_streak[0] += 1
                        cur_streak = consent_streak[0]
                    with results_lock:
                        results.append(
                            {"restaurant_id": row.id, "name": row.name, "status": "blocked_consent", "error": str(exc)}
                        )
                    if cur_streak >= opts.consent_circuit_limit:
                        exit_code_box[0] = EXIT_CONSENT_CIRCUIT_BREAK
                        abort_event.set()
                else:
                    exit_code_box[0] = EXIT_CAPTCHA_BLOCKED
                    abort_event.set()
                    with results_lock:
                        results.append(
                            {
                                "restaurant_id": row.id,
                                "name": row.name,
                                "status": f"blocked_{exc.kind.value}",
                                "error": str(exc),
                            }
                        )

        workers = max(1, min(3, opts.concurrency))
        if workers == 1:
            for idx, row in enumerate(pending_rows):
                if abort_event.is_set():
                    break
                _worker(row, idx)
        else:
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futs = [pool.submit(_worker, row, idx) for idx, row in enumerate(pending_rows)]
                for fut in as_completed(futs):
                    fut.result()

        write_csv_report(opts.out_dir, results)
        return exit_code_box[0], results


def run_rollback(backup_file: Path, state_path: Path, repo: RestaurantRepo, store: ImageStore) -> int:
    """Khôi phục `image_url` cũ từ file backup cho các quán đã `updated` và xóa asset mới trên Cloudinary."""
    if not backup_file.exists():
        raise FileNotFoundError(f"Không tìm thấy file backup: {backup_file}")
    backup_rows = {int(item["id"]): item for item in json.loads(backup_file.read_text(encoding="utf-8"))}
    latest = StateStore(state_path).load_latest_events()
    restored = 0
    for rid, ev in latest.items():
        if ev.get("status") != "updated":
            continue
        b = backup_rows.get(rid)
        if not b:
            continue
        old_url = b.get("old_image_url")
        new_url = ev.get("new_url")
        pid = ev.get("public_id")
        if repo.set_image_url_if_unchanged(rid, old_image_url=new_url, new_image_url=old_url):
            if pid:
                store.destroy(pid)
            restored += 1
    logger.info("Đã rollback %d quán ăn về image_url cũ.", restored)
    return restored


def run_reconcile_orphans(repo: RestaurantRepo, store: ImageStore, *, apply: bool = False) -> List[str]:
    """Liệt kê (và xóa nếu --apply) asset trong `ptc1/restaurants/` không còn được DB tham chiếu."""
    referenced = repo.list_referenced_restaurant_urls()
    managed_pids = store.list_managed_assets(RESTAURANT_CLOUD_PREFIX)
    orphans: List[str] = []
    for pid in managed_pids:
        if not any(pid in url for url in referenced):
            orphans.append(pid)
            if apply:
                store.destroy(pid)
    return orphans


# ==============================================================================
# CLI ENTRYPOINT
# ==============================================================================
def parse_args(argv: Optional[List[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Đồng bộ ảnh cửa hàng thật từ Google Maps lên Cloudinary.")
    parser.add_argument("--dry-run", action="store_true", help="Chạy thử không upload Cloudinary và không ghi DB.")
    parser.add_argument("--limit", type=int, default=None, help="Số lượng quán tối đa.")
    parser.add_argument("--offset", type=int, default=0, help="Bỏ qua N quán đầu theo ORDER BY id.")
    parser.add_argument("--ids", type=str, default=None, help="Danh sách ID quán cách nhau dấu phẩy, vd: 160,164.")
    parser.add_argument("--concurrency", type=int, default=1, help="Số worker song song (1..3).")
    parser.add_argument("--delay", type=float, default=3.0, help="Độ trễ tối thiểu (giây) giữa mỗi quán.")
    parser.add_argument("--include-streetview", action="store_true", help="Cho phép lấy Street View nếu không có ảnh quán.")
    parser.add_argument("--resume", action="store_true", help="Tiếp tục từ state.jsonl.")
    parser.add_argument("--force", action="store_true", help="Chạy lại cả quán đã có ảnh ptc1/restaurants/.")
    parser.add_argument("--retry-no-photo", action="store_true", help="Thử lại các quán no_photo khi --resume.")
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR, help="Thư mục lưu backup/state/report.")
    parser.add_argument("--rollback", type=Path, default=None, help="Khôi phục image_url cũ từ file backup JSON.")
    parser.add_argument("--reconcile-orphans", action="store_true", help="Quét asset mồ côi trên Cloudinary ptc1/restaurants/.")
    parser.add_argument("--apply", action="store_true", help="Xác nhận xóa asset mồ côi khi dùng --reconcile-orphans.")
    parser.add_argument("--headed", action="store_true", help="Mở cửa sổ trình duyệt để quan sát.")
    args = parser.parse_args(argv)
    if args.concurrency < 1 or args.concurrency > 3:
        parser.error("--concurrency chỉ cho phép từ 1 đến 3.")
    return args


class _NullStore:
    def upload(self, webp_bytes: bytes, *, public_id: str) -> UploadedAsset:
        raise RuntimeError("Không được gọi upload ở chế độ --dry-run")

    def destroy(self, public_id: str) -> None:
        pass

    def list_managed_assets(self, prefix: str = RESTAURANT_CLOUD_PREFIX) -> List[str]:
        return []


def main(argv: Optional[List[str]] = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    args = parse_args(argv)

    try:
        repo = SqlAlchemyRestaurantRepo()
    except Exception as exc:
        logger.error("Không kết nối được PostgreSQL: %s", type(exc).__name__)
        return EXIT_INFRA_ERROR

    if args.rollback is not None:
        store = CloudinaryImageStore()
        run_rollback(args.rollback, args.out_dir / "state.jsonl", repo, store)
        return EXIT_OK

    if args.reconcile_orphans:
        store = CloudinaryImageStore()
        orphans = run_reconcile_orphans(repo, store, apply=args.apply)
        logger.info("Tìm thấy %d asset mồ côi (apply=%s): %s", len(orphans), args.apply, orphans)
        return EXIT_OK

    parsed_ids: Optional[List[int]] = None
    if args.ids:
        try:
            parsed_ids = [int(x.strip()) for x in args.ids.split(",") if x.strip()]
        except ValueError:
            logger.error("Tham số --ids không hợp lệ.")
            return EXIT_CONFIG_ERROR

    opts = SyncOptions(
        dry_run=args.dry_run,
        limit=args.limit,
        offset=args.offset,
        ids=parsed_ids,
        concurrency=args.concurrency,
        delay=args.delay,
        include_streetview=args.include_streetview,
        resume=args.resume,
        force=args.force,
        retry_no_photo=args.retry_no_photo,
        headed=args.headed,
        out_dir=args.out_dir,
    )

    store: ImageStore = _NullStore() if opts.dry_run else CloudinaryImageStore()
    fetcher = PlaywrightMapsFetcher(headed=opts.headed)

    def _handle_sig(signum, frame):
        logger.warning("Nhận tín hiệu dừng (%s), đang đóng trình duyệt an toàn...", signum)
        fetcher.close()
        sys.exit(EXIT_OK)

    signal.signal(signal.SIGINT, _handle_sig)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _handle_sig)

    deps = SyncDeps(
        fetcher=fetcher,
        downloader=HttpxDownloader(),
        store=store,
        repo=repo,
        deduper=Deduper(),
        state=StateStore(opts.out_dir / "state.jsonl"),
    )
    try:
        code, results = run_sync(deps, opts)
        summary: Dict[str, int] = {}
        for rec in results:
            st = str(rec.get("status", "unknown"))
            summary[st] = summary.get(st, 0) + 1
        logger.info("Hoàn tất đồng bộ (exit=%d). Thống kê: %s", code, summary)
        return code
    finally:
        fetcher.close()


if __name__ == "__main__":
    raise SystemExit(main())
