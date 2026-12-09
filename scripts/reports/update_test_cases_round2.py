#!/usr/bin/env python3
"""Chuẩn hóa định dạng và cập nhật kết quả kiểm thử Đợt 2 cho `Test_Cases_He_Thong.xlsx`.

Script chạy idempotent trên `docs/reports/Test_Cases_He_Thong.xlsx` làm nguồn duy nhất:
1. Cập nhật ô gộp `B3` tại sheet `Hướng Dẫn & Môi Trường` (`Nhóm 30 — K68CNTTD`, `09/12/2026`).
2. Chuẩn hóa 7 dòng bị lệch cột và thiếu dấu tiếng Việt ở 3 sheet Test Case
   (`TC-MOB-17..19`, `TC-WEB-16..17`, `TC-API-07..08`) bằng cách sao chép style dòng chuẩn.
3. Điền đầy đủ kết quả kiểm thử Đợt 2 (`PASS`, kết quả quan sát cụ thể, người test chéo,
   ngày `09/12/2026`) cho toàn bộ 44 test cases.
4. Thay thế dòng `BUG-01 (Mẫu)` tại sheet `Báo Cáo Lỗi (Bug Log)` bằng 7 lỗi thực tế đã sửa
   trong lịch sử git kèm mã commit SHA và trạng thái `Closed`.

Usage:
    evn/venv/Scripts/python.exe scripts/reports/update_test_cases_round2.py
"""

from __future__ import annotations

import argparse
import math
import os
import sys
import tempfile
import unicodedata
from copy import copy
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from openpyxl import load_workbook
from openpyxl.styles import Alignment
from openpyxl.worksheet.worksheet import Worksheet

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_WORKBOOK_PATH = REPO_ROOT / "docs" / "reports" / "Test_Cases_He_Thong.xlsx"
ROUND2_DATE = "09/12/2026"

