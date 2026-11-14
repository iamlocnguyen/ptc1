import io
from PIL import Image
import pytest
from fastapi.testclient import TestClient
from server.app.main import app

client = TestClient(app)


def test_upload_image_invalid_extension():
    """Kiểm tra upload file không phải định dạng ảnh bị từ chối với mã 400."""
    fake_file = io.BytesIO(b"hello text content")
    response = client.post(
        "/api/v1/admin/upload-image",
        files={"file": ("test.txt", fake_file, "text/plain")},
    )
    assert response.status_code == 400
    assert "không được hỗ trợ" in response.json()["detail"]


def test_upload_image_empty_file():
    """Kiểm tra upload file rỗng bị từ chối với mã 400."""
    empty_file = io.BytesIO(b"")
    response = client.post(
        "/api/v1/admin/upload-image",
        files={"file": ("empty.png", empty_file, "image/png")},
    )
    assert response.status_code == 400
    assert "rỗng" in response.json()["detail"]


def test_upload_image_admin_success():
    """Kiểm tra upload ảnh hợp lệ qua endpoint admin trả về link ảnh thành công."""
    img = Image.new("RGB", (60, 60), color="green")
    buf = io.BytesIO()
    img.save(buf, format="JPEG")
    jpeg_bytes = buf.getvalue()

    response = client.post(
        "/api/v1/admin/upload-image",
        files={"file": ("sample_green.jpg", jpeg_bytes, "image/jpeg")},
    )
    assert response.status_code == 200
    data = response.json()
    assert "url" in data
    assert data["url"].startswith("http")
    assert data["filename"] == "sample_green.jpg"
    assert data["size"] == len(jpeg_bytes)
    assert data["storage"] in ("cloudinary", "local")


def test_upload_image_dishes_success():
    """Kiểm tra upload ảnh hợp lệ qua endpoint dishes trả về link ảnh thành công."""
    img = Image.new("RGB", (60, 60), color="blue")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    png_bytes = buf.getvalue()

    response = client.post(
        "/api/v1/dishes/upload-image",
        files={"file": ("sample_blue.png", png_bytes, "image/png")},
    )
    assert response.status_code == 200
    data = response.json()
    assert "url" in data
    assert data["url"].startswith("http")
    assert data["filename"] == "sample_blue.png"
    assert data["storage"] in ("cloudinary", "local")
