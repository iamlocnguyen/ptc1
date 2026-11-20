import os
import re
import urllib.request
import psycopg
import pytest

from server.app.core.config import settings

def test_dish_images_completeness_and_zero_duplicate():
    """Kiểm tra toàn bộ 768 món ăn đều có ảnh, đúng định dạng Cloudinary và 100% độc bản."""
    conn = psycopg.connect("postgresql://postgres:2005@localhost:5432/ptc1_db")
    cur = conn.cursor()

    # 1. Kiểm tra số lượng và tính toàn vẹn (S1)
    cur.execute("SELECT id, restaurant_id, name, image_url FROM dishes ORDER BY id;")
    dishes = cur.fetchall()
    total_dishes = len(dishes)
    assert total_dishes == 768, f"Kỳ vọng 768 món ăn nhưng tìm thấy {total_dishes}"

    null_or_empty = [d for d in dishes if not d[3] or d[3].strip() == ""]
    assert len(null_or_empty) == 0, f"Có {len(null_or_empty)} món ăn bị thiếu ảnh (image_url is NULL/empty)"

    # 2. Kiểm tra định dạng Cloudinary URL (S2)
    cld_pattern = re.compile(r"^https://res\.cloudinary\.com/xorb9yvs/image/upload/v\d+/ptc1/dishes/r\d+_[^/]+/d\d+_[^/]+\.jpg$")
    invalid_urls = [d for d in dishes if not cld_pattern.match(d[3])]
    assert len(invalid_urls) == 0, f"Có {len(invalid_urls)} URL ảnh không đúng chuẩn Cloudinary: {invalid_urls[:3]}"

    # 3. Kiểm tra Zero-Duplicate Image Policy (S6)
    urls = [d[3] for d in dishes]
    unique_urls = set(urls)
    assert len(unique_urls) == total_dishes, (
        f"Vi phạm Zero-Duplicate Image Policy: {total_dishes} món ăn nhưng chỉ có {len(unique_urls)} URL độc bản! "
        f"Số URL trùng lặp: {total_dishes - len(unique_urls)}"
    )

    # 4. Kiểm tra các món giống nhau ở các quán khác nhau phải có URL khác nhau (S6)
    cur.execute("""
        SELECT name, count(*) 
        FROM dishes 
        GROUP BY name 
        HAVING count(*) > 1 
        ORDER BY count(*) DESC 
        LIMIT 5;
    """)
    popular_dishes = cur.fetchall()
    for dish_name, cnt in popular_dishes:
        cur.execute("SELECT restaurant_id, image_url FROM dishes WHERE name = %s;", (dish_name,))
        instances = cur.fetchall()
        inst_urls = [inst[1] for inst in instances]
        assert len(set(inst_urls)) == len(inst_urls), (
            f"Món '{dish_name}' có {len(inst_urls)} quán bán nhưng phát hiện URL bị trùng lặp!"
        )

    # 5. Kiểm tra tài nguyên cục bộ đã được xóa sạch (S8)
    temp_dir = os.path.abspath("temp_dish_assets")
    assert not os.path.exists(temp_dir), f"Thư mục tạm {temp_dir} chưa được xóa sạch sau khi upload!"

    # 6. Kiểm tra lấy mẫu 3 ảnh ngẫu nhiên trên Cloudinary trả về HTTP 200 OK (S2)
    sample_urls = [dishes[0][3], dishes[total_dishes // 2][3], dishes[-1][3]]
    for url in sample_urls:
        req = urllib.request.Request(url, headers={"User-Agent": "PTC1-Test/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            assert resp.status == 200, f"Ảnh Cloudinary không khả dụng (status {resp.status}): {url}"

    conn.close()