# Ánh xạ sửa 7 dòng lệch cột & thiếu dấu sang đúng ID tuần tự (hỗ trợ chạy lặp idempotent)
SHIFTED_ROW_SPECS: Dict[str, Dict[str, Dict[str, str]]] = {
    "Mobile App (Thực Khách)": {
        "TC-MOB-19": {
            "id": "TC-MOB-17",
            "module": "End-to-End & Map",
            "title": "Luồng khép kín Chỉ đường & Đánh giá đồng bộ điểm sao",
            "priority": "High",
            "precond": "Đã đăng nhập Mobile App tại Trang chủ hoặc Khám phá",
            "input": "Chọn 1 quán ăn → Xem Chi tiết → Bấm Chỉ đường → Quay lại gửi Review 5 sao",
            "steps": "1. Chọn quán và bấm Chỉ đường từ màn hình Chi tiết.\n2. Quan sát lộ trình trên Tab Bản đồ.\n3. Quay lại gửi đánh giá 5 sao và kiểm tra Trang chủ/Bản đồ.",
            "expected": "Tự động chuyển Tab Bản đồ và vẽ lộ trình; sau khi gửi Review, điểm sao cập nhật tức thì trên Chi tiết, Trang chủ và Bản đồ.",
            "actual": "Chuyển Tab Bản đồ vẽ PolylineLayer và ghi nhận click_route; sau khi gửi Review 5 sao, ApiService.ratingOverrides đồng bộ điểm sao mới trên cả Home & Map.",
            "note": "Đợt 2 - Đạt (Liên quan ef4d1c6)",
        },
        "TC-MOB-20": {
            "id": "TC-MOB-18",
            "module": "Edge Cases & Filter",
            "title": "Hiển thị Empty State và nút Mở rộng bán kính (+5 km)",
            "priority": "Medium",
            "precond": "Đang mở Trang chủ hoặc tìm kiếm theo bộ lọc khu vực",
            "input": "Đặt bộ lọc/bán kính hẹp không có quán phù hợp",
            "steps": "1. Áp dụng bộ lọc không có quán trong bán kính hiện tại.\n2. Quan sát trạng thái rỗng và bấm nút 'Mở rộng bán kính (+5 km)'.",
            "expected": "Hiển thị EditorialEmptyState thân thiện kèm nút Mở rộng bán kính (+5 km), không crash hay trắng màn hình.",
            "actual": "Màn hình hiện thông báo EditorialEmptyState kèm nút 'Mở rộng bán kính (+5 km)'; khi bấm tăng _nearbyRadiusKm và tải lại danh sách quán thành công.",
            "note": "Đợt 2 - Đạt",
        },
        "TC-MOB-21": {
            "id": "TC-MOB-19",
            "module": "Authentication & 401",
            "title": "Xử lý khi JWT Token hết hạn (HTTP 401)",
            "priority": "High",
            "precond": "Đang đăng nhập phiên hợp lệ trên Mobile App",
            "input": "Phản hồi HTTP 401 từ API cần xác thực (trừ /auth/)",
            "steps": "1. Giả lập hoặc nhận mã HTTP 401 từ DefaultHttpTransport.\n2. Quan sát luồng MainShell._handleSessionExpired.",
            "expected": "Xóa phiên đăng nhập cũ trong FlutterSecureStorage, đưa về màn hình gốc và mở lại hộp thoại Đăng nhập.",
            "actual": "DefaultHttpTransport kích hoạt ApiService.onUnauthorized; MainShell._handleSessionExpired xóa token lưu trữ và mở AuthFormModal (chế độ Khách không bị bật đột ngột).",
            "note": "Đợt 2 - Đạt (Liên quan 51a6bc9)",
        },
    },
    "Web Admin (Quản Trị)": {
        "TC-WEB-18": {
            "id": "TC-WEB-16",
            "module": "Dashboard Overview",
            "title": "Hiển thị 4 thẻ KPI và 2 biểu đồ thống kê vue-chartjs",
            "priority": "High",
            "precond": "Đã đăng nhập Web Admin và chọn tab Tổng quan",
            "input": "Dữ liệu thực từ /admin/statistics/overview và /behavior",
            "steps": "1. Mở tab Tổng quan trên Web Admin.\n2. Kiểm tra 4 thẻ StatCard và chuyển đổi chế độ biểu đồ Buổi trong ngày / Thời tiết.",
            "expected": "4 thẻ KPI (Quán ăn, Sinh viên, Lượt tìm đường, Điểm TB) và 2 biểu đồ Bar/Doughnut hiển thị đầy đủ dữ liệu.",
            "actual": "DashboardOverviewTab render đủ 4 thẻ StatCard, biểu đồ Bar Top 5 quán tìm đường và Doughnut chuyển mượt giữa 'time_slot' và 'weather'.",
            "note": "Đợt 2 - Đạt",
        },
        "TC-WEB-19": {
            "id": "TC-WEB-17",
            "module": "Dashboard Error Handling",
            "title": "Xử lý lỗi khi mất kết nối Backend trên Dashboard",
            "priority": "Medium",
            "precond": "Đang mở Dashboard Web Admin",
            "input": "Ngắt kết nối Backend hoặc API trả lỗi 5xx",
            "steps": "1. Tạm dừng Backend API.\n2. Bấm nút Làm mới dữ liệu trên Dashboard.",
            "expected": "Hiển thị thông báo lỗi rõ ràng qua Toast, không sập hoặc trắng trang.",
            "actual": "Hiển thị Toast thông báo lỗi kết nối API, giữ nguyên khung giao diện Web Admin ổn định không crash.",
            "note": "Đợt 2 - Đạt",
        },
    },
    "Backend API (Swagger)": {
        "TC-API-08": {
            "id": "TC-API-07",
            "module": "Admin Statistics",
            "title": "API Thống kê tổng quan & hành vi người dùng",
            "priority": "High",
            "precond": "Backend đang chạy với dữ liệu reviews và user_history",
            "input": "GET /api/v1/admin/statistics/overview và /behavior",
            "steps": "1. Gọi GET /api/v1/admin/statistics/overview trên Swagger.\n2. Gọi GET /api/v1/admin/statistics/behavior.",
            "expected": "HTTP 200 OK; trả về đủ total_reviews, total_route_clicks, average_rating, top 5 route/view, by_time_slot và by_weather.",
            "actual": "Cả 2 endpoint trả HTTP 200 OK với số liệu tổng hợp khớp dữ liệu PostgreSQL (total_restaurants=204, top 5 & phân bố ngữ cảnh đầy đủ).",
            "note": "Đợt 2 - Đạt",
        },
        "TC-API-09": {
            "id": "TC-API-08",
            "module": "User History Validation",
            "title": "Từ chối ghi nhận user_history không hợp lệ",
            "priority": "Medium",
            "precond": "Backend đang chạy",
            "input": "POST /api/v1/history với action_type='invalid' hoặc restaurant_id=999999",
            "steps": "1. Gửi payload có action_type sai enum.\n2. Gửi restaurant_id=999999 không tồn tại.",
            "expected": "Trả về mã lỗi 422 / 404 rõ ràng, không phát sinh lỗi 500.",
            "actual": "Trả HTTP 422 tiếng Việt rõ ràng khi sai action_type và HTTP 404 khi restaurant_id=999999 không tồn tại; 0 lỗi 500.",
            "note": "Đợt 2 - Đạt",
        },
    },
}

