#!/usr/bin/env python
"""Sinh ảnh minh chứng giấy phép/chứng chỉ mẫu (WebP) cho các quán ăn trong CSDL dev/staging (`REQ-137`).

- Mỗi cặp `(restaurant_id, license_code)` đang kích hoạt được cấp 1 tệp WebP riêng biệt
  `uploads/license-proofs/seed_r{rid}_{code}_{h8}.webp` để tương thích tuyệt đối với cơ chế
  dọn tệp của `REQ-135` (không chia sẻ tệp giữa các quán).
- Sử dụng `jsonb_set` Compare-And-Set theo từng giao dịch quán để không bao giờ ghi đè ảnh
  thật do Admin tải lên (kể cả khi truyền `--force`).
- Từ chối chạy khi `APP_ENV=production` để tuân thủ `DEC-014`.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import random
import re
import sys
import tempfile
import textwrap
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import text

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from server.app.cores.config import settings
from server.app.dbs.session import SessionLocal
from server.app.models.restaurant import Restaurant
from server.app.services.restaurant.service_license_service import ServiceLicenseService

PROOF_DIR = Path(settings.UPLOAD_DIR) / "license-proofs"
URL_PREFIX = "/uploads/license-proofs/"
FONT_DIR = ROOT / "mobile" / "assets" / "fonts"
TEMPLATE_VERSION = "v1"
SEED_FILENAME_RE = re.compile(r"^seed_r(\d+)_([A-Za-z0-9_]+)_([0-9a-f]{8})\.webp$")

# Bảng màu nền giấy & viền chuẩn Editorial (ấm áp, đa dạng nhẹ giữa các chứng chỉ)
PAPER_PALETTE: Tuple[Tuple[int, int, int], ...] = (
    (251, 248, 241),
    (248, 246, 239),
    (252, 250, 245),
    (246, 244, 236),
)
ACCENT_PALETTE: Tuple[Tuple[int, int, int], ...] = (
    (138, 100, 32),   # Warm bronze
    (17, 75, 58),     # Deep pine
    (124, 45, 34),    # Editorial crimson
    (45, 58, 74),     # Charcoal ink
    (102, 74, 38),    # Antique gold
)

LICENSE_SUBTITLES: Dict[str, str] = {
    "ATTP": "Cơ sở đủ điều kiện An toàn thực phẩm",
    "PCCC": "Đủ điều kiện Phòng cháy và Chữa cháy",
    "GPKD": "Giấy chứng nhận Đăng ký Hộ kinh doanh",
    "HACCP": "Hệ thống phân tích mối nguy & điểm kiểm soát tới hạn",
    "ISO_22000": "Hệ thống quản lý An toàn thực phẩm ISO 22000",
    "CHUNG_NHAN_LANG_NGHE_AM": "Chứng nhận Ẩm thực truyền thống địa phương",
}

CAS_UPDATE_SQL = text(
    """
    UPDATE restaurants
       SET service_license_images = jsonb_set(
             COALESCE(service_license_images, '{}'::jsonb),
             ARRAY[CAST(:code AS text)],
             to_jsonb(CAST(:url AS text)),
             true
           )
     WHERE id = :rid
       AND COALESCE(service_license_images ->> :code, '') = COALESCE(:expected, '')
    """
)


@dataclass
class SeedStats:
    """Thống kê kết quả từng lượt chạy seed ảnh minh chứng."""

    created: int = 0
    healed: int = 0
    regenerated: int = 0
    skipped: int = 0
    foreign: int = 0
    conflicts: int = 0
    errors: int = 0


def build_seed_filename(restaurant_id: int, code: str, base_seed: int) -> str:
    """Tạo tên tệp WebP tất định có hash 8 ký tự cho cặp `(restaurant_id, code)`.

    Dùng `hashlib.sha1` thay vì `hash()` để kết quả ổn định giữa mọi tiến trình Python
    nhưng tự đổi tên khi đổi `base_seed` hoặc `TEMPLATE_VERSION` nhằm phá cache ảnh Mobile.
    """
    digest = hashlib.sha1(
        f"{TEMPLATE_VERSION}:{base_seed}:{restaurant_id}:{code}".encode("utf-8")
    ).hexdigest()[:8]
    safe_code = re.sub(r"[^A-Za-z0-9_]", "_", code.strip().upper())
    return f"seed_r{restaurant_id}_{safe_code}_{digest}.webp"


def is_seed_url(url: Optional[str]) -> bool:
    """Kiểm tra URL hiện tại có phải tệp do script seed này tạo ra hay không."""
    if not url or not url.startswith(URL_PREFIX):
        return False
    filename = url[len(URL_PREFIX) :]
    return bool(SEED_FILENAME_RE.match(filename))


def safe_unlink_seed_url(url: str) -> None:
    """Xoá an toàn tệp seed cũ, đảm bảo tệp nằm đúng bên trong `PROOF_DIR` (chống path traversal)."""
    if not is_seed_url(url):
        return
    filename = url[len(URL_PREFIX) :]
    target = (PROOF_DIR / filename).resolve()
    if target.parent == PROOF_DIR.resolve():
        target.unlink(missing_ok=True)


def cleanup_orphan_temp_files() -> None:
    """Dọn các tệp `.seed-*.tmp` mồ côi còn sót nếu tiến trình trước bị ngắt đột ngột."""
    if not PROOF_DIR.is_dir():
        return
    for tmp_file in PROOF_DIR.glob(".seed-*.tmp"):
        tmp_file.unlink(missing_ok=True)


def load_fonts() -> Dict[str, ImageFont.FreeTypeFont]:
    """Nạp font `BeVietnamPro` tiếng Việt; thoát lỗi rõ nếu thiếu font thay vì fallback mất dấu."""
    specs = (
        ("header", "BeVietnamPro-Bold.ttf", 34),
        ("title", "BeVietnamPro-Bold.ttf", 28),
        ("restaurant", "BeVietnamPro-SemiBold.ttf", 26),
        ("body", "BeVietnamPro-Regular.ttf", 20),
        ("small", "BeVietnamPro-Medium.ttf", 17),
        ("stamp", "BeVietnamPro-Bold.ttf", 16),
    )
    fonts: Dict[str, ImageFont.FreeTypeFont] = {}
    for key, filename, size in specs:
        font_path = FONT_DIR / filename
        if not font_path.is_file():
            raise FileNotFoundError(f"Missing required Vietnamese font: {font_path}")
        fonts[key] = ImageFont.truetype(str(font_path), size)
    return fonts


def render_certificate_image(
    restaurant_id: int,
    restaurant_name: str,
    code: str,
    label: str,
    rng: random.Random,
    fonts: Dict[str, ImageFont.FreeTypeFont],
) -> Image.Image:
    """Vẽ ảnh giấy chứng nhận mẫu 600x800 có dấu mờ thử nghiệm và bố cục tiếng Việt rõ nét."""
    width, height = 600, 800
    bg_color = rng.choice(PAPER_PALETTE)
    accent = rng.choice(ACCENT_PALETTE)
    ink_dark = (24, 24, 27)
    ink_muted = (82, 82, 91)

    img = Image.new("RGB", (width, height), bg_color)
    draw = ImageDraw.Draw(img)

    # Khung viền kép cổ điển
    draw.rectangle((22, 22, width - 22, height - 22), outline=accent, width=4)
    draw.rectangle((34, 34, width - 34, height - 34), outline=accent, width=1)

    # Quốc hiệu / tiêu đề mẫu
    draw.text((300, 80), "CƠ QUAN QUẢN LÝ MẪU PTC1", font=fonts["small"], fill=ink_muted, anchor="mm")
    draw.line((180, 102, 420, 102), fill=accent, width=2)
    draw.text((300, 152), "GIẤY CHỨNG NHẬN", font=fonts["header"], fill=accent, anchor="mm")

    # Nhãn loại chứng chỉ
    badge_text = label.strip().upper()
    draw.rounded_rectangle((110, 192, 490, 244), radius=10, fill=accent)
    draw.text((300, 218), badge_text[:28], font=fonts["title"], fill=(255, 255, 255), anchor="mm")

    # Mô tả ngắn loại chứng chỉ
    subtitle = LICENSE_SUBTITLES.get(code.upper(), f"Chứng nhận đạt chuẩn {label}")
    sub_lines = textwrap.wrap(subtitle, width=36)[:2]
    y_cursor = 284
    for line in sub_lines:
        draw.text((300, y_cursor), line, font=fonts["body"], fill=ink_muted, anchor="mm")
        y_cursor += 28

    # Tên quán ăn (tự xuống dòng gọn gàng)
    draw.text((300, 368), "Cấp cho cơ sở kinh doanh:", font=fonts["small"], fill=ink_muted, anchor="mm")
    name_lines = textwrap.wrap(restaurant_name.strip(), width=26)[:3]
    y_cursor = 414
    for line in name_lines:
        draw.text((300, y_cursor), line, font=fonts["restaurant"], fill=ink_dark, anchor="mm")
        y_cursor += 36

    # Số giấy phép mẫu & hiệu lực (rõ ràng là dữ liệu mẫu theo DEC-014)
    sample_num = f"SAMPLE-{restaurant_id:05d}-{rng.randint(1000, 9999)}"
    issue_year = rng.choice((2025, 2026))
    issue_month = rng.randint(1, 12)
    draw.line((90, 535, 510, 535), fill=(215, 208, 195), width=1)
    draw.text((300, 566), f"Số hồ sơ: {sample_num}", font=fonts["body"], fill=ink_dark, anchor="mm")
    draw.text(
        (300, 600),
        f"Ngày cấp mẫu: {issue_month:02d}/{issue_year}  •  Hiệu lực: 03 năm",
        font=fonts["small"],
        fill=ink_muted,
        anchor="mm",
    )

    # Con dấu tròn đỏ kiểu hành chính ở góc dưới phải
    stamp_cx, stamp_cy, stamp_r = 458, 692, 54
    stamp_red = (185, 28, 28)
    draw.ellipse(
        (stamp_cx - stamp_r, stamp_cy - stamp_r, stamp_cx + stamp_r, stamp_cy + stamp_r),
        outline=stamp_red,
        width=3,
    )
    draw.ellipse(
        (stamp_cx - stamp_r + 7, stamp_cy - stamp_r + 7, stamp_cx + stamp_r - 7, stamp_cy + stamp_r - 7),
        outline=stamp_red,
        width=1,
    )
    draw.text((stamp_cx, stamp_cy - 10), "ĐÃ XÁC", font=fonts["stamp"], fill=stamp_red, anchor="mm")
    draw.text((stamp_cx, stamp_cy + 12), "THỰC MẪU", font=fonts["stamp"], fill=stamp_red, anchor="mm")

    # Dấu mờ cảnh báo dữ liệu thử nghiệm (tuân thủ DEC-014)
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)
    odraw.text(
        (300, 742),
        "ẢNH MẪU – DỮ LIỆU THỬ NGHIỆM",
        font=fonts["small"],
        fill=(185, 28, 28, 140),
        anchor="mm",
    )
    return Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")


def atomic_write_webp(img: Image.Image, dest: Path) -> None:
    """Ghi ảnh WebP nguyên tử qua tệp tạm rồi `os.replace` để không bao giờ sinh tệp hỏng."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(dir=str(dest.parent), prefix=".seed-", suffix=".tmp")
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as handle:
            img.save(handle, format="WEBP", quality=82, method=4)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(str(tmp_path), str(dest))
    except BaseException:
        tmp_path.unlink(missing_ok=True)
        raise


