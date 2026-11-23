import io
import os
import uuid
import pytest
from PIL import Image
from sqlalchemy.orm import Session
from fastapi.testclient import TestClient

from server.app.core.config import settings
from server.app.core.url_validation import validate_avatar_url
from server.app.models.user import User
from server.app.services.image_upload_service import ImageUploadService
from server.app.services.user_profile_service import UserProfileService


def _make_image_bytes(fmt: str = "PNG", size: tuple[int, int] = (800, 600), color=(15, 118, 110)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", size, color=color)
    img.save(buf, format=fmt)
    return buf.getvalue()


def _create_user_via_api(client: TestClient, password: str = "Secret123") -> dict:
    email = f"avatar_{uuid.uuid4().hex[:8]}@example.com"
    res = client.post(
        "/api/v1/auth/user/register",
        json={
            "email": email,
            "password": password,
            "confirm_password": password,
            "full_name": "Nguyễn Văn Avatar",
            "phone": "0912345678",
        },
    )
    assert res.status_code == 201, res.text
    return res.json()


# ============================================================================
# 1. UNIT TESTS — validate_avatar_url (Happy, Edge, S1, S2)
# ============================================================================
def test_validate_avatar_url_valid_and_boundaries():
    assert validate_avatar_url(None) is None
    assert validate_avatar_url("") is None
    assert validate_avatar_url("   \t\n  ") is None
    assert validate_avatar_url("  https://res.cloudinary.com/demo/avatar.webp  ") == (
        "https://res.cloudinary.com/demo/avatar.webp"
    )
    assert validate_avatar_url("http://localhost:8001/uploads/avatars/u1.webp") == (
        "http://localhost:8001/uploads/avatars/u1.webp"
    )
    # Exact boundary: 1000 chars
    prefix = "https://cdn.example.com/"
    exact_1000 = prefix + ("a" * (1000 - len(prefix)))
    assert len(exact_1000) == 1000
    assert validate_avatar_url(exact_1000) == exact_1000


@pytest.mark.parametrize(
    "bad_value",
    [
        12345,  # S1: wrong type
        ["https://a.com/a.png"],  # S1: list
        {"url": "https://a.com/a.png"},  # S1: dict
        "javascript:alert(1)",  # S2: XSS scheme
        "JaVaScRiPt:alert(1)",  # S2: mixed-case XSS
        "data:image/png;base64,iVBORw0KGgo=",  # S2: data URI
        "file:///etc/passwd",  # S2: file scheme
        "ftp://example.com/a.png",  # S2: ftp scheme
        "https://good.com@evil.com/a.png",  # S2: embedded userinfo
        "https://",  # S2: missing hostname
        "https://example.com/a b.png",  # S2: internal whitespace
        "https://example.com/a\r\nb.png",  # S2: CRLF injection
        "https://example.com/a\tb.png",  # S2: tab char
        "https://example.com\\a.png",  # S2: backslash
        "https://cdn.example.com/" + ("a" * 977),  # S2: 1001 chars (> max 1000)
    ],
)
def test_validate_avatar_url_rejects_invalid_values(bad_value):
    with pytest.raises(ValueError):
        validate_avatar_url(bad_value)  # type: ignore[arg-type]


# ============================================================================
# 2. INTEGRATION TESTS — Auth, Profile PUT/GET, Admin Users (Happy + S1/S2/S7)
# ============================================================================
def test_register_login_profile_admin_include_avatar_url(client: TestClient, db_session: Session):
    user_data = _create_user_via_api(client)
    user_id = user_data["id"]
    assert "avatar_url" in user_data
    assert user_data["avatar_url"] is None

    # Set avatar via PUT /profile
    new_url = "https://res.cloudinary.com/demo/image/upload/v1/ptc1/avatars/u1.webp"
    put_res = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={"avatar_url": new_url},
    )
    assert put_res.status_code == 200, put_res.text
    assert put_res.json()["avatar_url"] == new_url

    # PUT /profile WITHOUT avatar_url key must NOT overwrite existing avatar_url (S7)
    put_other = client.put(
        f"/api/v1/users/{user_id}/profile",
        json={"height_cm": 170.0, "weight_kg": 62.0},
    )
    assert put_other.status_code == 200
    assert put_other.json()["avatar_url"] == new_url
    assert put_other.json()["height_cm"] == 170.0

    # GET /profile returns updated avatar_url
    get_res = client.get(f"/api/v1/users/{user_id}/profile")
    assert get_res.status_code == 200
    assert get_res.json()["avatar_url"] == new_url

    # POST /login returns avatar_url in data
    login_res = client.post(
        "/api/v1/auth/user/login",
        json={"email": user_data["email"], "password": "Secret123"},
    )
    assert login_res.status_code == 200
    assert login_res.json()["data"]["avatar_url"] == new_url

    # GET /admin/users includes avatar_url
    admin_res = client.get("/api/v1/admin/users?limit=1000")
    assert admin_res.status_code == 200
    matched = [u for u in admin_res.json() if u["id"] == user_id]
    assert len(matched) == 1
    assert matched[0]["avatar_url"] == new_url

    # Clear avatar via null and via empty string ""
    clear_res = client.put(f"/api/v1/users/{user_id}/profile", json={"avatar_url": None})
    assert clear_res.status_code == 200
    assert clear_res.json()["avatar_url"] is None

    client.put(f"/api/v1/users/{user_id}/profile", json={"avatar_url": new_url})
    clear_empty = client.put(f"/api/v1/users/{user_id}/profile", json={"avatar_url": "   "})
    assert clear_empty.status_code == 200
    assert clear_empty.json()["avatar_url"] is None