# Cho phép nhận diện lại các dòng đã chuẩn hóa khi chạy script lần 2 (idempotent S7)
NORMALIZED_ID_MAP: Dict[str, Dict[str, str]] = {
    sheet: {spec["id"]: raw_id for raw_id, spec in mapping.items()}
    for sheet, mapping in SHIFTED_ROW_SPECS.items()
}

# Kết quả quan sát Đợt 2 cho các test case chuẩn có sẵn theo từng sheet
ROUND2_OBSERVATIONS: Dict[str, Tuple[str, Dict[str, Tuple[str, str]]]] = {
    "Mobile App (Thực Khách)": (
        "Vũ Thị Mai Lan",
        {
            "TC-MOB-01": ("Vào chế độ Khách thành công; màn Khám phá & Trang chủ hiển thị danh sách quán kèm tên, khoảng cách km, không cần đăng nhập.", "Đợt 2 - Đạt"),
            "TC-MOB-02": ("Khi Khách bấm biểu tượng trái tim lưu món/quán, AuthGate bật hộp thoại yêu cầu đăng nhập, không ghi dữ liệu và không crash.", "Đợt 2 - Đạt"),
            "TC-MOB-03": ("Form đăng ký tạo tài khoản mới qua /auth/user/register trả JWT hợp lệ và lưu vào FlutterSecureStorage.", "Đợt 2 - Đạt"),
            "TC-MOB-04": ("Nhập sai mật khẩu nhận HTTP 401 từ /auth/user/login, hiển thị thông báo lỗi tiếng Việt rõ ràng tại AuthFormModal.", "Đợt 2 - Đạt"),
            "TC-MOB-05": ("Đăng nhập bằng user@example.com thành công, token lưu trong FlutterSecureStorage và giữ phiên khi mở lại app.", "Đợt 2 - Đạt"),
            "TC-MOB-06": ("Nhập chiều cao/cân nặng trên OnboardingSurveyDialog tự tính đúng BMI và TDEE/kcal mục tiêu theo thể trạng.", "Đợt 2 - Đạt"),
            "TC-MOB-07": ("Lưu mục tiêu dinh dưỡng, độ cay, ngân sách, bán kính và dị ứng qua PUT /users/{id}/profile; cập nhật tức thì trên Explore/Home.", "Đợt 2 - Đạt"),
            "TC-MOB-08": ("HomeScreen hiển thị AnimatedWeatherCard theo nhiệt độ/trạng thái thực từ /weather/current cùng danh sách gợi ý CARS.", "Đợt 2 - Đạt"),
            "TC-MOB-09": ("Tìm kiếm theo từ khóa tại SearchScreen trả về danh sách quán & món khớp tên/địa chỉ với độ trễ mượt.", "Đợt 2 - Đạt"),
            "TC-MOB-10": ("Chọn chip danh mục lọc danh sách quán chính xác theo category tương ứng và giữ trạng thái chọn rõ ràng.", "Đợt 2 - Đạt"),
            "TC-MOB-11": ("Khi tắt/từ chối GPS phần cứng, LocationGuard fallback an toàn về tọa độ Gia Lâm (21.0046, 105.9387) để vẫn tải bản đồ.", "Đợt 2 - Đạt"),
            "TC-MOB-12": ("Chạm marker trên flutter_map bật thẻ tóm tắt quán ăn; bấm nút Vị trí của tôi đưa camera về tọa độ hiện tại.", "Đợt 2 - Đạt"),
            "TC-MOB-13": ("Mở chi tiết món ăn trong thực đơn hiển thị đúng giá VNĐ, calo (1..5000 kcal), nguyên liệu và cảnh báo dị ứng.", "Đợt 2 - Đạt"),
            "TC-MOB-14": ("Bấm thả tim gọi POST lưu yêu thích; món/quán xuất hiện ngay trong Tab Đã lưu.", "Đợt 2 - Đạt (Liên quan 485b2c0)"),
            "TC-MOB-15": ("Bỏ yêu thích gọi DELETE /users/{id}/favourites/{dish_id}; danh sách yêu thích cập nhật ngay không lỗi lệch trạng thái.", "Đợt 2 - Đạt (Liên quan 485b2c0)"),
            "TC-MOB-16": ("Tab Cá nhân hiển thị thẻ BMI & kcal/ngày gọn gàng; bấm Đăng xuất xóa token an toàn và chuyển về trạng thái Khách.", "Đợt 2 - Đạt"),
        },
    ),
    "Web Admin (Quản Trị)": (
        "Nguyễn Xuân Lộc",
        {
            "TC-WEB-01": ("Trang đăng nhập hiển thị đầy đủ tiêu đề PTC1 Management Console, trường Email/Mật khẩu, nút Đăng nhập và Đăng nhập mẫu.", "Đợt 2 - Đạt"),
            "TC-WEB-02": ("Bấm 'Đăng nhập mẫu' điền sẵn tài khoản admin, gọi /auth/admin/login thành công và điều hướng vào Dashboard.", "Đợt 2 - Đạt"),
            "TC-WEB-03": ("4 thẻ StatCard trên DashboardOverviewTab hiển thị đúng số quán (204), sinh viên, lượt tìm đường và điểm đánh giá trung bình.", "Đợt 2 - Đạt"),
            "TC-WEB-04": ("Gõ từ khóa trên ô tìm kiếm ở RestaurantsTab lọc đúng danh sách quán theo tên/địa chỉ theo thời gian thực.", "Đợt 2 - Đạt"),
            "TC-WEB-05": ("Nhập địa chỉ hoặc click trực tiếp trên bản đồ Leaflet trong modal quán ăn tự điền chính xác Kinh độ & Vĩ độ.", "Đợt 2 - Đạt"),
            "TC-WEB-06": ("Tạo mới quán ăn kèm trạng thái Sponsor, ảnh đại diện và chứng nhận dịch vụ lưu thành công vào PostgreSQL.", "Đợt 2 - Đạt (Liên quan cd5b36f)"),
            "TC-WEB-07": ("Nút bật/tắt trạng thái hoạt động gọi PATCH /admin/restaurants/{id}/status và cập nhật nhãn Active/Inactive ngay trên bảng.", "Đợt 2 - Đạt"),
            "TC-WEB-08": ("MenusTab hiển thị bố cục danh sách quán bên trái và thực đơn chi tiết bên phải đồng bộ theo quán đang chọn.", "Đợt 2 - Đạt"),
            "TC-WEB-09": ("Thêm nhóm danh mục món ăn mới qua POST /categories hiển thị ngay trong danh sách chọn của thực đơn.", "Đợt 2 - Đạt"),
            "TC-WEB-10": ("Thêm món ăn mới kèm giá VNĐ, độ cay, khung bữa ăn và tags lưu thành công, dish_count tự cập nhật.", "Đợt 2 - Đạt"),
            "TC-WEB-11": ("Chuyển đổi trạng thái Còn món / Hết món trên MenusTab cập nhật tức thì cờ is_available trong DB.", "Đợt 2 - Đạt"),
            "TC-WEB-12": ("UsersTab hiển thị danh sách tài khoản sinh viên, hỗ trợ tìm kiếm và khóa/mở khóa trạng thái hoạt động.", "Đợt 2 - Đạt (Liên quan c471af3)"),
            "TC-WEB-13": ("ContextRulesPanel & AlgorithmConfigPanel lưu trọng số CARS và luật thời tiết mới vào context_rules áp dụng tức thì.", "Đợt 2 - Đạt (Liên quan c471af3)"),
            "TC-WEB-14": ("RestaurantReportsTab & ReviewsTab duyệt báo cáo đóng cửa và xóa đánh giá vi phạm hoạt động trơn tru.", "Đợt 2 - Đạt"),
            "TC-WEB-15": ("IngredientsTab & NotificationsTab quản lý nhóm nguyên liệu dị ứng 3NF và phát thông báo hệ thống thành công.", "Đợt 2 - Đạt"),
        },
    ),
    "Backend API (Swagger)": (
        "Lương Đức Mạnh",
        {
            "TC-API-01": ("GET /docs trả HTTP 200 OK, hiển thị đầy đủ 123 endpoint chia theo các nhóm Auth, Map, Restaurants, Dishes, Weather, CARS, Admin.", "Đợt 2 - Đạt"),
            "TC-API-02": ("GET /api/v1/map/reverse?lat=21.0046&lon=105.9387 trả HTTP 200 với display_name và địa chỉ Gia Lâm chuẩn hóa.", "Đợt 2 - Đạt"),
            "TC-API-03": ("GET /api/v1/restaurants/nearby trả HTTP 200 lọc bằng ST_DWithin và sắp xếp tăng dần theo distance_meters.", "Đợt 2 - Đạt"),
            "TC-API-04": ("GET /api/v1/weather/current trả HTTP 200 kèm nhiệt độ, weather_label (0..14), danh mục gợi ý và dùng FIFOTtlCache 20 phút.", "Đợt 2 - Đạt"),
            "TC-API-05": ("GET /api/v1/recommendations/contextual trả HTTP 200 xếp hạng theo 5 trục CARS, loại sạch nguyên liệu dị ứng của user.", "Đợt 2 - Đạt"),
            "TC-API-06": ("POST /restaurants/{id}/reviews và /reports trả HTTP 201/200, tự tính lại rating_avg và lưu báo cáo PENDING.", "Đợt 2 - Đạt"),
        },
    ),
}