def run_seed(
    *,
    base_seed: int = 2026,
    force: bool = False,
    dry_run: bool = False,
    limit: Optional[int] = None,
) -> SeedStats:
    """Thực thi vòng lặp sinh ảnh minh chứng mẫu cho mọi quán có chứng chỉ kích hoạt.

    - Ném `RuntimeError` ngay nếu `APP_ENV=production` để bảo vệ môi trường thật (`DEC-014`).
    - Mỗi quán chạy trong 1 giao dịch độc lập; xung đột CAS với Admin upload được đếm vào `conflicts`.
    """
    app_env = os.getenv("APP_ENV", "").strip().lower()
    if app_env == "production":
        raise RuntimeError("Refusing to seed sample certificate images in APP_ENV=production.")

    fonts = load_fonts()
    if not dry_run:
        PROOF_DIR.mkdir(parents=True, exist_ok=True)
        cleanup_orphan_temp_files()

    stats = SeedStats()
    db = SessionLocal()
    try:
        catalog_map = ServiceLicenseService.get_catalog_map(db)
        active_catalog = {
            code.upper(): item for code, item in catalog_map.items() if item.is_active
        }

        query = db.query(Restaurant).order_by(Restaurant.id.asc())
        if limit is not None and limit > 0:
            query = query.limit(limit)
        restaurants: List[Restaurant] = query.all()

        for rest in restaurants:
            raw_licenses = rest.service_licenses or []
            if not raw_licenses:
                continue

            current_images: Dict[str, str] = dict(rest.service_license_images or {})
            seen_codes = set()
            pending_old_urls: List[str] = []

            try:
                if dry_run:
                    db.execute(text("SET TRANSACTION READ ONLY"))

                for raw_code in raw_licenses:
                    norm_code = str(raw_code or "").strip().upper()
                    if not norm_code or norm_code in seen_codes:
                        continue
                    seen_codes.add(norm_code)

                    catalog_item = active_catalog.get(norm_code)
                    if catalog_item is None:
                        continue

                    existing_url = str(current_images.get(norm_code) or "").strip()
                    target_name = build_seed_filename(rest.id, norm_code, base_seed)
                    target_url = f"{URL_PREFIX}{target_name}"
                    target_path = PROOF_DIR / target_name

                    action = "skip"
                    if not existing_url:
                        action = "create"
                    elif is_seed_url(existing_url):
                        existing_path = PROOF_DIR / existing_url[len(URL_PREFIX) :]
                        if force:
                            action = "regen"
                        elif not existing_path.is_file():
                            action = "heal"
                        else:
                            action = "skip"
                    else:
                        stats.foreign += 1
                        continue

                    if action == "skip":
                        stats.skipped += 1
                        continue

                    if dry_run:
                        if action == "create":
                            stats.created += 1
                        elif action == "heal":
                            stats.healed += 1
                        else:
                            stats.regenerated += 1
                        continue

                    rng_seed = int(
                        hashlib.sha1(f"{base_seed}:{rest.id}:{norm_code}".encode("utf-8")).hexdigest()[:8],
                        16,
                    )
                    img = render_certificate_image(
                        restaurant_id=rest.id,
                        restaurant_name=rest.name,
                        code=norm_code,
                        label=catalog_item.label,
                        rng=random.Random(rng_seed),
                        fonts=fonts,
                    )

                    # Nếu đang heal đúng tên cũ thì ghi lại đúng đường dẫn cũ, ngược lại dùng target_path
                    if action == "heal":
                        heal_path = PROOF_DIR / existing_url[len(URL_PREFIX) :]
                        atomic_write_webp(img, heal_path)
                        stats.healed += 1
                        continue

                    atomic_write_webp(img, target_path)
                    res = db.execute(
                        CAS_UPDATE_SQL,
                        {
                            "rid": rest.id,
                            "code": norm_code,
                            "url": target_url,
                            "expected": existing_url,
                        },
                    )
                    if res.rowcount == 0:
                        # Admin vừa cập nhật khoá này song song -> hoàn tác tệp mới nếu khác tên cũ
                        if target_url != existing_url:
                            safe_unlink_seed_url(target_url)
                        stats.conflicts += 1
                        continue

                    if action == "create":
                        stats.created += 1
                    else:
                        stats.regenerated += 1
                        if existing_url and existing_url != target_url:
                            pending_old_urls.append(existing_url)

                if dry_run:
                    db.rollback()
                else:
                    db.commit()
                    for old_url in pending_old_urls:
                        safe_unlink_seed_url(old_url)
            except Exception as exc:
                db.rollback()
                stats.errors += 1
                print(f"[ERROR] restaurant_id={rest.id}: {exc}", file=sys.stderr)
    finally:
        db.close()

    return stats


