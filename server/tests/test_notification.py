from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from server.app.models.notification import Notification


def test_notification_crud_flow(client: TestClient, db_session: Session):
    """Kiểm tra toàn diện flow Thêm, Xem, Sửa, Lọc và Xóa thông báo chung."""
    # 1. Tạo thông báo mới
    create_payload = {
        "title": "Thông báo khuyến mãi hè",
        "message": "Giảm giá 20% cho tất cả món ăn thanh mát ngày hè.",
        "is_active": True,
    }
    res = client.post("/api/v1/notifications", json=create_payload)
    assert res.status_code == 201, res.text
    data = res.json()
    notif_id = data["id"]
    assert data["title"] == "Thông báo khuyến mãi hè"
    assert data["message"] == "Giảm giá 20% cho tất cả món ăn thanh mát ngày hè."
    assert data["is_active"] is True
    assert "created_at" in data

    # 2. Lấy danh sách thông báo
    list_res = client.get("/api/v1/notifications")
    assert list_res.status_code == 200
    items = list_res.json()
    assert any(n["id"] == notif_id for n in items)

    # 3. Xem chi tiết thông báo
    detail_res = client.get(f"/api/v1/notifications/{notif_id}")
    assert detail_res.status_code == 200
    assert detail_res.json()["title"] == "Thông báo khuyến mãi hè"

    # 4. Cập nhật thông báo
    update_res = client.put(
        f"/api/v1/notifications/{notif_id}",
        json={
            "title": "Thông báo khuyến mãi hè (Đã gia hạn)",
            "message": "Chương trình áp dụng đến hết tuần này.",
            "is_active": False,
        },
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["title"] == "Thông báo khuyến mãi hè (Đã gia hạn)"
    assert updated["is_active"] is False

    # 5. Lọc is_active_only=True sẽ không thấy thông báo vừa tắt
    active_res = client.get("/api/v1/notifications?is_active_only=true")
    assert active_res.status_code == 200
    assert not any(n["id"] == notif_id for n in active_res.json())

    # 6. Xóa thông báo
    del_res = client.delete(f"/api/v1/notifications/{notif_id}")
    assert del_res.status_code == 200
    assert del_res.json()["id"] == notif_id

    # 7. Kiểm tra sau khi xóa -> 404
    get_after_del = client.get(f"/api/v1/notifications/{notif_id}")
    assert get_after_del.status_code == 404


def test_notification_validation(client: TestClient):
    """Kiểm tra validation tiêu đề và nội dung không được để trống."""
    res_empty_title = client.post(
        "/api/v1/notifications",
        json={"title": "   ", "message": "Nội dung"},
    )
    assert res_empty_title.status_code == 422

    res_empty_msg = client.post(
        "/api/v1/notifications",
        json={"title": "Tiêu đề", "message": "   "},
    )
    assert res_empty_msg.status_code == 422
