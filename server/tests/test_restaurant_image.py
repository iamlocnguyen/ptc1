import io
import os
import uuid
import pytest
from PIL import Image
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from server.app.core.config import settings
from server.app.core.url_validation import validate_image_url
from server.app.db.init_db import apply_restaurant_image_url_constraint
from server.app.models.dish import Dish
from server.app.models.restaurant import Restaurant
from server.app.services.image_upload_service import (
    ImageUploadService,
    RESTAURANT_UPLOAD_PROFILE,
)
from server.app.services.restaurant_service import RestaurantService


def _make_image_bytes(
    fmt: str = "PNG",
    size: tuple[int, int] = (1600, 1200),
    color=(20, 90, 80),
    mode: str = "RGB",
) -> bytes:
    buf = io.BytesIO()
    img = Image.new(mode, size, color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


def _make_jpeg_with_exif_orientation_and_gps() -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (1400, 700), color=(180, 60, 40))
    exif = Image.Exif()
    # 0x0112 = Orientation (6 = Rotate 90 CW), 0x8825 = GPSInfo tag marker
    exif[0x0112] = 6
    exif[0x010F] = "TestCameraGPS"
    img.save(buf, format="JPEG", exif=exif.tobytes())
    return buf.getvalue()


def _make_animated_webp() -> bytes:
    buf = io.BytesIO()
    f1 = Image.new("RGB", (64, 64), color=(255, 0, 0))
    f2 = Image.new("RGB", (64, 64), color=(0, 255, 0))
    f1.save(buf, format="WEBP", save_all=True, append_images=[f2], duration=100, loop=0)
    return buf.getvalue()


def _create_restaurant_via_api(client: TestClient, image_url=None) -> dict:
    payload = {
        "name": f"Quán Test {uuid.uuid4().hex[:6]}",
        "address": "12 Trâu Quỳ, Gia Lâm, Hà Nội",
        "latitude": 21.0055,
        "longitude": 105.9325,
    }
    if image_url is not None:
        payload["image_url"] = image_url
    res = client.post("/api/v1/admin/restaurants", json=payload)
    assert res.status_code == 201, res.text
    return res.json()


# ============================================================================
# 1. UNIT TESTS — validate_image_url (Happy, Biên, S1, S2, S3)
# ============================================================================
def test_validate_image_url_valid_and_boundaries():
    assert validate_image_url(None) is None
    assert validate_image_url("") is None
    assert validate_image_url("  \t\n  ") is None
    assert (
        validate_image_url("  https://res.cloudinary.com/demo/store.webp?v=1  ")
        == "https://res.cloudinary.com/demo/store.webp?v=1"
    )
    prefix = "https://cdn.example.com/"
    exact_1000 = prefix + ("a" * (1000 - len(prefix)))
    assert len(exact_1000) == 1000
    assert validate_image_url(exact_1000) == exact_1000


@pytest.mark.parametrize(
    "bad_value",
    [
        12345,
        ["https://a.com/a.png"],
        {"url": "https://a.com/a.png"},
        "javascript:alert(1)",
        "JaVaScRiPt:alert(1)",
        "data:text/html;base64,PHNjcmlwdD4=",
        "file:///etc/passwd",
        "ftp://example.com/store.png",
        "https://user:pass@evil.com/store.png",
        "https://good.com@evil.com/store.png",
        "https://",
        "https://example.com/a b.png",
        "https://example.com/a\r\nb.png",
        "https://example.com/a\x00b.png",
        "https://example.com\\a.png",
        "https://cdn.example.com/" + ("a" * 977),  # 1001 ký tự
    ],
)
def test_validate_image_url_rejects_invalid_values(bad_value):
    with pytest.raises(ValueError):
        validate_image_url(bad_value)  # type: ignore[arg-type]