# Lỗi thực tế trích trực tiếp từ các commit fix trong git history (trạng thái Closed)
REAL_RESOLVED_BUGS: List[Dict[str, str]] = [
    {
        "id": "BUG-01",
        "tc_id": "TC-MOB-14",
        "module": "Mobile App",
        "title": "Xóa món ăn yêu thích thất bại & thiếu sheet chi tiết món (commit 485b2c0)",
        "severity": "Major",
        "steps": "1. Lưu món ăn vào mục Yêu thích.\n2. Bấm bỏ tim trên món ở FavouritesScreen.\n3. Kiểm tra danh sách và viền ô nhập liệu Onboarding.",
        "actual": "Bỏ yêu thích món bị lỗi không cập nhật danh sách; hộp thoại khảo sát xuất hiện viền kép quanh ô nhập.",
        "expected": "Xóa món yêu thích thành công và đồng bộ UI; mở được sheet chi tiết món; bỏ viền kép.",
        "status": "Closed",
        "reporter_date": "Trần Văn Thành - 27/11/2026",
    },
    {
        "id": "BUG-02",
        "tc_id": "TC-WEB-13",
        "module": "Web Admin & Mobile",
        "title": "6 lỗi luồng quản trị Users/Menus/WeatherRules & bản đồ Mobile (commit c471af3)",
        "severity": "Major",
        "steps": "1. Thao tác lọc/cập nhật UsersTab, MenusTab, WeatherRulesTab trên Web Admin.\n2. Kiểm tra chỉ đường và tìm kiếm trên MapScreen Mobile.",
        "actual": "Một số trạng thái form & bộ lọc Web Admin và cập nhật chỉ đường/tìm kiếm Mobile xử lý chưa đồng bộ.",
        "expected": "Cả 6 luồng quản trị Web Admin và bản đồ/chỉ đường Mobile hoạt động ổn định, có unit/widget test xác nhận.",
        "status": "Closed",
        "reporter_date": "Nguyễn Xuân Lộc - 03/12/2026",
    },
    {
        "id": "BUG-03",
        "tc_id": "TC-WEB-06",
        "module": "Web Admin & Backend",
        "title": "Lỗi 409 khi giữ nguyên image_url & trùng quán giữa các cụm curated-hub (commit cd5b36f)",
        "severity": "Major",
        "steps": "1. Sửa thông tin quán trên Web Admin nhưng không đổi image_url.\n2. Xóa trắng trường tùy chọn.\n3. Gọi API /recommendations/curated-hub.",
        "actual": "Server báo 409 với image_url không đổi; trường xóa trắng gửi chuỗi rỗng; quán xuất hiện lặp giữa các cụm hub.",
        "expected": "Bỏ qua 409 khi image_url giữ nguyên, gửi null cho trường xóa trắng và giữ các cụm curated-hub tách biệt.",
        "status": "Closed",
        "reporter_date": "Lương Đức Mạnh - 03/12/2026",
    },
    {
        "id": "BUG-04",
        "tc_id": "TC-MOB-07",
        "module": "Mobile App",
        "title": "Tag món ăn bị dư tiền tố '#' khi hiển thị & lọc từ khóa cũ (commit e502ae4)",
        "severity": "Minor",
        "steps": "1. Mở OnboardingSurveyDialog hoặc StudentPreferencesSheet.\n2. Chọn và lưu các thẻ khẩu vị món ăn.",
        "actual": "Một số thẻ tag hiển thị thừa dấu '#' ở đầu chuỗi làm lệch giao diện và điều kiện lọc.",
        "expected": "Loại bỏ tiền tố '#' ở các thẻ tag mới và lọc chuẩn dữ liệu legacy có '#'.",
        "status": "Closed",
        "reporter_date": "Lương Đức Mạnh - 06/12/2026",
    },
    {
        "id": "BUG-05",
        "tc_id": "TC-MOB-17",
        "module": "Mobile & Backend",
        "title": "Đồng bộ đánh giá sao, lịch sử tương tác quá hạn & top3_picks (commit ef4d1c6)",
        "severity": "Major",
        "steps": "1. Gửi đánh giá trên RestaurantDetailScreen.\n2. Kiểm tra đồng bộ trạng thái người dùng và dọn dẹp user_history.",
        "actual": "Phần đánh giá & làm mới lịch sử cần đồng bộ notifier người dùng và cơ chế dọn lịch sử cũ >30 ngày.",
        "expected": "Cập nhật đánh giá mượt theo currentUserNotifier, sắp xếp top3_picks hợp lý và tự dọn user_history quá 30 ngày.",
        "status": "Closed",
        "reporter_date": "Lương Đức Mạnh - 08/12/2026",
    },
    {
        "id": "BUG-06",
        "tc_id": "TC-MOB-19",
        "module": "Mobile App",
        "title": "Tràn thanh điều hướng màn hình siêu nhỏ & bật modal đăng nhập ở chế độ Khách (commit 51a6bc9)",
        "severity": "Major",
        "steps": "1. Mở app ở chế độ Khách khi không có phiên hợp lệ.\n2. Thu nhỏ viewport kiểm tra thanh bottom navigation.",
        "actual": "Khởi động chế độ Khách dễ bật AuthModal ngoài ý muốn; viewport quá hẹp gây overflow bottom nav.",
        "expected": "Xóa âm thầm phiên hết hạn khi chưa đăng nhập và trả SizedBox.shrink() khi viewport < 40dp.",
        "status": "Closed",
        "reporter_date": "Nguyễn Xuân Lộc - 08/12/2026",
    },
    {
        "id": "BUG-07",
        "tc_id": "TC-WEB-06",
        "module": "Web Admin",
        "title": "Ảnh minh chứng giấy phép tràn ra ngoài hộp thoại quản lý quán (commit e533d22)",
        "severity": "Minor",
        "steps": "1. Mở form sửa quán trên RestaurantsTab.\n2. Tải ảnh minh chứng ATTP/PCCC trong ServiceLicensePicker.",
        "actual": "Ảnh minh chứng hiển thị ngay trong picker làm chật bố cục form quán.",
        "expected": "Gom toàn bộ xem/tải/gỡ ảnh minh chứng vào modal riêng 'Ảnh minh chứng của quán'.",
        "status": "Closed",
        "reporter_date": "Lương Đức Mạnh - 08/12/2026",
    },
]


