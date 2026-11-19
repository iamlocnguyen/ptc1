import pytest
from starlette.testclient import TestClient
from sqlalchemy.orm import Session

from server.app.models.restaurant import Restaurant
from server.app.models.restaurant_report import RestaurantReport
from server.app.services.restaurant_report_service import CLOSURE_REPORT_HIGHLIGHT_THRESHOLD


def test_submit_closure_report_and_highlight_at_10(client: TestClient, db_session: Session):
    # 1. Tạo quán ăn mẫu
    restaurant = Restaurant(
        name="Quán Cơm Bình Dân Test Báo Cáo",
        address="123 Trâu Quỳ, Gia Lâm, Hà Nội",
        latitude=21.0050,
        longitude=105.9350,
        is_active=True,
        closure_reports_count=0,
        is_closure_highlighted=False,
    )
    db_session.add(restaurant)
    db_session.commit()
    db_session.refresh(restaurant)

    rest_id = restaurant.id

    # 2. Gửi 1 báo cáo đầu tiên
    res1 = client.post(
        f"/api/v1/restaurants/{rest_id}/reports",
        json={"report_type": "CLOSED", "note": "Quán đã dọn đi", "device_id": "device_1"},
    )
    assert res1.status_code == 201
    data1 = res1.json()
    assert data1["success"] is True
    assert data1["pending_reports_count"] == 1
    assert data1["is_highlighted"] is False

    # 3. Gửi lại từ cùng 1 thiết bị trong 24h -> Bị chặn chống spam
    res_spam = client.post(
        f"/api/v1/restaurants/{rest_id}/reports",
        json={"report_type": "CLOSED", "note": "Gửi lại lần nữa", "device_id": "device_1"},
    )
    assert res_spam.status_code == 400
    assert "gần đây" in res_spam.json()["detail"]

    # 4. Giả lập nhiều người dùng khác nhau báo cáo đến khi đạt 10 báo cáo
    for i in range(2, 11):
        res_i = client.post(
            f"/api/v1/restaurants/{rest_id}/reports",
            json={"report_type": "CLOSED", "note": f"Báo cáo người thứ {i}", "device_id": f"device_{i}"},
        )
        assert res_i.status_code == 201

    # Kiểm tra quán ăn lúc này đã đạt 10 báo cáo và được HIGHLIGHT
    db_session.refresh(restaurant)
    assert restaurant.closure_reports_count == 10
    assert restaurant.is_closure_highlighted is True

    # 5. Admin gọi API lấy danh sách báo cáo
    res_admin = client.get("/api/v1/admin/restaurant-reports")
    assert res_admin.status_code == 200
    admin_data = res_admin.json()
    assert admin_data["total_flagged_restaurants"] >= 1
    flagged = next((r for r in admin_data["restaurants"] if r["restaurant_id"] == rest_id), None)
    assert flagged is not None
    assert flagged["is_highlighted"] is True
    assert flagged["pending_reports_count"] == 10
    assert len(flagged["reports"]) >= 10

    # 6. Admin kiểm tra stats endpoint
    res_stats = client.get("/api/v1/admin/restaurant-reports/stats")
    assert res_stats.status_code == 200
    stats_data = res_stats.json()
    assert stats_data["pending_reports_count"] >= 10
    assert stats_data["flagged_restaurants_count"] >= 1

    # 7. Admin duyệt APPROVE (Xác nhận đóng cửa -> ẩn quán)
    res_approve = client.post(
        f"/api/v1/admin/restaurant-reports/{rest_id}/resolve",
        json={"action": "APPROVE"},
    )
    assert res_approve.status_code == 200
    approve_data = res_approve.json()
    assert approve_data["success"] is True
    assert approve_data["is_active"] is False

    # Kiểm tra trong DB quán đã bị ẩn và reset đếm
    db_session.refresh(restaurant)
    assert restaurant.is_active is False
    assert restaurant.closure_reports_count == 0
    assert restaurant.is_closure_highlighted is False

    # Các báo cáo trong DB đã chuyển thành APPROVED
    reports = db_session.query(RestaurantReport).filter(RestaurantReport.restaurant_id == rest_id).all()
    assert all(r.status == "APPROVED" for r in reports)

    # 8. Admin xóa lịch sử báo cáo của quán này
    del_resp = client.delete(f"/api/v1/admin/restaurant-reports/{rest_id}/history")
    assert del_resp.status_code == 200
    del_data = del_resp.json()
    assert del_data["success"] is True
    assert del_data["deleted_count"] >= 10

    # Kiểm tra trong DB không còn báo cáo lịch sử nào của quán này
    rem_reports = db_session.query(RestaurantReport).filter(RestaurantReport.restaurant_id == rest_id).all()
    assert len(rem_reports) == 0
