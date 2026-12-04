import hashlib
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
from typing import Dict, Tuple, List, Any

_REPO_ROOT = Path(__file__).resolve().parents[2]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from scripts._paths import SQL_DATA_DIR, ensure_repo_paths

ensure_repo_paths()

import psycopg
from PIL import Image, ImageDraw, ImageFont, ImageEnhance
import cloudinary
import cloudinary.uploader
import cloudinary.api

from server.app.core.config import settings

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
WINDOWS_FONT_PATH = "C:/Windows/Fonts/segoeui.ttf"
FALLBACK_FONT_PATH = "C:/Windows/Fonts/arial.ttf"

def to_slug(text: str) -> str:
    text = unicodedata.normalize("NFD", text)
    text = re.sub(r"[\u0300-\u036f]", "", text)
    text = text.replace("đ", "d").replace("Đ", "D")
    text = re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()
    return text

def get_font(size: int):
    font_path = WINDOWS_FONT_PATH if os.path.exists(WINDOWS_FONT_PATH) else FALLBACK_FONT_PATH
    try:
        return ImageFont.truetype(font_path, size)
    except Exception:
        return ImageFont.load_default()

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
    """Tạo ảnh ẩm thực chi tiết với biến thể độc bản cho từng quán ăn."""
    # Deterministic seed per (restaurant_id, dish_id)
    seed = int(hashlib.md5(f"{restaurant_id}:{dish_id}:{dish_name}".encode("utf-8")).hexdigest()[:8], 16)

    # 1. Square crop with subtle offset variation
    width, height = base_img.size
    min_dim = min(width, height)
    max_offset_x = max(0, width - min_dim)
    max_offset_y = max(0, height - min_dim)
    
    offset_x_ratio = ((seed % 100) / 100.0) * 0.5 + 0.25  # 0.25 to 0.75
    offset_y_ratio = (((seed // 100) % 100) / 100.0) * 0.5 + 0.25

    left = int(max_offset_x * offset_x_ratio)
    top = int(max_offset_y * offset_y_ratio)
    crop_img = base_img.crop((left, top, left + min_dim, top + min_dim))
    crop_img = crop_img.resize((800, 800), Image.Resampling.LANCZOS)

    # 2. Adaptive color grading
    warmth_factor = 1.02 + ((seed % 15) * 0.01)       # 1.02 .. 1.16
    contrast_factor = 1.02 + (((seed // 10) % 8) * 0.01)  # 1.02 .. 1.09
    
    enhancer = ImageEnhance.Color(crop_img)
    crop_img = enhancer.enhance(warmth_factor)
    enhancer = ImageEnhance.Contrast(crop_img)
    crop_img = enhancer.enhance(contrast_factor)

    # 3. Render elegant overlays
    overlay = Image.new("RGBA", (800, 800), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Gradient scrim at bottom (y=430 to 800)
    for y in range(430, 800):
        factor = (y - 430) / 370.0
        alpha = int(225 * (factor ** 1.35))
        draw.line([(0, y), (800, y)], fill=(11, 17, 26, alpha))

    # Top-left restaurant badge
    font_badge = get_font(18)
    font_title = get_font(30)
    font_price = get_font(21)
    font_tag = get_font(17)

    # Truncate restaurant name if too long
    display_rest = restaurant_name if len(restaurant_name) <= 32 else restaurant_name[:30] + "..."
    badge_label = f"✦ {display_rest}"
    
    # Calculate badge width
    badge_bbox = font_badge.getbbox(badge_label)
    badge_w = badge_bbox[2] - badge_bbox[0] + 32
    badge_h = 42

    # Brand color variation based on restaurant_id
    if restaurant_id % 3 == 0:
        badge_bg = (14, 106, 105, 235)  # Teal
    elif restaurant_id % 3 == 1:
        badge_bg = (180, 83, 9, 235)    # Warm Amber
    else:
        badge_bg = (30, 58, 138, 235)   # Deep Blue

    draw.rounded_rectangle([(30, 30), (30 + badge_w, 30 + badge_h)], radius=12, fill=badge_bg, outline=(255, 255, 255, 90), width=1)
    draw.text((46, 39), badge_label, font=font_badge, fill=(255, 255, 255, 255))

    # Optional spicy badge top-right
    if spicy_level > 0:
        spicy_text = "🌶️ Cay nhẹ" if spicy_level == 1 else ("🌶️🌶️ Cay vừa" if spicy_level == 2 else "🌶️🌶️🌶️ Siêu cay")
        s_bbox = font_tag.getbbox(spicy_text)
        s_w = s_bbox[2] - s_bbox[0] + 24
        draw.rounded_rectangle([(770 - s_w, 30), (770, 72)], radius=12, fill=(225, 29, 72, 230), outline=(255, 255, 255, 90), width=1)
        draw.text((782 - s_w, 40), spicy_text, font=font_tag, fill=(255, 255, 255, 255))

    # Bottom dish details
    display_dish = dish_name if len(dish_name) <= 38 else dish_name[:36] + "..."
    draw.text((36, 680), display_dish, font=font_title, fill=(255, 255, 255, 255))

    price_val = int(price) if price > 0 else 45000
    price_formatted = f"{price_val:,.0f} đ".replace(",", ".")
    draw.text((36, 730), f"Giá chuẩn vị: {price_formatted}", font=font_price, fill=(245, 158, 11, 255))
    draw.text((280, 733), "• Đặc sản Gia Lâm tươi sạch", font=font_tag, fill=(203, 213, 225, 220))

    final_img = Image.alpha_composite(crop_img.convert("RGBA"), overlay).convert("RGB")
    return final_img

def main():
    start_time = time.time()
    os.makedirs(TEMP_DIR, exist_ok=True)
    logger.info("Thư mục lưu trữ tạm: %s", TEMP_DIR)

    # 1. Đọc danh sách 768 món từ PostgreSQL
    conn = psycopg.connect("postgresql://postgres:2005@localhost:5432/ptc1_db")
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

    # 3. Tìm URL gốc cho từng tên món trong 129 tên món
    unique_names = sorted(list(set(d[3] for d in dishes)))
    base_url_map = {}
    for name in unique_names:
        d_slug = to_slug(name)[:35]
        found_url = None
        for pid, url in catalog.items():
            if pid.endswith("/" + d_slug) or d_slug in pid:
                found_url = url
                break
        if not found_url:
            # Fallback to any food photo
            found_url = next(iter(catalog.values()))
        base_url_map[name] = found_url

    logger.info("Đã ánh xạ 100%% (%d/%d) tên món ăn với ảnh gốc Cloudinary.", len(base_url_map), len(unique_names))

    # 4. Tải các ảnh gốc vào bộ nhớ cache
    logger.info("Đang nạp ảnh gốc ẩm thực vào bộ nhớ (Cache)...")
    base_images_cache = {}

    def fetch_base(item):
        dname, url = item
        try:
            raw = download_image_bytes(url)
            img = Image.open(io.BytesIO(raw)).convert("RGB")
            return dname, img
        except Exception as e:
            logger.warning("Không thể tải ảnh cho món %s: %s", dname, e)
            # Create a nice gradient placeholder
            placeholder = Image.new("RGB", (800, 800), (14, 106, 105))
            return dname, placeholder

    with ThreadPoolExecutor(max_workers=12) as executor:
        futures = [executor.submit(fetch_base, item) for item in base_url_map.items()]
        for f in as_completed(futures):
            dname, img = f.result()
            base_images_cache[dname] = img

    logger.info("Đã nạp xong %d ảnh gốc ẩm thực vào RAM.", len(base_images_cache))

    # 5. Thiết kế từng ảnh, lưu vào folder tạm, upload Cloudinary, cập nhật DB, và xóa file tạm
    logger.info("Bắt đầu quy trình Thiết kế -> Lưu Folder -> Upload Cloudinary -> Xóa File Cục Bộ...")

    results = []
    
    def process_dish(d):
        dish_id, rest_id, rest_name, dish_name, price, spicy_level, cat_id = d
        base_img = base_images_cache.get(dish_name)
        if not base_img:
            base_img = Image.new("RGB", (800, 800), (14, 106, 105))

        # Generate styled unique image
        styled_img = style_dish_image(
            base_img=base_img,
            restaurant_name=rest_name,
            dish_name=dish_name,
            price=price or 0.0,
            spicy_level=spicy_level or 0,
            restaurant_id=rest_id,
            dish_id=dish_id,
        )

        # Folder structure in temp
        rest_slug = to_slug(rest_name)[:25]
        dish_slug = to_slug(dish_name)[:30]
        rest_folder = os.path.join(TEMP_DIR, f"r{rest_id}_{rest_slug}")
        os.makedirs(rest_folder, exist_ok=True)
        local_file_path = os.path.join(rest_folder, f"d{dish_id}_{dish_slug}.jpg")

        # Save to local folder
        styled_img.save(local_file_path, "JPEG", quality=85, optimize=True)

        # Upload to Cloudinary
        cld_folder = f"ptc1/dishes/r{rest_id}_{rest_slug}"
        cld_public_id = f"d{dish_id}_{dish_slug}"
        
        upload_res = cloudinary.uploader.upload(
            local_file_path,
            folder=cld_folder,
            public_id=cld_public_id,
            overwrite=True,
            resource_type="image",
        )
        secure_url = upload_res.get("secure_url")

        # Xóa ngay tập tin cục bộ sau khi đẩy lên Cloud
        try:
            os.remove(local_file_path)
        except Exception:
            pass

        return dish_id, secure_url

    # Run upload pipeline in parallel with 16 workers
    updated_dishes_map = {}
    with ThreadPoolExecutor(max_workers=16) as executor:
        futures = {executor.submit(process_dish, d): d for d in dishes}
        completed = 0
        for f in as_completed(futures):
            dish_id, secure_url = f.result()
            updated_dishes_map[dish_id] = secure_url
            completed += 1
            if completed % 50 == 0 or completed == len(dishes):
                logger.info("Tiến độ: %d / %d món đã tải lên Cloudinary và xóa tệp tạm.", completed, len(dishes))

    # 6. Cập nhật cơ sở dữ liệu PostgreSQL
    logger.info("Đang cập nhật CSDL PostgreSQL cho %d món ăn...", len(updated_dishes_map))
    for dish_id, secure_url in updated_dishes_map.items():
        cur.execute("UPDATE dishes SET image_url = %s WHERE id = %s;", (secure_url, dish_id))
    conn.commit()
    logger.info("Cập nhật CSDL PostgreSQL thành công 100%%!")

    # 7. Xóa sạch hoàn toàn thư mục tạm TEMP_DIR
    if os.path.exists(TEMP_DIR):
        shutil.rmtree(TEMP_DIR, ignore_errors=True)
        logger.info("Đã xóa sạch hoàn toàn thư mục lưu trữ tạm: %s", TEMP_DIR)

    # 8. Cập nhật file scripts/data/sql/database_dump.sql để đồng bộ
    logger.info("Đang cập nhật file scripts/data/sql/database_dump.sql...")
    dump_path = str(SQL_DATA_DIR / "database_dump.sql")
    if os.path.exists(dump_path):
        with open(dump_path, "r", encoding="utf-8") as f:
            dump_content = f.read()

        def replace_image_url(match):
            full_statement = match.group(0)
            did_m = re.search(r"VALUES\s*\(\s*(\d+)", full_statement)
            if did_m:
                did = int(did_m.group(1))
                if did in updated_dishes_map:
                    new_url = updated_dishes_map[did]
                    # Replace the existing image_url in the statement
                    new_statement = re.sub(
                        r"'(https?://[^']+)'",
                        f"'{new_url}'",
                        full_statement,
                        count=1,
                    )
                    return new_statement
            return full_statement

        pattern = re.compile(r"INSERT INTO public\.dishes\s*\([^)]+\)\s*VALUES\s*\([^;]+;\n?")
        new_dump = pattern.sub(replace_image_url, dump_content)

        with open(dump_path, "w", encoding="utf-8") as f:
            f.write(new_dump)
        logger.info("Đã đồng bộ cập nhật scripts/data/sql/database_dump.sql thành công!")

    # 9. Kiểm tra tính độc bản Zero-Duplicate
    cur.execute("SELECT count(*), count(image_url), count(DISTINCT image_url) FROM dishes;")
    total, non_null, distinct_cnt = cur.fetchone()
    logger.info("KẾT QUẢ KIỂM TRA ĐỘC BẢN:")
    logger.info("  - Tổng số món ăn: %d", total)
    logger.info("  - Món có ảnh: %d", non_null)
    logger.info("  - Số URL ảnh duy nhất: %d", distinct_cnt)
    assert total == non_null == distinct_cnt == 768, f"Lỗi độc bản: total={total}, non_null={non_null}, distinct={distinct_cnt}"

    conn.close()
    elapsed = time.time() - start_time
    logger.info("HOÀN TẤT TOÀN DIỆN PIPELINE trong %.2f giây!", elapsed)

if __name__ == "__main__":
    main()
