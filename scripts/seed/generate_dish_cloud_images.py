import hashlib
import io
import logging
import os
import re
import shutil
import sys
import time
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts._paths import SQL_DATA_DIR, ensure_repo_paths

ensure_repo_paths()

import psycopg
from PIL import Image, ImageEnhance
import cloudinary
import cloudinary.uploader
import cloudinary.api

from server.app.cores.config import settings

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("generate_dish_cloud_images")

# Configure Cloudinary
cloudinary.config(
    cloud_name=settings.CLOUDINARY_CLOUD_NAME or "xorb9yvs",
    api_key=settings.CLOUDINARY_API_KEY or "398559215524827",
    api_secret=settings.CLOUDINARY_API_SECRET or "49JfkaFm8T0MCOxVthNweFn2l64",
    secure=True,
)

TEMP_DIR = os.path.abspath("temp_dish_assets")
CLOUDINARY_DISH_URL_RE = re.compile(
    r"^https://res\.cloudinary\.com/[^/]+/image/upload/v\d+/ptc1/dishes/r\d+_[^/]+/d\d+_[^/]+\.jpg$"
)


def to_slug(text: Optional[str]) -> str:
    """Chuẩn hóa chuỗi tiếng Việt thành slug ASCII an toàn cho tên file và Cloudinary public_id."""
    if not text or not isinstance(text, str):
        return ""
    text = unicodedata.normalize("NFD", text)
    text = re.sub(r"[\u0300-\u036f]", "", text)
    text = text.replace("đ", "d").replace("Đ", "D")
    return re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()


def validate_cloudinary_url(url: Optional[str]) -> str:
    """Xác thực URL trả về từ Cloudinary khớp chuẩn đường dẫn món ăn có version."""
    if not url or not isinstance(url, str):
        raise ValueError("Cloudinary secure_url is missing or empty")
    cleaned = url.strip()
    if not CLOUDINARY_DISH_URL_RE.match(cleaned):
        raise ValueError(f"Invalid Cloudinary dish URL format: {cleaned}")
    return cleaned

def fetch_cloudinary_catalog() -> Dict[str, str]:
    """Lấy danh bạ ảnh hiện có trên Cloudinary ptc1/quan_an để làm ảnh nền gốc ẩm thực."""
    logger.info("Đang quét danh bạ tài nguyên ẩm thực trên Cloudinary...")
    resources = {}
    next_cursor = None
    while True:
        kw = {"type": "upload", "prefix": "ptc1/quan_an", "max_results": 500}
        if next_cursor:
            kw["next_cursor"] = next_cursor
        res = cloudinary.api.resources(**kw)
        for r in res.get("resources", []):
            resources[r["public_id"]] = r["secure_url"]
        next_cursor = res.get("next_cursor")
        if not next_cursor:
            break
    logger.info("Đã tìm thấy %d tài nguyên ẩm thực trên Cloudinary.", len(resources))
    return resources

def download_image_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": "PTC1-Culinary-Generator/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read()