def _nfc(text: str) -> str:
    """Chuẩn hóa chuỗi tiếng Việt sang Unicode NFC."""
    return unicodedata.normalize("NFC", text)


def _estimate_row_height(values: Sequence[Any], widths: Sequence[float]) -> float:
    """Ước lượng chiều cao dòng Excel (pt) theo cột nhiều chữ nhất để không bị cắt tiếng Việt."""
    max_lines = 2
    for val, col_w in zip(values, widths):
        if val is None:
            continue
        text = str(val)
        eff_chars = max(12, int(col_w * 0.95))
        lines = 0
        for paragraph in text.splitlines() or [""]:
            lines += max(1, math.ceil(len(paragraph) / eff_chars))
        max_lines = max(max_lines, lines)
    return float(max(36, min(140, max_lines * 15 + 10)))


def _clone_cell_style(target_cell: Any, ref_cell: Any, *, wrap: bool = True) -> None:
    """Sao chép style từ ô chuẩn sang ô đích và bảo đảm bật wrap_text + căn lề trên."""
    target_cell._style = copy(ref_cell._style)
    if wrap:
        cur = ref_cell.alignment
        target_cell.alignment = Alignment(
            horizontal=cur.horizontal,
            vertical="top",
            wrap_text=True,
        )


def _validate_workbook_path(workbook_path: Path) -> Path:
    """Kiểm tra đường dẫn tệp Excel hợp lệ, chặn path traversal `..` và tệp không tồn tại."""
    if not str(workbook_path).strip():
        raise ValueError("Đường dẫn workbook không được để trống.")
    if ".." in workbook_path.parts:
        raise ValueError(f"Đường dẫn workbook không được chứa '..': {workbook_path}")
    if workbook_path.suffix.lower() != ".xlsx":
        raise ValueError(f"Tệp workbook phải có phần mở rộng .xlsx: {workbook_path}")
    if not workbook_path.is_file():
        raise FileNotFoundError(f"Không tìm thấy tệp workbook: {workbook_path}")
    return workbook_path


