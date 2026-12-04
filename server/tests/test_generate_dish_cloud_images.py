"""Unit tests (S1–S11) cho pipeline tạo ảnh món ăn sạch `scripts/seed/generate_dish_cloud_images.py`."""

from __future__ import annotations

import io
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image, UnidentifiedImageError

from scripts.seed import generate_dish_cloud_images as gen


def _make_patterned_image(width: int = 800, height: int = 800) -> Image.Image:
    """Tạo ảnh mẫu có gradient màu để kiểm tra crop/biến thể góc chụp."""
    img = Image.new("RGB", (width, height))
    pixels = img.load()
    for y in range(height):
        for x in range(width):
            pixels[x, y] = ((x * 255) // width, (y * 255) // height, 120)
    return img


def test_happy_path_clean_image_has_no_badges_or_bottom_scrim():
    """Happy path: Ảnh đầu ra 800x800 RGB sạch hoàn toàn, không vẽ badge góc trên hay scrim/chữ đáy."""
    uniform_food = Image.new("RGB", (900, 900), (225, 160, 115))
    out = gen.style_dish_image(
        base_img=uniform_food,
        restaurant_name="Cơm Bình Dân Cơm Mẹ Nấu Minh Trang",
        dish_name="Suất cơm sườn rim chua ngọt đậm vị",
        price=45000.0,
        spicy_level=3,
        restaurant_id=295,
        dish_id=1065,
    )

    assert out.size == (800, 800)
    assert out.mode == "RGB"

    # Kiểm tra vùng từng vẽ badge góc trên-trái (45, 50), góc trên-phải (720, 50), và scrim/chữ đáy (150, 730)
    for px in [(45, 50), (160, 50), (720, 50), (150, 700), (300, 740)]:
        r, g, b = out.getpixel(px)
        # Nếu còn scrim tối (11,17,26) hoặc badge xanh/nâu/hồng hoặc chữ trắng, giá trị RGB sẽ lệch mạnh khỏi tông cam ấm
        assert r > 180 and g > 120 and b < 170, f"Phát hiện dấu vết overlay tại {px}: {(r, g, b)}"


def test_happy_path_per_dish_deterministic_variation_and_decode_bytes():
    """Happy path: Cùng món ở 2 quán khác nhau tạo ra ảnh khác nhau; decode_base_image dùng io.BytesIO chuẩn."""
    patterned = _make_patterned_image(900, 900)
    buf = io.BytesIO()
    patterned.save(buf, format="PNG")
    decoded = gen.decode_base_image(buf.getvalue())
    assert decoded.mode == "RGB"
    assert decoded.size == (900, 900)

    out_a = gen.style_dish_image(decoded, "Quán A", "Phở bò", 50000, 1, restaurant_id=1, dish_id=10)
    out_b = gen.style_dish_image(decoded, "Quán B", "Phở bò", 50000, 1, restaurant_id=2, dish_id=11)
    assert out_a.tobytes() != out_b.tobytes()


def test_s1_missing_empty_and_wrong_type_inputs():
    """S1: Thiếu/rỗng/sai kiểu đầu vào ném ValueError/TypeError kiểm soát."""
    with pytest.raises(ValueError, match="must not be None"):
        gen.style_dish_image(None, "Quán A", "Phở", 45000, 0, 1, 1)  # type: ignore[arg-type]

    with pytest.raises(TypeError, match="PIL.Image.Image"):
        gen.style_dish_image("not-an-image", "Quán A", "Phở", 45000, 0, 1, 1)  # type: ignore[arg-type]

    with pytest.raises(ValueError, match="Empty image bytes"):
        gen.decode_base_image(b"")

    assert gen.to_slug(None) == ""
    assert gen.to_slug("") == ""


def test_s2_corrupt_bytes_and_invalid_cloudinary_urls():
    """S2: Dữ liệu ảnh hỏng và URL Cloudinary sai chuẩn bị từ chối."""
    with pytest.raises(UnidentifiedImageError):
        gen.decode_base_image(b"this is not valid image bytes")

    for bad_url in [
        "",
        None,
        "http://res.cloudinary.com/xorb9yvs/image/upload/v1/ptc1/dishes/r1_a/d1_b.jpg",
        "https://evil.example.com/ptc1/dishes/r1_a/d1_b.jpg",
        "https://res.cloudinary.com/xorb9yvs/image/upload/ptc1/dishes/r1_a/d1_b.jpg",  # thiếu v<num>
        "https://res.cloudinary.com/xorb9yvs/image/upload/v123/ptc1/other/r1_a/d1_b.jpg",
    ]:
        with pytest.raises(ValueError):
            gen.validate_cloudinary_url(bad_url)


def test_s3_idempotency_style_and_dump_sync(tmp_path: Path):
    """S3: Chạy lại style_dish_image và sync_dump_file nhiều lần cho kết quả tất định."""
    base = _make_patterned_image(800, 800)
    img1 = gen.style_dish_image(base, "Quán A", "Bún bò", 55000, 2, 228, 810)
    img2 = gen.style_dish_image(base, "Quán A", "Bún bò", 55000, 2, 228, 810)
    assert img1.tobytes() == img2.tobytes()

    dump_file = tmp_path / "dump.sql"
    old_url = "https://res.cloudinary.com/xorb9yvs/image/upload/v100/ptc1/dishes/r1_a/d1_b.jpg"
    new_url = "https://res.cloudinary.com/xorb9yvs/image/upload/v200/ptc1/dishes/r1_a/d1_b.jpg"
    dump_file.write_text(
        f"INSERT INTO public.dishes (id, image_url) VALUES (1, '{old_url}');\n",
        encoding="utf-8",
    )
    assert gen.sync_dump_file(str(dump_file), {1: new_url}) == 1
    first_content = dump_file.read_text(encoding="utf-8")
    assert gen.sync_dump_file(str(dump_file), {1: new_url}) == 1
    assert dump_file.read_text(encoding="utf-8") == first_content


def test_s4_concurrent_rendering_deterministic():
    """S4: Render song song nhiều luồng vẫn giữ tính tất định, không rò rỉ state."""
    base = _make_patterned_image(800, 800)
    expected = gen.style_dish_image(base, "Quán C", "Cơm tấm", 45000, 0, 5, 50).tobytes()

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(
            pool.map(
                lambda _: gen.style_dish_image(base, "Quán C", "Cơm tấm", 45000, 0, 5, 50).tobytes(),
                range(8),
            )
        )
    assert all(r == expected for r in results)


def test_s5_path_traversal_sanitized_in_slug():
    """S5: Ký tự path traversal và dấu phân cách thư mục bị loại bỏ khỏi slug."""
    slug = gen.to_slug("../../../etc/passwd\\..\\secret")
    assert "/" not in slug
    assert "\\" not in slug
    assert ".." not in slug
    assert slug == "etc_passwd_secret"


def test_s6_s7_s8_main_aborts_on_duplicate_or_upload_error_and_cleans_temp(tmp_path: Path):
    """S6/S7/S8: Trùng URL hoặc lỗi upload Cloudinary rollback DB, không commit dở, và luôn xóa TEMP_DIR."""
    fake_temp = tmp_path / "temp_assets"
    fake_conn = MagicMock()
    fake_cur = MagicMock()
    fake_conn.cursor.return_value = fake_cur
    fake_cur.fetchall.return_value = [
        (1, 10, "Quán A", "Món 1", 40000, 0, 1),
        (2, 11, "Quán B", "Món 2", 45000, 1, 1),
    ]

    png_buf = io.BytesIO()
    _make_patterned_image(200, 200).save(png_buf, format="PNG")
    raw_bytes = png_buf.getvalue()

    # S6: Cloudinary trả trùng URL cho cả 2 món -> raise RuntimeError, không commit, TEMP_DIR bị xóa
    dup_url = "https://res.cloudinary.com/xorb9yvs/image/upload/v999/ptc1/dishes/r10_quan_a/d1_mon_1.jpg"
    with (
        patch.object(gen, "TEMP_DIR", str(fake_temp)),
        patch.object(gen.psycopg, "connect", return_value=fake_conn),
        patch.object(gen, "fetch_cloudinary_catalog", return_value={"ptc1/quan_an/mon_1": "https://x/1.jpg"}),
        patch.object(gen, "download_image_bytes", return_value=raw_bytes),
        patch.object(gen.cloudinary.uploader, "upload", return_value={"secure_url": dup_url}),
    ):
        with pytest.raises(RuntimeError, match="Duplicate Cloudinary URLs"):
            gen.main()

    fake_conn.commit.assert_not_called()
    fake_conn.close.assert_called_once()
    assert not fake_temp.exists()

    # S7/S8: Upload lỗi giữa chừng -> không commit DB, TEMP_DIR vẫn được xóa sạch
    fake_conn.reset_mock()
    with (
        patch.object(gen, "TEMP_DIR", str(fake_temp)),
        patch.object(gen.psycopg, "connect", return_value=fake_conn),
        patch.object(gen, "fetch_cloudinary_catalog", return_value={"ptc1/quan_an/mon_1": "https://x/1.jpg"}),
        patch.object(gen, "download_image_bytes", return_value=raw_bytes),
        patch.object(gen.cloudinary.uploader, "upload", side_effect=RuntimeError("Cloudinary down")),
    ):
        with pytest.raises(RuntimeError, match="Cloudinary down"):
            gen.main()

    fake_conn.commit.assert_not_called()
    fake_conn.close.assert_called_once()
    assert not fake_temp.exists()


def test_s9_s10_s11_regex_dump_sync_and_vietnamese_unicode(tmp_path: Path):
    """S9/S10/S11: URL khớp regex test_dish_cloud_images, sync dump bỏ qua file thiếu & giữ nguyên bảng khác, xử lý tiếng Việt/emoji."""
    valid = "https://res.cloudinary.com/xorb9yvs/image/upload/v1796393000/ptc1/dishes/r295_com_binh_dan/d1065_suat_com.jpg"
    assert gen.validate_cloudinary_url(valid) == valid

    assert gen.sync_dump_file(str(tmp_path / "missing.sql"), {1: valid}) == 0

    dump_file = tmp_path / "dump.sql"
    rest_url = "https://res.cloudinary.com/xorb9yvs/image/upload/v100/ptc1/dishes/r295_com_binh_dan/d1065_old.jpg"
    dump_file.write_text(
        f"INSERT INTO public.dishes (id, image_url) VALUES (1065, '{rest_url}');\n"
        f"INSERT INTO public.restaurants (id, image_url) VALUES (295, '{rest_url}');\n",
        encoding="utf-8",
    )
    assert gen.sync_dump_file(str(dump_file), {1065: valid, 9999: valid}) == 1
    content = dump_file.read_text(encoding="utf-8")
    assert f"VALUES (1065, '{valid}');" in content
    assert f"VALUES (295, '{rest_url}');" in content

    # S11: Tên tiếng Việt dài + đ/Đ + emoji không gây lỗi và không tạo slug rỗng
    slug = gen.to_slug("Bún Bò Huế Đệ Nhất 🌶️ Đặc Sản Gia Lâm!")
    assert slug == "bun_bo_hue_de_nhat_dac_san_gia_lam"
    img = gen.style_dish_image(
        Image.new("RGB", (800, 800), (200, 140, 100)),
        "Quán Đệ Nhất ✦ Bún Bò Huế",
        "Bún bò Huế đặc biệt 🌶️ Đệ Nhất",
        55000,
        2,
        228,
        810,
    )
    assert img.size == (800, 800)