# ============================================================================
# 2. CRUD & ZERO-DUPLICATE TESTS (S1, S2, S3, S6, S10)
# ============================================================================
def test_restaurant_image_url_crud_clear_and_rejects_invalid(
    client: TestClient, db_session: Session
):
    first_url = f"https://cdn.example.com/stores/{uuid.uuid4().hex[:8]}.webp"
    created = _create_restaurant_via_api(client, image_url=f"  {first_url}  ")
    rid = created["id"]
    assert created["image_url"] == first_url

    # Invalid URL must return 422 and keep existing image_url intact
    for bad in [
        "javascript:alert(1)",
        "file:///etc/passwd",
        "https://example.com/a b.jpg",
        "https://u:p@example.com/a.jpg",
        "https://cdn.example.com/" + ("x" * 980),
        999,
    ]:
        res = client.put(
            f"/api/v1/admin/restaurants/{rid}",
            json={"image_url": bad},
        )
        assert res.status_code == 422, f"Expected 422 for {bad}, got {res.status_code}"

    db_session.expire_all()
    assert db_session.get(Restaurant, rid).image_url == first_url

    # Clear with empty string -> None; updating other field preserves image_url
    second_url = f"https://cdn.example.com/stores/{uuid.uuid4().hex[:8]}.webp"
    assert (
        client.put(
            f"/api/v1/admin/restaurants/{rid}",
            json={"image_url": second_url},
        ).status_code
        == 200
    )
    res_other = client.put(
        f"/api/v1/admin/restaurants/{rid}",
        json={"name": "Quán Đổi Tên"},
    )
    assert res_other.status_code == 200
    assert res_other.json()["image_url"] == second_url

    res_clear = client.put(
        f"/api/v1/admin/restaurants/{rid}",
        json={"image_url": "   "},
    )
    assert res_clear.status_code == 200
    assert res_clear.json()["image_url"] is None


def test_duplicate_image_url_returns_409_across_restaurants_and_dishes(
    client: TestClient, db_session: Session
):
    shared_url = f"https://cdn.example.com/unique/{uuid.uuid4().hex[:8]}.webp"
    r1 = _create_restaurant_via_api(client, image_url=shared_url)
    r2 = _create_restaurant_via_api(client)

    # Assigning URL already owned by r1 (including uppercase host / trailing slash) -> 409
    clash_variant = shared_url.replace("https://cdn.example.com", "HTTPS://CDN.EXAMPLE.COM") + "/#top"
    dup_res = client.put(
        f"/api/v1/admin/restaurants/{r2['id']}",
        json={"image_url": clash_variant},
    )
    assert dup_res.status_code == 409, dup_res.text
    assert dup_res.json()["detail"]["code"] == "IMAGE_URL_DUPLICATE"
    assert dup_res.json()["detail"]["conflict_type"] == "restaurant"
    assert dup_res.json()["detail"]["conflict_id"] == r1["id"]

    # r1 updating itself with its own URL -> 200 idempotent
    self_res = client.put(
        f"/api/v1/admin/restaurants/{r1['id']}",
        json={"image_url": shared_url},
    )
    assert self_res.status_code == 200

    # Assigning URL already owned by a dish -> 409
    dish_url = f"https://cdn.example.com/dishes/{uuid.uuid4().hex[:8]}.webp"
    dish = Dish(
        restaurant_id=r1["id"],
        name="Món test ảnh",
        price=45000,
        image_url=dish_url,
    )
    db_session.add(dish)
    db_session.commit()

    dish_clash = client.put(
        f"/api/v1/admin/restaurants/{r2['id']}",
        json={"image_url": dish_url},
    )
    assert dish_clash.status_code == 409
    assert dish_clash.json()["detail"]["conflict_type"] == "dish"

    # Legacy/seeded restaurant whose existing image_url matches a dish's image_url
    # can still update other fields when re-sending the unchanged image_url.
    legacy_rest = Restaurant(
        name="Quán Legacy",
        address="Số 1 Đặng Xá",
        latitude=21.01,
        longitude=105.95,
        image_url=dish_url,
        is_active=True,
    )
    db_session.add(legacy_rest)
    db_session.commit()
    db_session.refresh(legacy_rest)

    legacy_update = client.put(
        f"/api/v1/admin/restaurants/{legacy_rest.id}",
        json={"name": "Quán Legacy Đã Sửa", "image_url": dish_url},
    )
    assert legacy_update.status_code == 200, legacy_update.text
    assert legacy_update.json()["name"] == "Quán Legacy Đã Sửa"