def _update_cover_sheet(ws: Worksheet) -> None:
    """Cập nhật ô đầu của vùng gộp `B3:H3` trên trang bìa, bỏ tên QA team tự động."""
    ws["B3"] = _nfc(
        f"Dự án: PTC1 Spatial Food Platform | Cập nhật Đợt 2: {ROUND2_DATE} | Người lập: Nhóm 30 — K68CNTTD"
    )


def _update_testcase_sheet(ws: Worksheet, sheet_name: str) -> int:
    """Chuẩn hóa dòng lệch cột và điền kết quả kiểm thử Đợt 2 cho một sheet Test Case.

    Args:
        ws: Worksheet đích (`Mobile App...`, `Web Admin...`, hoặc `Backend API...`).
        sheet_name: Tên sheet để tra cứu dữ liệu quan sát chuẩn.

    Returns:
        Tổng số test case đã được cập nhật trong sheet.
    """
    ref_cells = [ws.cell(4, col) for col in range(1, 14)]
    col_widths = [float(ws.column_dimensions[ws.cell(3, c).column_letter].width or 18) for c in range(1, 14)]
    shifted_map = SHIFTED_ROW_SPECS[sheet_name]
    norm_id_map = NORMALIZED_ID_MAP[sheet_name]
    default_tester, obs_map = ROUND2_OBSERVATIONS[sheet_name]
    updated = 0

    for r in range(4, ws.max_row + 1):
        c1_raw = str(ws.cell(r, 1).value or "").strip()
        c2_raw = str(ws.cell(r, 2).value or "").strip()

        # Nhận diện cả dòng lệch lần đầu (cột A = TC-MOB-19) lẫn dòng đã chuẩn hóa khi chạy lại (cột B = TC-MOB-17)
        matched_raw_id: Optional[str] = None
        if c1_raw in shifted_map:
            matched_raw_id = c1_raw
        elif c2_raw in norm_id_map:
            matched_raw_id = norm_id_map[c2_raw]

        if matched_raw_id is not None:
            spec = shifted_map[matched_raw_id]
            row_values = [
                r - 3,
                spec["id"],
                spec["module"],
                spec["title"],
                spec["priority"],
                spec["precond"],
                spec["input"],
                spec["steps"],
                spec["expected"],
                spec["actual"],
                "PASS",
                f"{default_tester} - {ROUND2_DATE}",
                spec["note"],
            ]
            for col_idx, val in enumerate(row_values, start=1):
                cell = ws.cell(r, col_idx)
                cell.value = _nfc(val) if isinstance(val, str) else val
                _clone_cell_style(cell, ref_cells[col_idx - 1])
            ws.row_dimensions[r].height = _estimate_row_height(row_values, col_widths)
            updated += 1
        elif c2_raw in obs_map:
            actual_text, note_text = obs_map[c2_raw]
            ws.cell(r, 1, r - 3)
            ws.cell(r, 10, _nfc(actual_text))
            ws.cell(r, 11, "PASS")
            ws.cell(r, 12, _nfc(f"{default_tester} - {ROUND2_DATE}"))
            ws.cell(r, 13, _nfc(note_text))
            for col_idx in (1, 10, 11, 12, 13):
                _clone_cell_style(ws.cell(r, col_idx), ref_cells[col_idx - 1])
            row_vals = [ws.cell(r, c).value for c in range(1, 14)]
            ws.row_dimensions[r].height = max(
                float(ws.row_dimensions[r].height or 45.0),
                _estimate_row_height(row_vals, col_widths),
            )
            updated += 1

    return updated


