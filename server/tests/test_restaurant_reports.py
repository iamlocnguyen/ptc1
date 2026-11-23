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


def _create_sample_restaurant(db_session: Session, name: str = "Quán Test Sai Phạm") -> Restaurant:
    r = Restaurant(
        name=name,
        address="456 Trâu Quỳ, Gia Lâm, Hà Nội",
        latitude=21.0060,
        longitude=105.9360,
        is_active=True,
        closure_reports_count=0,
        is_closure_highlighted=False,
    )
    db_session.add(r)
    db_session.commit()
    db_session.refresh(r)
    return r


def test_submit_all_violation_report_types_and_resolve_keep(client: TestClient, db_session: Session):
    restaurant = _create_sample_restaurant(db_session)
    rest_id = restaurant.id

    cases = [
        ("CLOSED", None, "dev_closed"),
        ("WRONG_INFO", "Sai giờ mở cửa", "dev_wrong"),
        ("food_safety", "Bàn ăn không sạch sẽ", "dev_food"),
        ("PRICE_SCAM", "Tính thêm phụ phí vô lý", "dev_price"),
        ("INAPPROPRIATE", "Hình ảnh không đúng thực tế", "dev_inapp"),
        ("OTHER", "12345", "dev_other"),  # biên min = 5 ký tự
    ]
    for r_type, note, dev in cases:
        res = client.post(
            f"/api/v1/restaurants/{rest_id}/reports",
            json={"report_type": r_type, "note": note, "device_id": dev},
        )
        assert res.status_code == 201, res.text
        data = res.json()
        assert data["success"] is True
        assert data["report_type"] == r_type.upper()

    # Không truyền report_type -> mặc định CLOSED
    res_default = client.post(
        f"/api/v1/restaurants/{rest_id}/reports",
        json={"device_id": "dev_default"},
    )
    assert res_default.status_code == 201
    assert res_default.json()["report_type"] == "CLOSED"

    # Kiểm tra admin lấy danh sách trả đúng report_type
    admin_res = client.get("/api/v1/admin/restaurant-reports")
    assert admin_res.status_code == 200
    group = next(g for g in admin_res.json()["restaurants"] if g["restaurant_id"] == rest_id)
    returned_types = {rp["report_type"] for rp in group["reports"]}
    assert {"CLOSED", "WRONG_INFO", "FOOD_SAFETY", "PRICE_SCAM", "INAPPROPRIATE", "OTHER"} <= returned_types

    # Admin chọn RESOLVE_KEEP -> đóng báo cáo nhưng vẫn giữ quán hoạt động
    keep_res = client.post(
        f"/api/v1/admin/restaurant-reports/{rest_id}/resolve",
        json={"action": "RESOLVE_KEEP"},
    )
    assert keep_res.status_code == 200
    keep_data = keep_res.json()
    assert keep_data["success"] is True
    assert keep_data["is_active"] is True
    assert keep_data["resolved_count"] == 7

    db_session.refresh(restaurant)
    assert restaurant.is_active is True
    assert restaurant.closure_reports_count == 0
    assert restaurant.is_closure_highlighted is False
    reports = db_session.query(RestaurantReport).filter(RestaurantReport.restaurant_id == rest_id).all()
    assert all(rp.status == "APPROVED" for rp in reports)


def test_report_validation_and_error_cases_s1_to_s4(client: TestClient, db_session: Session):
    restaurant = _create_sample_restaurant(db_session, name="Quán Test Validation")
    rest_id = restaurant.id

    def count_reports() -> int:
        return db_session.query(RestaurantReport).filter(RestaurantReport.restaurant_id == rest_id).count()

    assert count_reports() == 0

    # S1: OTHER thiếu note / rỗng / chỉ khoảng trắng -> 422, không ghi DB
    for bad_note in [None, "", "   \t\n "]:
        res = client.post(
            f"/api/v1/restaurants/{rest_id}/reports",
            json={"report_type": "OTHER", "note": bad_note, "device_id": "dev_bad_other"},
        )
        assert res.status_code == 422
        assert count_reports() == 0

    # S2: OTHER có note 4 ký tự (min - 1) -> 422, không ghi DB
    res_short = client.post(
        f"/api/v1/restaurants/{rest_id}/reports",
        json={"report_type": "OTHER", "note": "  abcd  ", "device_id": "dev_short"},
    )
    assert res_short.status_code == 422
    assert count_reports() == 0

    # S1 & S2: report_type sai kiểu hoặc ngoài danh sách -> 422, không ghi DB
    for bad_type in [123, "UNKNOWN_TYPE", "HACK"]:
        res = client.post(
            f"/api/v1/restaurants/{rest_id}/reports",
            json={"report_type": bad_type, "note": "Valid note", "device_id": "dev_bad_type"},
        )
        assert res.status_code == 422
        assert count_reports() == 0

    # S2: note vượt quá 1000 ký tự (max + 1) -> 422
    res_long = client.post(
        f"/api/v1/restaurants/{rest_id}/reports",
        json={"report_type": "WRONG_INFO", "note": "x" * 1001, "device_id": "dev_long"},
    )
    assert res_long.status_code == 422
    assert count_reports() == 0

    # S4: Gửi 1 báo cáo hợp lệ rồi gửi tiếp loại khác từ cùng device_id trong 24h -> 400
    res_ok = client.post(
        f"/api/v1/restaurants/{rest_id}/reports",
        json={"report_type": "WRONG_INFO", "note": "Sai địa chỉ", "device_id": "dev_dup"},
    )
    assert res_ok.status_code == 201
    assert count_reports() == 1

    res_dup = client.post(
        f"/api/v1/restaurants/{rest_id}/reports",
        json={"report_type": "FOOD_SAFETY", "note": "Gửi tiếp loại khác", "device_id": "dev_dup"},
    )
    assert res_dup.status_code == 400
    assert count_reports() == 1

    # S2: Resolve với action không hợp lệ -> 400, report vẫn PENDING
    res_bad_action = client.post(
        f"/api/v1/admin/restaurant-reports/{rest_id}/resolve",
        json={"action": "DELETE_ALL"},
    )
    assert res_bad_action.status_code == 400
    rp = db_session.query(RestaurantReport).filter(RestaurantReport.restaurant_id == rest_id).first()
    assert rp is not None and rp.status == "PENDING"

    # S1/S4: Quán không tồn tại -> 404
    res_404 = client.post(
        "/api/v1/restaurants/99999999/reports",
        json={"report_type": "CLOSED", "device_id": "dev_404"},
    )
    assert res_404.status_code == 404