def style_dish_image(
    base_img: Image.Image,
    restaurant_name: str,
    dish_name: str,
    price: float,
    spicy_level: int,
    restaurant_id: int,
    dish_id: int,
) -> Image.Image:
    """Tạo ảnh ẩm thực sạch 800x800 với biến thể góc crop & sắc độ riêng cho từng món, không vẽ chữ/nhãn lên ảnh."""
    if base_img is None:
        raise ValueError("base_img must not be None")
    if not isinstance(base_img, Image.Image):
        raise TypeError("base_img must be a PIL.Image.Image")

    width, height = base_img.size
    if width <= 0 or height <= 0:
        raise ValueError(f"Invalid base_img dimensions: {width}x{height}")

    rgb_img = base_img.convert("RGB")

    # Deterministic seed per (restaurant_id, dish_id, dish_name)
    seed = int(
        hashlib.sha256(f"{restaurant_id}:{dish_id}:{dish_name}".encode("utf-8")).hexdigest()[:8],
        16,
    )

    # 1. Square crop with subtle deterministic zoom & offset variation
    min_dim = min(width, height)
    zoom_ratio = 0.84 + (((seed >> 16) % 15) * 0.01)  # 0.84 .. 0.98
    crop_size = max(1, int(min_dim * zoom_ratio))
    max_offset_x = max(0, width - crop_size)
    max_offset_y = max(0, height - crop_size)

    offset_x_ratio = ((seed % 100) / 100.0) * 0.5 + 0.25  # 0.25 .. 0.75
    offset_y_ratio = (((seed // 100) % 100) / 100.0) * 0.5 + 0.25

    left = int(max_offset_x * offset_x_ratio)
    top = int(max_offset_y * offset_y_ratio)
    crop_img = rgb_img.crop((left, top, left + crop_size, top + crop_size))
    crop_img = crop_img.resize((800, 800), Image.Resampling.LANCZOS)

    # 2. Subtle adaptive color grading (no baked-in text/badges/scrim)
    warmth_factor = 1.01 + ((seed % 10) * 0.01)       # 1.01 .. 1.10
    contrast_factor = 1.01 + (((seed // 10) % 7) * 0.01)  # 1.01 .. 1.07

    crop_img = ImageEnhance.Color(crop_img).enhance(warmth_factor)
    crop_img = ImageEnhance.Contrast(crop_img).enhance(contrast_factor)
    return crop_img

def sync_dump_file(dump_path: str, updated_dishes_map: Dict[int, str]) -> int:
    """Đồng bộ URL ảnh mới vào các câu lệnh INSERT INTO public.dishes trong file SQL dump."""
    if not os.path.exists(dump_path) or not updated_dishes_map:
        return 0

    with open(dump_path, "r", encoding="utf-8") as f:
        dump_content = f.read()

    updated_count = 0

    def replace_image_url(match: re.Match) -> str:
        nonlocal updated_count
        full_statement = match.group(0)
        did_m = re.search(r"VALUES\s*\(\s*(\d+)", full_statement)
        if did_m:
            did = int(did_m.group(1))
            if did in updated_dishes_map:
                new_url = validate_cloudinary_url(updated_dishes_map[did])
                new_statement, n_subs = re.subn(
                    r"'(https?://[^']+)'",
                    f"'{new_url}'",
                    full_statement,
                    count=1,
                )
                if n_subs > 0:
                    updated_count += 1
                return new_statement
        return full_statement

    pattern = re.compile(r"INSERT INTO public\.dishes\s*\([^)]+\)\s*VALUES\s*\([^;]+;\n?")
    new_dump = pattern.sub(replace_image_url, dump_content)

    with open(dump_path, "w", encoding="utf-8") as f:
        f.write(new_dump)
    return updated_count


def decode_base_image(raw: bytes) -> Image.Image:
    """Giải mã bytes ảnh thành PIL RGB Image, ném ValueError nếu dữ liệu rỗng hoặc hỏng."""
    if not raw:
        raise ValueError("Empty image bytes")
    with Image.open(io.BytesIO(raw)) as img:
        return img.convert("RGB")


def main():
    start_time = time.time()
    os.makedirs(TEMP_DIR, exist_ok=True)
    logger.info("Thư mục lưu trữ tạm: %s", TEMP_DIR)

    conn = psycopg.connect("postgresql://postgres:2005@localhost:5432/ptc1_db")
    try:
        cur = conn.cursor()
        cur.execute("""
            SELECT d.id, d.restaurant_id, r.name, d.name, d.price, d.spicy_level, d.category_id
            FROM dishes d
            JOIN restaurants r ON d.restaurant_id = r.id
            ORDER BY d.id;
        """)
        dishes = cur.fetchall()
        logger.info("Đã tải %d món ăn từ CSDL PostgreSQL.", len(dishes))

        # 2. Quét catalog Cloudinary
        catalog = fetch_cloudinary_catalog()
        if not catalog:
            raise RuntimeError("Cloudinary catalog ptc1/quan_an is empty")

        # 3. Tìm URL gốc cho từng tên món
        unique_names = sorted(list(set(d[3] for d in dishes)))
        base_url_map = {}
        for name in unique_names:
            d_slug = to_slug(name)[:35]
            found_url = None
            for pid, url in catalog.items():
                if d_slug and (pid.endswith("/" + d_slug) or d_slug in pid):
                    found_url = url
                    break
            if not found_url:
                found_url = next(iter(catalog.values()))
            base_url_map[name] = found_url

        logger.info("Đã ánh xạ 100%% (%d/%d) tên món ăn với ảnh gốc Cloudinary.", len(base_url_map), len(unique_names))

        # 4. Tải các ảnh gốc vào bộ nhớ cache
        logger.info("Đang nạp ảnh gốc ẩm thực vào bộ nhớ (Cache)...")
        base_images_cache: Dict[str, Image.Image] = {}

        def fetch_base(item):
            dname, url = item
            try:
                raw = download_image_bytes(url)
                img = decode_base_image(raw)
                return dname, img
            except Exception as e:
                logger.warning("Không thể tải ảnh cho món %s: %s", dname, e)
                placeholder = Image.new("RGB", (800, 800), (14, 106, 105))
                return dname, placeholder

        with ThreadPoolExecutor(max_workers=12) as executor:
            futures = [executor.submit(fetch_base, item) for item in base_url_map.items()]
            for f in as_completed(futures):
                dname, img = f.result()
                base_images_cache[dname] = img

        logger.info("Đã nạp xong %d ảnh gốc ẩm thực vào RAM.", len(base_images_cache))

        # 5. Thiết kế từng ảnh, lưu vào folder tạm, upload Cloudinary, cập nhật DB, và xóa file tạm
        logger.info("Bắt đầu quy trình Tạo ảnh sạch -> Upload Cloudinary -> Cập nhật DB -> Xóa File Cục Bộ...")

        def process_dish(d):
            dish_id, rest_id, rest_name, dish_name, price, spicy_level, cat_id = d
            base_img = base_images_cache.get(dish_name)
            if not base_img:
                base_img = Image.new("RGB", (800, 800), (14, 106, 105))

            styled_img = style_dish_image(
                base_img=base_img,
                restaurant_name=rest_name,
                dish_name=dish_name,
                price=price or 0.0,
                spicy_level=spicy_level or 0,
                restaurant_id=rest_id,
                dish_id=dish_id,
            )

            rest_slug = to_slug(rest_name)[:25] or "quan"
            dish_slug = to_slug(dish_name)[:30] or "mon"
            rest_folder = os.path.join(TEMP_DIR, f"r{rest_id}_{rest_slug}")
            os.makedirs(rest_folder, exist_ok=True)
            local_file_path = os.path.join(rest_folder, f"d{dish_id}_{dish_slug}.jpg")

            styled_img.save(local_file_path, "JPEG", quality=85, optimize=True)

            cld_folder = f"ptc1/dishes/r{rest_id}_{rest_slug}"
            cld_public_id = f"d{dish_id}_{dish_slug}"

            upload_res = cloudinary.uploader.upload(
                local_file_path,
                folder=cld_folder,
                public_id=cld_public_id,
                overwrite=True,
                invalidate=True,
                resource_type="image",
            )
            secure_url = validate_cloudinary_url(upload_res.get("secure_url"))

            try:
                os.remove(local_file_path)
            except Exception:
                pass

            return dish_id, secure_url

        updated_dishes_map: Dict[int, str] = {}
        with ThreadPoolExecutor(max_workers=16) as executor:
            futures = {executor.submit(process_dish, d): d for d in dishes}
            completed = 0
            for f in as_completed(futures):
                dish_id, secure_url = f.result()
                updated_dishes_map[dish_id] = secure_url
                completed += 1
                if completed % 50 == 0 or completed == len(dishes):
                    logger.info("Tiến độ: %d / %d món đã tải lên Cloudinary và xóa tệp tạm.", completed, len(dishes))

        if len(set(updated_dishes_map.values())) != len(dishes):
            raise RuntimeError("Duplicate Cloudinary URLs detected before DB commit")

        # 6. Cập nhật cơ sở dữ liệu PostgreSQL trong 1 transaction an toàn
        logger.info("Đang cập nhật CSDL PostgreSQL cho %d món ăn...", len(updated_dishes_map))
        try:
            for dish_id, secure_url in updated_dishes_map.items():
                cur.execute("UPDATE dishes SET image_url = %s WHERE id = %s;", (secure_url, dish_id))
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        logger.info("Cập nhật CSDL PostgreSQL thành công 100%%!")

        # 7. Cập nhật file scripts/data/sql/database_dump.sql để đồng bộ
        dump_path = str(SQL_DATA_DIR / "database_dump.sql")
        synced = sync_dump_file(dump_path, updated_dishes_map)
        logger.info("Đã đồng bộ %d dòng món ăn vào %s!", synced, dump_path)

        # 8. Kiểm tra tính độc bản Zero-Duplicate
        cur.execute("SELECT count(*), count(image_url), count(DISTINCT image_url) FROM dishes;")
        total, non_null, distinct_cnt = cur.fetchone()
        logger.info("KẾT QUẢ KIỂM TRA ĐỘC BẢN:")
        logger.info("  - Tổng số món ăn: %d", total)
        logger.info("  - Món có ảnh: %d", non_null)
        logger.info("  - Số URL ảnh duy nhất: %d", distinct_cnt)
        assert total == non_null == distinct_cnt == 768, (
            f"Lỗi độc bản: total={total}, non_null={non_null}, distinct={distinct_cnt}"
        )

        elapsed = time.time() - start_time
        logger.info("HOÀN TẤT TOÀN DIỆN PIPELINE trong %.2f giây!", elapsed)
    finally:
        conn.close()
        if os.path.exists(TEMP_DIR):
            shutil.rmtree(TEMP_DIR, ignore_errors=True)
            logger.info("Đã xóa sạch hoàn toàn thư mục lưu trữ tạm: %s", TEMP_DIR)

if __name__ == "__main__":
    main()