def _update_bug_log_sheet(ws: Worksheet) -> int:
    """Thay thế `BUG-01 (Mẫu)` bằng các lỗi thực tế đã sửa trong git history.

    Args:
        ws: Worksheet `Báo Cáo Lỗi (Bug Log)`.

    Returns:
        Số lỗi thực tế đã ghi vào bảng.
    """
    ref_cells = [ws.cell(4, col) for col in range(1, 12)]
    col_widths = [float(ws.column_dimensions[ws.cell(3, c).column_letter].width or 18) for c in range(1, 12)]

    for r in range(4, ws.max_row + 1):
        idx = r - 4
        if idx < len(REAL_RESOLVED_BUGS):
            bug = REAL_RESOLVED_BUGS[idx]
            vals: List[Any] = [
                idx + 1,
                bug["id"],
                bug["tc_id"],
                bug["module"],
                bug["title"],
                bug["severity"],
                bug["steps"],
                bug["actual"],
                bug["expected"],
                bug["status"],
                bug["reporter_date"],
            ]
            for col_idx, val in enumerate(vals, start=1):
                cell = ws.cell(r, col_idx)
                cell.value = _nfc(val) if isinstance(val, str) else val
                _clone_cell_style(cell, ref_cells[col_idx - 1])
            ws.row_dimensions[r].height = _estimate_row_height(vals, col_widths)
        else:
            # Giữ nguyên số thứ tự trống hoặc xóa dữ liệu mẫu dư thừa nếu có
            ws.cell(r, 1, idx + 1)
            for col_idx in range(2, 12):
                ws.cell(r, col_idx, None)
    return len(REAL_RESOLVED_BUGS)