def test_put_profile_invalid_avatar_url_has_no_side_effects(client: TestClient, db_session: Session):
    user_data = _create_user_via_api(client)
    user_id = user_data["id"]
    valid_url = "https://cdn.example.com/original.webp"
    assert client.put(f"/api/v1/users/{user_id}/profile", json={"avatar_url": valid_url}).status_code == 200

    for bad_payload in [
        {"avatar_url": "javascript:alert(1)"},
        {"avatar_url": "file:///etc/passwd"},
        {"avatar_url": "https://cdn.example.com/" + ("x" * 980)},
        {"avatar_url": 99999},
    ]:
        res = client.put(f"/api/v1/users/{user_id}/profile", json=bad_payload)
        assert res.status_code == 422, f"Expected 422 for {bad_payload}, got {res.status_code}"

    # Verify DB was NOT modified
    db_session.expire_all()
    user_row = db_session.get(User, user_id)
    assert user_row is not None
    assert user_row.avatar_url == valid_url


def test_put_profile_nonexistent_user_returns_404(client: TestClient):
    res = client.put("/api/v1/users/999999/profile", json={"avatar_url": "https://cdn.example.com/a.webp"})
    assert res.status_code == 404


# ============================================================================
# 3. UPLOAD AVATAR ENDPOINT TESTS — POST /api/v1/users/{user_id}/avatar
# ============================================================================
def test_upload_avatar_happy_path_resizes_to_webp_and_saves_db(
    client: TestClient, db_session: Session, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", None)
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)

    user_data = _create_user_via_api(client)
    user_id = user_data["id"]

    raw_png = _make_image_bytes(fmt="PNG", size=(900, 600))
    res = client.post(
        f"/api/v1/users/{user_id}/avatar",
        files={"file": ("../../evil_path/photo.png", raw_png, "image/png")},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    avatar_url = body["avatar_url"]
    assert avatar_url is not None
    assert "/uploads/avatars/" in avatar_url
    assert avatar_url.endswith(".webp")
    assert "evil_path" not in avatar_url

    # Verify saved file is inside tmp_path/avatars, valid WebP, resized <= 512x512
    saved_filename = avatar_url.rsplit("/", 1)[-1]
    saved_path = tmp_path / "avatars" / saved_filename
    assert saved_path.exists()
    with Image.open(saved_path) as saved_img:
        assert saved_img.format == "WEBP"
        assert saved_img.width <= 512
        assert saved_img.height <= 512

    # Verify DB persisted
    db_session.expire_all()
    user_row = db_session.get(User, user_id)
    assert user_row is not None
    assert user_row.avatar_url == avatar_url


def test_upload_avatar_nonexistent_user_fails_fast_404(client: TestClient, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", None)
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)

    raw_png = _make_image_bytes()
    res = client.post(
        "/api/v1/users/999999/avatar",
        files={"file": ("avatar.png", raw_png, "image/png")},
    )
    assert res.status_code == 404
    assert not (tmp_path / "avatars").exists()


def test_upload_avatar_missing_file_returns_422(client: TestClient):
    user_data = _create_user_via_api(client)
    res = client.post(f"/api/v1/users/{user_data['id']}/avatar")
    assert res.status_code == 422


@pytest.mark.parametrize(
    "filename,content,mime",
    [
        ("empty.png", b"", "image/png"),  # S2: 0 bytes
        ("xss.svg", b'<svg onload="alert(1)"></svg>', "image/svg+xml"),  # S2/XSS: SVG blocked
        ("anim.gif", _make_image_bytes(fmt="GIF", size=(100, 100)), "image/gif"),  # S2: GIF blocked
        ("fake.jpg", b"<html><script>alert(1)</script></html>", "image/jpeg"),  # S2: spoofed ext
        ("doc.txt", b"hello world", "text/plain"),  # S2: non-image
    ],
)
def test_upload_avatar_rejects_invalid_files_without_side_effects(
    client: TestClient, db_session: Session, tmp_path, monkeypatch, filename, content, mime
):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", None)
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)

    user_data = _create_user_via_api(client)
    user_id = user_data["id"]

    res = client.post(
        f"/api/v1/users/{user_id}/avatar",
        files={"file": (filename, content, mime)},
    )
    assert res.status_code == 400, f"Expected 400 for {filename}, got {res.status_code}: {res.text}"

    # No DB change, no file created
    db_session.expire_all()
    assert db_session.get(User, user_id).avatar_url is None
    avatar_dir = tmp_path / "avatars"
    assert not avatar_dir.exists() or len(list(avatar_dir.iterdir())) == 0