def test_db_check_constraint_rejects_raw_sql_dirty_image_url(
    client: TestClient, db_session: Session
):
    created = _create_restaurant_via_api(client)
    rid = created["id"]
    with pytest.raises(IntegrityError):
        db_session.execute(
            text("UPDATE restaurants SET image_url = 'javascript:alert(1)' WHERE id = :rid"),
            {"rid": rid},
        )
        db_session.commit()
    db_session.rollback()


# ============================================================================
# 3. UPLOAD ENDPOINT TESTS — POST /api/v1/admin/restaurants/{id}/image
# ============================================================================
def test_upload_restaurant_image_happy_resizes_1024_strips_exif_and_cleans_old(
    client: TestClient, db_session: Session, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", None)
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)

    created = _create_restaurant_via_api(client)
    rid = created["id"]

    # 1. JPEG 1400x700 với EXIF Orientation=6 (xoay thành 700x1400 -> resize max 1024) + GPS tag
    jpeg_bytes = _make_jpeg_with_exif_orientation_and_gps()
    res1 = client.post(
        f"/api/v1/admin/restaurants/{rid}/image",
        files={"file": ("../../etc/passwd.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert res1.status_code == 200, res1.text
    url1 = res1.json()["image_url"]
    assert "/uploads/restaurants/" in url1
    assert url1.endswith(".webp")
    assert "passwd" not in url1

    file1 = tmp_path / "restaurants" / url1.rsplit("/", 1)[-1]
    assert file1.exists()
    with Image.open(file1) as saved:
        assert saved.format == "WEBP"
        assert max(saved.width, saved.height) <= 1024
        assert saved.height > saved.width  # EXIF Orientation=6 đã được transpose
        assert len(saved.getexif()) == 0  # EXIF/GPS đã bị xoá sạch

    # 2. Small image 320x240 must NOT be upscaled, and old managed file1 must be cleaned up
    small_png = _make_image_bytes(fmt="PNG", size=(320, 240), mode="P")
    res2 = client.post(
        f"/api/v1/admin/restaurants/{rid}/image",
        files={"file": ("small.png", small_png, "image/png")},
    )
    assert res2.status_code == 200, res2.text
    url2 = res2.json()["image_url"]
    assert url2 != url1
    file2 = tmp_path / "restaurants" / url2.rsplit("/", 1)[-1]
    assert file2.exists()
    assert not file1.exists()  # Old managed file deleted after commit
    with Image.open(file2) as saved2:
        assert saved2.width == 320
        assert saved2.height == 240


def test_upload_restaurant_image_external_url_not_deleted_on_replace(
    client: TestClient, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", None)
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)

    ext_url = f"https://external.example.com/{uuid.uuid4().hex[:8]}.jpg"
    created = _create_restaurant_via_api(client, image_url=ext_url)
    called_urls = []
    orig_cleanup = ImageUploadService.cleanup_managed_image_url

    def _spy(url, **kwargs):
        called_urls.append(url)
        return orig_cleanup(url, **kwargs)

    monkeypatch.setattr(ImageUploadService, "cleanup_managed_image_url", staticmethod(_spy))
    res = client.post(
        f"/api/v1/admin/restaurants/{created['id']}/image",
        files={"file": ("store.png", _make_image_bytes(size=(400, 300)), "image/png")},
    )
    assert res.status_code == 200
    assert called_urls == [ext_url]


def test_upload_restaurant_image_404_fail_fast_and_422_missing_file(
    client: TestClient, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", None)
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)

    res_404 = client.post(
        "/api/v1/admin/restaurants/999999/image",
        files={"file": ("store.png", _make_image_bytes(size=(200, 200)), "image/png")},
    )
    assert res_404.status_code == 404
    assert not (tmp_path / "restaurants").exists()

    created = _create_restaurant_via_api(client)
    res_422 = client.post(f"/api/v1/admin/restaurants/{created['id']}/image")
    assert res_422.status_code == 422


@pytest.mark.parametrize(
    "filename,content,mime",
    [
        ("empty.png", b"", "image/png"),
        ("xss.svg", b'<svg onload="alert(1)"></svg>', "image/svg+xml"),
        ("anim.gif", _make_image_bytes(fmt="GIF", size=(100, 100)), "image/gif"),
        ("anim.webp", _make_animated_webp(), "image/webp"),
        ("fake.jpg", b"<html><script>alert(1)</script></html>", "image/jpeg"),
        ("truncated.png", b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR", "image/png"),
    ],
)
def test_upload_restaurant_image_rejects_malicious_or_corrupt_files(
    client: TestClient, db_session: Session, tmp_path, monkeypatch, filename, content, mime
):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", None)
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)

    created = _create_restaurant_via_api(client)
    rid = created["id"]
    res = client.post(
        f"/api/v1/admin/restaurants/{rid}/image",
        files={"file": (filename, content, mime)},
    )
    assert res.status_code == 400, f"Expected 400 for {filename}, got {res.status_code}: {res.text}"

    db_session.expire_all()
    assert db_session.get(Restaurant, rid).image_url is None
    rest_dir = tmp_path / "restaurants"
    assert not rest_dir.exists() or len(list(rest_dir.iterdir())) == 0


def test_upload_restaurant_image_rejects_oversized_and_decompression_bomb(
    client: TestClient, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", None)
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)

    created = _create_restaurant_via_api(client)
    rid = created["id"]

    # Oversized (> MAX_FILE_SIZE)
    monkeypatch.setattr("server.app.services.image_upload_service.MAX_FILE_SIZE", 1024)
    big = b"\x89PNG\r\n\x1a\n" + (b"0" * 2048)
    assert (
        client.post(
            f"/api/v1/admin/restaurants/{rid}/image",
            files={"file": ("big.png", big, "image/png")},
        ).status_code
        == 400
    )

    # Decompression bomb (pixel limit exceeded)
    monkeypatch.setattr("server.app.services.image_upload_service.MAX_FILE_SIZE", 10 * 1024 * 1024)
    monkeypatch.setattr("server.app.services.image_upload_service.MAX_AVATAR_PIXELS", 1000)
    bomb_png = _make_image_bytes(fmt="PNG", size=(200, 200))  # 40,000 px > 1,000 px
    assert (
        client.post(
            f"/api/v1/admin/restaurants/{rid}/image",
            files={"file": ("bomb.png", bomb_png, "image/png")},
        ).status_code
        == 400
    )


def test_upload_restaurant_image_cleans_up_new_file_when_db_fails(
    client: TestClient, db_session: Session, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", None)
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)

    orig_url = f"https://cdn.example.com/keep/{uuid.uuid4().hex[:8]}.webp"
    created = _create_restaurant_via_api(client, image_url=orig_url)
    rid = created["id"]

    def _boom(*args, **kwargs):
        raise RuntimeError("Simulated DB commit failure")

    monkeypatch.setattr(RestaurantService, "set_restaurant_image", staticmethod(_boom))

    with pytest.raises(RuntimeError, match="Simulated DB commit failure"):
        client.post(
            f"/api/v1/admin/restaurants/{rid}/image",
            files={"file": ("store.png", _make_image_bytes(size=(400, 300)), "image/png")},
        )

    rest_dir = tmp_path / "restaurants"
    assert not rest_dir.exists() or len(list(rest_dir.iterdir())) == 0
    db_session.expire_all()
    assert db_session.get(Restaurant, rid).image_url == orig_url


def test_migration_apply_restaurant_image_url_constraint_quarantines_and_is_idempotent(
    db_session: Session,
):
    # Test on a clean connection transaction: drop constraint, insert dirty rows, apply twice
    conn = db_session.connection()
    conn.execute(text("ALTER TABLE restaurants DROP CONSTRAINT IF EXISTS ck_restaurants_image_url_format"))
    conn.execute(text("DROP INDEX IF EXISTS uq_restaurants_image_url"))

    r_dirty = Restaurant(
        name="Quán URL Bẩn",
        address="Hà Nội",
        latitude=21.0,
        longitude=105.9,
        image_url="ftp://legacy.invalid/pic.png",
    )
    r_trim = Restaurant(
        name="Quán Cần Trim",
        address="Hà Nội",
        latitude=21.01,
        longitude=105.91,
        image_url="  https://cdn.example.com/trimmed_mig.webp  ",
    )
    r_empty = Restaurant(
        name="Quán Rỗng",
        address="Hà Nội",
        latitude=21.02,
        longitude=105.92,
        image_url="   ",
    )
    db_session.add_all([r_dirty, r_trim, r_empty])
    db_session.flush()

    apply_restaurant_image_url_constraint(conn)
    apply_restaurant_image_url_constraint(conn)  # Lần 2 idempotent

    db_session.expire_all()
    assert db_session.get(Restaurant, r_dirty.id).image_url is None
    assert db_session.get(Restaurant, r_trim.id).image_url == "https://cdn.example.com/trimmed_mig.webp"
    assert db_session.get(Restaurant, r_empty.id).image_url is None

    q_row = conn.execute(
        text("SELECT old_image_url FROM restaurant_image_url_quarantine WHERE restaurant_id = :rid"),
        {"rid": r_dirty.id},
    ).first()
    assert q_row is not None
    assert q_row[0] == "ftp://legacy.invalid/pic.png"
    db_session.rollback()


def test_req126_restaurant_rejects_dish_url_on_write_sanitizes_on_read_and_enforces_db_check(
    client: TestClient, db_session: Session
):
    dish_asset = f"https://res.cloudinary.com/xorb9yvs/image/upload/v1/ptc1/dishes/{uuid.uuid4().hex[:8]}.jpg"

    # 1. Admin API POST & PUT must reject /ptc1/dishes/ with 422
    bad_create = client.post(
        "/api/v1/admin/restaurants",
        json={
            "name": "Quán Bị Gắn Ảnh Món",
            "address": "Gia Lâm, Hà Nội",
            "latitude": 21.006,
            "longitude": 105.932,
            "image_url": dish_asset,
        },
    )
    assert bad_create.status_code == 422

    created = _create_restaurant_via_api(client)
    rid = created["id"]

    bad_put = client.put(
        f"/api/v1/admin/restaurants/{rid}",
        json={"image_url": dish_asset},
    )
    assert bad_put.status_code == 422

    # 2. PostgreSQL CHECK constraint ck_restaurants_image_url_not_dish blocks raw SQL write
    with pytest.raises(IntegrityError):
        db_session.execute(
            text("UPDATE restaurants SET image_url = :url WHERE id = :rid"),
            {"url": dish_asset, "rid": rid},
        )
        db_session.commit()
    db_session.rollback()

    # 3. Read serializer RestaurantResponse sanitizes legacy /ptc1/dishes/ URLs to None
    from server.app.schemas.restaurant import RestaurantResponse

    sanitized = RestaurantResponse.model_validate(
        {
            "id": rid,
            "name": "Quán Legacy",
            "address": "Gia Lâm",
            "latitude": 21.006,
            "longitude": 105.932,
            "image_url": dish_asset,
            "is_active": True,
            "created_at": "2026-12-06T00:00:00Z",
        }
    )
    assert sanitized.image_url is None