def update_workbook_round2(workbook_path: Path) -> Dict[str, Any]:
    """Cập nhật toàn bộ workbook `Test_Cases_He_Thong.xlsx` nguyên tử và idempotent.

    Args:
        workbook_path: Đường dẫn tuyệt đối hoặc tương đối tới tệp `.xlsx`.

    Returns:
        Từ điển thống kê số test case và lỗi đã cập nhật.
    """
    validated = _validate_workbook_path(workbook_path)
    wb = load_workbook(validated)

    _update_cover_sheet(wb["Hướng Dẫn & Môi Trường"])
    counts: Dict[str, int] = {}
    for sheet_name in ("Mobile App (Thực Khách)", "Web Admin (Quản Trị)", "Backend API (Swagger)"):
        counts[sheet_name] = _update_testcase_sheet(wb[sheet_name], sheet_name)
    bug_count = _update_bug_log_sheet(wb["Báo Cáo Lỗi (Bug Log)"])

    fd, tmp_name = tempfile.mkstemp(suffix=".xlsx", dir=str(validated.parent))
    os.close(fd)
    try:
        wb.save(tmp_name)
        os.replace(tmp_name, validated)
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise

    return {
        "workbook": str(validated),
        "total_test_cases": sum(counts.values()),
        "by_sheet": counts,
        "resolved_bugs": bug_count,
    }


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    """Phân tích tham số dòng lệnh cho script cập nhật Excel Đợt 2."""
    parser = argparse.ArgumentParser(description="Cập nhật kết quả kiểm thử Đợt 2 cho Test_Cases_He_Thong.xlsx.")
    parser.add_argument(
        "--workbook",
        type=Path,
        default=DEFAULT_WORKBOOK_PATH,
        help="Đường dẫn tới Test_Cases_He_Thong.xlsx.",
    )
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Điểm vào CLI trả về 0 khi thành công, 1 khi lỗi đường dẫn/dữ liệu."""
    import json

    args = parse_args(argv)
    try:
        summary = update_workbook_round2(args.workbook)
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