def test_upload_avatar_rejects_oversized_file(client: TestClient, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", None)
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)
    # Hạ tạm trần size trong test xuống 1KB để kiểm thử nhanh không tốn 10MB RAM
    monkeypatch.setattr("server.app.services.image_upload_service.MAX_FILE_SIZE", 1024)

    user_data = _create_user_via_api(client)
    big_bytes = b"\x89PNG\r\n\x1a\n" + (b"0" * 2048)
    res = client.post(
        f"/api/v1/users/{user_data['id']}/avatar",
        files={"file": ("big.png", big_bytes, "image/png")},
    )
    assert res.status_code == 400


def test_upload_avatar_cleans_up_file_when_db_commit_fails(
    client: TestClient, tmp_path, monkeypatch
):
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    monkeypatch.setattr(settings, "CLOUDINARY_CLOUD_NAME", None)
    monkeypatch.delenv("CLOUDINARY_CLOUD_NAME", raising=False)

    user_data = _create_user_via_api(client)
    user_id = user_data["id"]

    def _boom(*args, **kwargs):
        raise RuntimeError("Simulated DB failure")

    monkeypatch.setattr(UserProfileService, "set_avatar_url", staticmethod(_boom))

    raw_png = _make_image_bytes()
    with pytest.raises(RuntimeError, match="Simulated DB failure"):
        client.post(
            f"/api/v1/users/{user_id}/avatar",
            files={"file": ("ok.png", raw_png, "image/png")},
        )

    # Compensation must have removed the uploaded local file
    avatar_dir = tmp_path / "avatars"
    assert not avatar_dir.exists() or len(list(avatar_dir.iterdir())) == 0