def main() -> int:
    """Điểm vào CLI cho script seed ảnh minh chứng giấy phép mẫu."""
    parser = argparse.ArgumentParser(description="Seed sample certificate proof WebP images into ptc1_db.")
    parser.add_argument("--seed", type=int, default=2026, help="Base deterministic RNG seed (default: 2026).")
    parser.add_argument("--force", action="store_true", help="Regenerate existing seed_* images (never overwrites Admin uploads).")
    parser.add_argument("--dry-run", action="store_true", help="Simulate actions without writing files or modifying DB.")
    parser.add_argument("--limit", type=int, default=None, help="Optional max number of restaurants to process.")
    args = parser.parse_args()

    try:
        stats = run_seed(
            base_seed=args.seed,
            force=args.force,
            dry_run=args.dry_run,
            limit=args.limit,
        )
    except RuntimeError as exc:
        print(f"[BLOCKED] {exc}", file=sys.stderr)
        return 2

    mode = "DRY-RUN" if args.dry_run else "APPLIED"
    print(
        f"[{mode}] created={stats.created} healed={stats.healed} "
        f"regenerated={stats.regenerated} skipped={stats.skipped} "
        f"foreign={stats.foreign} conflicts={stats.conflicts} errors={stats.errors}"
    )
    return 1 if stats.errors > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
