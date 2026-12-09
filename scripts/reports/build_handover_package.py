#!/usr/bin/env python3
"""Tự động hoàn thiện và đóng gói Bộ Hồ sơ Bàn giao & Bảo vệ Đồ án PTC1 (`REQ-142`).

Script thực hiện các bước idempotent (chạy lặp lại không nhân đôi nội dung):
1. Cập nhật `Câu hỏi.docx` (giữ nguyên 4 nhóm / 15 câu hỏi gốc, bổ sung câu trả lời
   chuẩn bám sát 100% mã nguồn và số liệu thực nghiệm `DEC-014`).
2. Cập nhật `Thuyết trình.docx` (giữ nguyên bảng phân công 5 thành viên / 8 phút,
   bổ sung kịch bản lời thoại chi tiết khớp 12 slide `PTC1_Presentation.pptx`).
3. Sinh `PTC1_API_Contract.postman_collection.json` trực tiếp từ `server.app.main:app.openapi()`.
4. Hợp nhất `init_and_seed.sql` từ `scripts/data/sql/database_dump.sql` và
   `scripts/data/sql/context_rules_and_dish_tags.sql`.
5. Xuất `PTC1_Presentation.pdf` từ `docs/academic/PTC1_Presentation.pptx` qua
   Microsoft PowerPoint COM (đường dẫn tuyệt đối + `.ps1` UTF-8 có BOM + dọn tiến trình).
6. Gom toàn bộ tệp bàn giao vào `<drive_dir>/Handover/`.

Usage:
    evn/venv/Scripts/python.exe scripts/reports/build_handover_package.py
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_DRIVE_DIR = REPO_ROOT / "drive" / "Nhóm 30 - Food Map App"
DEFAULT_PPTX_PATH = REPO_ROOT / "docs" / "academic" / "PTC1_Presentation.pptx"
DEFAULT_PDF_PATH = REPO_ROOT / "docs" / "academic" / "PTC1_Presentation.pdf"
DEFAULT_TEST_CASES_PATH = REPO_ROOT / "docs" / "reports" / "Test_Cases_He_Thong.xlsx"
DEFAULT_DEMO_VIDEO_PATH = REPO_ROOT / "docs" / "media" / "ptc1_product_demo_3d.mp4"
DEFAULT_DB_DUMP_SQL = REPO_ROOT / "scripts" / "data" / "sql" / "database_dump.sql"
DEFAULT_CONTEXT_RULES_SQL = REPO_ROOT / "scripts" / "data" / "sql" / "context_rules_and_dish_tags.sql"
DEFAULT_APK_PATH = REPO_ROOT / "mobile" / "build" / "app" / "outputs" / "flutter-apk" / "app-release.apk"

# Bảng màu chữ chuyên nghiệp dùng cho file Word bảo vệ
COLOR_TITLE = RGBColor(0x1E, 0x29, 0x3B)
COLOR_SECTION = RGBColor(0xB4, 0x53, 0x09)
COLOR_QUESTION = RGBColor(0x0F, 0x17, 0x2A)
COLOR_BODY = RGBColor(0x33, 0x41, 0x55)
COLOR_MUTED = RGBColor(0x64, 0x74, 0x8B)
COLOR_ACCENT = RGBColor(0x03, 0x69, 0xA1)

# Danh sách 5 thành viên chính thức Nhóm 30 (K68CNTTD) dùng cho kịch bản thuyết trình
TEAM_MEMBERS: Dict[str, str] = {
    "TV1": "Nguyễn Xuân Lộc",
    "TV2": "Lương Đức Mạnh",
    "TV3": "Lại Hoàng Thành",
    "TV4": "Trần Văn Thành",
    "TV5": "Vũ Thị Mai Lan",
}


def render_speech(template: str) -> str:
    """Điền tên thật 5 thành viên vào mẫu lời thoại và kiểm tra không sót placeholder.

    Args:
        template: Chuỗi lời thoại chứa placeholder `{TV1}`..`{TV5}`.

    Returns:
        Chuỗi lời thoại đã chuẩn hóa Unicode NFC.

    Raises:
        ValueError: Nếu sau khi render vẫn còn placeholder `[Tên TV` hoặc dấu `{`.
    """
    rendered = unicodedata.normalize("NFC", template.format(**TEAM_MEMBERS))
    if "[Tên TV" in rendered or "{" in rendered:
        raise ValueError("Phát hiện placeholder chưa được điền trong kịch bản thuyết trình.")
    return rendered


def _validate_clean_handover_text(text: str, source_name: str) -> None:
    """Kiểm tra tài liệu sinh ra không còn chữ giữ chỗ `[Tên TV` hoặc `OpenRouteService`/`ORS`.

    Args:
        text: Toàn bộ nội dung văn bản cần rà soát.
        source_name: Tên tài liệu phục vụ thông báo lỗi.

    Raises:
        ValueError: Nếu phát hiện chuỗi cũ chưa đồng bộ.
    """
    if "[Tên TV" in text:
        raise ValueError(f"{source_name} vẫn còn placeholder [Tên TV*].")
    if re.search(r"OpenRouteService|\bORS\b", text):
        raise ValueError(f"{source_name} vẫn còn nhắc OpenRouteService/ORS chưa đồng bộ sang OSRM.")

# 15 câu hỏi phản biện gốc (giữ nguyên văn từ Câu hỏi.docx) kèm câu trả lời chuẩn
QA_SECTIONS: List[Dict[str, Any]] = [
    {
        "title": "1. Nhóm câu hỏi về Cơ sở dữ liệu Không gian & PostGIS",
        "owner": "(Phụ trách trả lời chính: Thành viên 1 – Backend & Database)",
        "items": [
            {
                "q": "Tại sao nhóm không lưu kinh độ, vĩ độ dưới dạng số thực (FLOAT) thông thường rồi dùng công thức Haversine trong Python để tính khoảng cách, mà lại phải cài đặt thêm PostGIS?",
                "a": (
                    "Nếu lưu FLOAT và tính Haversine ở Python, mỗi lần tìm quán quanh người dùng, server phải đọc toàn bộ bảng quán ăn từ CSDL lên RAM rồi mới duyệt tính khoảng cách — cách này không tận dụng được chỉ mục không gian và sẽ nghẽn khi dữ liệu tăng. "
                    "Với PostGIS, lọc bán kính (ST_DWithin) và sắp xếp khoảng cách (ST_Distance) được thực thi trực tiếp trong nhân C/GEOS của PostgreSQL, kết hợp được ngay với các điều kiện SQL khác (is_active, giờ mở cửa, món ăn, giá) chỉ trong một truy vấn duy nhất và hỗ trợ chỉ mục không gian GiST."
                ),
            },
            {
                "q": "Trong thiết kế bảng restaurants, nhóm khai báo GEOMETRY(Point, 4326). Con số 4326 có ý nghĩa gì, và sự khác biệt giữa GEOMETRY với GEOGRAPHY ảnh hưởng thế nào đến độ chính xác khi tính mét?",
                "a": (
                    "SRID 4326 là hệ quy chiếu tọa độ địa lý toàn cầu WGS 84 (kinh độ, vĩ độ tính bằng độ) — chuẩn mặc định của GPS điện thoại, OpenStreetMap và GeoJSON. "
                    "Về bản chất, GEOMETRY(Point, 4326) coi tọa độ nằm trên mặt phẳng (đơn vị tính là độ, nên nếu gọi ST_Distance trực tiếp trên GEOMETRY 4326 sẽ ra độ chứ không phải mét trừ khi dùng ST_DistanceSphere/Spheroid hoặc ép kiểu ::geography). "
                    "Trong mô hình thực tế của dự án (server/app/models/restaurant.py), cột restaurants.location được khai báo kiểu Geography(geometry_type='POINT', srid=4326, spatial_index=True) sinh tự động từ ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography, nên ST_DWithin và ST_Distance tính thẳng trên mặt cầu elipxoid WGS 84 cho kết quả chính xác trực tiếp theo mét. Đánh đổi là GEOGRAPHY nặng phép tính cầu hơn GEOMETRY phẳng một chút, nhưng với phạm vi bán kính 0.5–15 km ở Gia Lâm độ chính xác và tốc độ hoàn toàn đáp ứng (< 75 ms)."
                ),
            },
            {
                "q": "Chỉ mục thông thường (B-Tree) không hiệu quả với dữ liệu tọa độ 2 chiều. Nhóm đã tối ưu truy vấn không gian bằng loại Index nào và cơ chế hoạt động của nó ra sao?",
                "a": (
                    "Nhóm sử dụng chỉ mục không gian GiST (Generalized Search Tree) trên cột location (spatial_index=True). GiST xây dựng cấu trúc cây R-Tree dựa trên hộp bao (Bounding Box) của các đối tượng địa lý: khi lọc ST_DWithin, PostgreSQL quét nhanh trên cây hộp bao để loại bỏ phần lớn điểm nằm ngoài vùng bán kính trước, sau đó mới tính khoảng cách chính xác cho các điểm ứng viên còn lại. "
                    "Lưu ý trung thực về thực nghiệm: với tập dữ liệu hiện tại 204 quán ăn, bộ tối ưu (Query Planner) của PostgreSQL có thể tự chọn Seq Scan vì bảng rất nhỏ (con số đo 19.44–73.66 ms là độ trễ API thực tế trên 204 quán). Chỉ mục GiST đảm bảo kiến trúc sẵn sàng mở rộng lên hàng chục nghìn – hàng trăm nghìn điểm (kiểm chứng qua EXPLAIN ANALYZE khi bật enable_seqscan=off hoặc bộ dữ liệu lớn)."
                ),
            },
            {
                "q": "Hệ thống xử lý thế nào để tránh lỗi đảo ngược thứ tự Kinh độ (Longitude) và Vĩ độ (Latitude) giữa chuẩn GPS/Flutter và PostGIS/GeoJSON?",
                "a": (
                    "Đây là lỗi phổ biến vì GPS/Flutter/Google Maps dùng (lat, lon), còn PostGIS ST_MakePoint và GeoJSON dùng (lon, lat). Nhóm kiểm soát chặt ở 3 lớp: "
                    "(1) Ở tầng Schema/ORM: tách riêng 2 cột latitude và longitude có CheckConstraint (-90..90 và -180..180), còn cột location tự động tính bằng biểu thức ST_MakePoint(longitude, latitude) để tránh nhập tay ngược trục; "
                    "(2) Ở tầng API/Service: mọi endpoint nhận tham số đặt tên tường minh lat, lon và truyền đúng thứ tự ST_MakePoint(:lon, :lat) vào PostGIS; "
                    "(3) Ở tầng Mobile/Web: khi nhận polyline GeoJSON [lon, lat] từ Backend routing, Mobile quy đổi tường minh sang LatLng(coord[1], coord[0]) trước khi vẽ lên flutter_map."
                ),
            },
        ],
    },
    {
        "title": "2. Nhóm câu hỏi về Thuật toán Gợi ý & Xử lý Cold-Start",
        "owner": "(Phụ trách trả lời chính: Thành viên 2 – Data & Logic)",
        "items": [
            {
                "q": "Hệ thống giải quyết bài toán \"Khởi động lạnh\" (Cold-Start) như thế nào khi một sinh viên mới tải ứng dụng và chưa có lịch sử ăn uống hay đánh giá nào?",
                "a": (
                    "Hệ thống xử lý Cold-Start theo 3 tầng: "
                    "(1) Với người dùng mới / khách vãng lai chưa có lịch sử hoặc hồ sơ cá nhân: thuật toán tự chuyển sang bộ trọng số SCORING_WEIGHTS_COLD_START (Thời gian 30%, Dinh dưỡng 25%, Khoảng cách 30%, Cá nhân 0%, Thời tiết 15%) và dùng các luật ngữ cảnh (context_rules) theo thời tiết + khung giờ hiện tại kèm độ uy tín quán; "
                    "(2) Với quán/món mới chưa có nhiều lượt xem: chấm điểm theo nội dung (content-based) dựa trên danh mục, bộ tags, mức giá, lượng calo và khoảng cách thực tế; "
                    "(3) Nếu mất kết nối dịch vụ thời tiết ngoài, hệ thống rơi về trạng thái thời tiết/khung giờ mặc định để luôn gợi ý được ngay."
                ),
            },
            {
                "q": "Tại sao nhóm chọn kiến trúc gợi ý lai (Lọc ràng buộc + Luật ngữ cảnh động + Chấm điểm trọng số) thay vì huấn luyện mô hình Deep Learning hay Collaborative Filtering thuần túy?",
                "a": (
                    "Vì hai lý do thực tế: thứ nhất, giai đoạn đồ án có 204 quán / 768 món và lượng tương tác người dùng ban đầu còn thưa — Collaborative Filtering hoặc Deep Learning thuần túy sẽ gặp nặng bài toán Cold-Start và thiếu tính giải thích; "
                    "thứ hai, kiến trúc lọc cứng an toàn (dị ứng, bán kính, giờ mở cửa) kết hợp luật ngữ cảnh động (context_rules) và hàm chấm điểm đa chiều (CARS rule-based + weighted scoring) cho phép giải thích rõ lý do gợi ý, dễ cấu hình trực tiếp trên Web Admin (AlgorithmConfigPanel & ContextRulesPanel) mà không cần train lại mô hình, đồng thời đạt tốc độ phản hồi thực nghiệm chỉ 19.44–73.66 ms. Collaborative Filtering sẽ là hướng nâng cấp khi tích lũy đủ lịch sử tương tác."
                ),
            },
            {
                "q": "Công thức tính điểm xếp hạng (Ranking Score) phân bổ trọng số giữa các yếu tố ra sao để tránh việc một quán quá xa nhưng hợp thời tiết lại đẩy lùi quán ngon ngay cạnh trường?",
                "a": (
                    "Trong module chấm điểm (recommendation/scorers.py), hệ thống cân bằng 5 trục chuẩn hóa thang 0–100: ở chế độ cá nhân hóa, trọng số mặc định là Thời gian 0.25 + Dinh dưỡng 0.25 + Khoảng cách 0.20 + Sở thích cá nhân 0.20 + Thời tiết 0.10 (và ở Cold-Start là Thời gian 0.30 + Dinh dưỡng 0.25 + Khoảng cách 0.30 + Thời tiết 0.15). "
                    "Đặc biệt, điểm khoảng cách sử dụng hàm suy giảm phi tuyến bậc 1.8: compute_distance_score = 100 * (1 - d/15)^1.8 (về 0 khi >= 15 km), kết hợp hệ số ngân sách budget_multiplier (giảm xuống tới 0.40 nếu vượt trần giá) và lọc cứng bán kính tìm kiếm bằng ST_DWithin. Nhờ vậy, quán quá xa bị tụt điểm mạnh và không thể đẩy lùi quán hợp lý ngay cạnh trường."
                ),
            },
            {
                "q": "Khi điều kiện lọc của sinh viên quá khắt khe (ví dụ: trời mưa, ngân sách dưới 25.000đ, bán kính 500m) khiến truy vấn không trả về quán nào, ứng dụng xử lý ra sao?",
                "a": (
                    "Hệ thống áp dụng cơ chế Fallback nhiều nấc nhưng tuyệt đối giữ nguyên các ràng buộc an toàn như lọc dị ứng và trần giá bữa ăn tiết kiệm (khi người dùng bật trần giá): "
                    "(1) Nới lỏng điều kiện giờ mở cửa nếu truy vấn ban đầu rỗng (_SQL_NEARBY_FALLBACK); "
                    "(2) Mở rộng dần bán kính tìm kiếm (ví dụ 2 km → 5 km → 10–15 km) hoặc chuyển sang các quán precomputed hub quanh trường; "
                    "(3) Trên Mobile App, nếu vẫn không có kết quả phù hợp, màn hình hiển thị EditorialEmptyState thân thiện kèm nút gợi ý mở rộng bán kính / điều chỉnh bộ lọc thay vì màn hình trắng."
                ),
            },
        ],
    },
    {
        "title": "3. Nhóm câu hỏi về Bản đồ OpenStreetMap & Chỉ đường",
        "owner": "(Phụ trách trả lời chính: Thành viên 3 & Thành viên 4 – Mobile App)",
        "items": [
            {
                "q": "So với Google Maps Platform, việc sử dụng OpenStreetMap (OSM) kết hợp OSRM (Open Source Routing Machine) có những ưu điểm và hạn chế gì trong đồ án này?",
                "a": (
                    "Ưu điểm lớn nhất là mã nguồn mở, miễn phí hoàn toàn, không cần thẻ thanh toán quốc tế hay API Key như Google Maps Platform, và cho phép tích hợp đồng bộ trên flutter_map + Leaflet cùng Backend routing proxy tại server/app/services/map_service.py (hỗ trợ 3 profile routed-foot, routed-bike quy đổi vận tốc xe máy đô thị 25 km/h và routed-car). "
                    "Hạn chế là dữ liệu địa điểm (POI) và độ chi tiết hẻm nhỏ trên OSM ở một số khu vực ngoại thành không đầy đủ bằng Google Maps, đồng thời server OSRM công cộng (routing.openstreetmap.de) có giới hạn lưu lượng nên không khuyến nghị dùng trực tiếp cho tải cao production. Nhóm khắc phục hạn chế POI bằng bộ dữ liệu 204 quán ăn tự thu thập & chuẩn hóa tọa độ quanh Gia Lâm."
                ),
            },
            {
                "q": "Server định tuyến OSRM công cộng có giới hạn tần suất truy cập và có thể bị quá tải hoặc mất kết nối. Nhóm làm gì để đảm bảo tính năng chỉ đường luôn ổn định?",
                "a": (
                    "Nhóm áp dụng 4 lớp bảo vệ ở Backend proxy (server/app/services/map_service.py): "
                    "(1) Mobile tuyệt đối không gọi trực tiếp OSRM công cộng mà đi qua endpoint /api/v1/restaurants/{id}/route của Backend; "
                    "(2) Chỉ gọi tính tuyến đường theo nhu cầu khi người dùng bấm nút 'Chỉ đường' cho 1 quán cụ thể, không gọi hàng loạt cho toàn danh sách; "
                    "(3) Cài đặt FIFOTtlCache(maxsize=1000, ttl_seconds=300) trên cặp tọa độ làm tròn 4 chữ số thập phân + restaurant_id + phương tiện (walk, motorbike, car) để dùng lại kết quả tuyến đường trong 5 phút; "
                    "(4) Gọi OSRM theo từng profile kèm timeout 5 giây và tự động fallback về đường nối Haversine × 1.3 cùng vận tốc tương ứng nếu gặp lỗi mạng hoặc mã HTTP 429, giúp app không bao giờ treo."
                ),
            },
            {
                "q": "Trong phòng bảo vệ kín sóng GPS hoặc khi thời tiết thực tế không thay đổi, làm sao chứng minh được tính năng định vị và gợi ý theo thời tiết hoạt động chính xác?",
                "a": (
                    "Nhóm chuẩn bị 3 phương án chứng minh trực tiếp: "
                    "(1) Trên giao diện Mobile (HomeScreen), nhóm tích hợp sẵn công cụ giả lập đổi trạng thái thời tiết trực tiếp (chuyển giữa Nắng nóng 35°C, Mưa lạnh 16°C, Ôn hòa...) để thấy danh sách món ăn thay đổi ngay theo context_rules; "
                    "(2) Về định vị trong phòng kín: ứng dụng lấy vị trí gần nhất / fallback về tọa độ Học viện Nông nghiệp Việt Nam (21.0046, 105.9387), đồng thời trên máy ảo Android có script sync_emu_location.ps1 nạp tọa độ qua adb emu geo fix hoặc chọn điểm trực tiếp trên bản đồ; "
                    "(3) Có sẵn video demo chuẩn Full HD (ptc1_product_demo_3d.mp4) dự phòng nếu mạng hội trường mất kết nối."
                ),
            },
        ],
    },
    {
        "title": "4. Nhóm câu hỏi về Hiệu năng, Bảo mật & Mở rộng Hệ thống",
        "owner": "(Phụ trách trả lời chính: Thành viên 1 & Thành viên 5 – Backend & Web Admin)",
        "items": [
            {
                "q": "Nếu có 1.000 sinh viên mở ứng dụng cùng lúc vào giờ tan học lúc 11h30 trưa, việc gọi OpenWeatherMap API cho từng người dùng sẽ làm cạn quota miễn phí. Nhóm xử lý vấn đề này thế nào?",
                "a": (
                    "Thời tiết là dữ liệu dùng chung theo khu vực địa lý, không riêng cho từng cá nhân. WeatherService sử dụng FIFOTtlCache(maxsize=500, ttl_seconds=1200) (TTL 20 phút) khóa theo vùng tọa độ: dù có 1.000 sinh viên quanh Gia Lâm mở app lúc 11h30, hệ thống cũng chỉ cần khoảng 1 lần gọi OpenWeatherMap mỗi 20 phút, bảo vệ an toàn hạn mức miễn phí. "
                    "Trả lời trung thực về giới hạn kiến trúc hiện tại: FIFOTtlCache đang lưu trong RAM của từng worker Python và nhóm chưa chạy load test 1.000 người dùng đồng thời. Khi triển khai tải lớn nhiều worker, cần chuyển cache sang Redis dùng chung kèm khóa chống thundering herd và thêm PgBouncer trước PostgreSQL (hiện pool SQLAlchemy là 15+25=40 so với max_connections=50)."
                ),
            },
            {
                "q": "Làm thế nào để ngăn chặn người dùng spam đánh giá 1 sao hoặc 5 sao ảo làm sai lệch điểm xếp hạng trung bình (rating_avg) của quán ăn?",
                "a": (
                    "Hệ thống đang kết hợp 3 cơ chế đã cài đặt trong mã nguồn và đề xuất nâng cấp thêm cho bản thương mại: "
                    "(1) Trong ReviewService.upsert_review, mỗi cặp (user_id, restaurant_id) chỉ được tồn tại 1 bản ghi đánh giá duy nhất (gửi lại sẽ ghi đè đánh giá cũ thay vì tạo mới hàng loạt), dùng khóa hàng SELECT ... FOR UPDATE chống race condition và ép thang điểm 1–5; "
                    "(2) Điểm trung bình rating và reviews_count được tính tổng hợp lại an toàn từ seed_rating + bảng reviews mỗi lần thêm/xóa; "
                    "(3) Web Admin có trang Kiểm duyệt đánh giá (ReviewsTab) xóa bình luận vi phạm và Quản lý người dùng (UsersTab) để khóa tài khoản spam. Hướng nâng cấp tiếp theo là thêm rate-limit theo thời gian/IP và xác thực check-in GPS gần quán mới cho phép đánh giá."
                ),
            },
            {
                "q": "Khi truy vấn danh sách 50 quán ăn kèm toàn bộ thực đơn (menus) của từng quán, nhóm làm thế nào để tránh lỗi hiệu năng \"N+1 Query\" trong ORM?",
                "a": (
                    "Thay vì lazy-load restaurant.dishes trong vòng lặp (gây 1 + 50 truy vấn), nhóm xử lý đồng bộ qua hai kỹ thuật trong SQLAlchemy: "
                    "(1) Dùng Eager Loading với selectinload(Restaurant.dishes) (ví dụ trong RestaurantService.get_all_active_restaurants) và joinedload(Review.user) (trong ReviewService) để gom toàn bộ dữ liệu liên quan chỉ trong 1–2 truy vấn SQL; "
                    "(2) Với luồng gợi ý CARS nóng, RecommendationService dùng một truy vấn SQL/CTE hợp nhất kèm bảng precomputed_hub_restaurants và batch gán nhãn chứng nhận (ServiceLicenseService.attach_badges_to_restaurants), giữ độ trễ toàn API ở mức 19.44–73.66 ms."
                ),
            },
            {
                "q": "Nếu hệ thống được mở rộng ra toàn thành phố với hàng chục nghìn quán ăn và người dùng, kiến trúc hiện tại cần nâng cấp những điểm nào?",
                "a": (
                    "Để mở rộng từ khu vực Gia Lâm lên quy mô toàn thành phố (hàng chục nghìn quán và hàng chục nghìn người dùng), cần nâng cấp 4 trụ cột: "
                    "(1) CSDL & GIS: bổ sung cột city_id/district_id để phân vùng (partitioning), giữ và tối ưu chỉ mục GiST trên dữ liệu lớn, chạy bộ nạp bản đồ OSM (osm2pgsql) & precompute hub theo từng quận; "
                    "(2) Hạ tầng Backend: dùng Redis làm cache phân tán thay cache trong RAM, đặt PgBouncer quản lý connection pool nhiều worker Uvicorn; "
                    "(3) Bản đồ & Định tuyến: tự vận hành OSRM server và tile server riêng thay cho endpoint công cộng để không bị giới hạn tốc độ; "
                    "(4) Thuật toán: tham số hóa context_rules theo vùng khí hậu (hiện luật mùa đang tối ưu cho miền Bắc) và bổ sung Collaborative Filtering từ dữ liệu lịch sử user_history."
                ),
            },
        ],
    },
]

# Kịch bản thuyết trình 8 phút khớp chính xác bảng phân công & 12 slide PTC1_Presentation.pptx
PRESENTATION_SCHEDULE: List[Tuple[str, str, str, str]] = [
    ("0:00 – 1:30", "1 phút 30s", f"{TEAM_MEMBERS['TV1']} (TV1 · Leader / Backend)", "Slide 1–4: Đặt vấn đề, kiến trúc tổng thể & CSDL không gian PostGIS."),
    ("1:30 – 3:00", "1 phút 30s", f"{TEAM_MEMBERS['TV2']} (TV2 · Data & Logic)", "Slide 5–6: Thuật toán gợi ý theo ngữ cảnh, bảng context_rules & Fallback."),
    ("3:00 – 4:45", "1 phút 45s", f"{TEAM_MEMBERS['TV4']} (TV4 · Mobile UI/UX)", "Slide 7–8 + Demo: Luồng Mobile, Onboarding & Giả lập đổi thời tiết trực tiếp."),
    ("4:45 – 6:15", "1 phút 30s", f"{TEAM_MEMBERS['TV3']} (TV3 · Mobile Maps)", "Slide 9 + Demo: Bản đồ OpenStreetMap, chỉ đường OSRM & Đánh giá."),
    ("6:15 – 8:00", "1 phút 45s", f"{TEAM_MEMBERS['TV5']} (TV5 · Web Admin & QA)", "Slide 10–12 + Demo: Quản trị VueJS, biểu đồ thống kê, đo hiệu năng & Kết luận."),
]

PRESENTATION_SCRIPTS: List[Dict[str, str]] = [
    {
        "member": f"1. Thành viên 1 — {TEAM_MEMBERS['TV1']} (Leader / Backend) — 0:00 – 1:30 (Slide 1–4)",
        "cue": f"Trình chiếu Slide 1 → Slide 4. Giữ nhịp rõ ràng, chuyển mic cho {TEAM_MEMBERS['TV2']} sau khi chốt phần PostGIS.",
        "speech": (
            "Kính chào quý thầy cô trong hội đồng. Em là {TV1}, đại diện Nhóm 30 trình bày đồ án PTC1 Food Platform — "
            "hệ thống gợi ý địa điểm ẩm thực thông minh theo ngữ cảnh dành cho sinh viên khu vực Gia Lâm. "
            "[Slide 2] Xuất phát từ thực tế sinh viên quanh Học viện Nông nghiệp Việt Nam thường mất thời gian chọn quán phù hợp với thời tiết, túi tiền và sức khỏe, "
            "các ứng dụng bản đồ hiện nay mới dừng ở tìm kiếm tĩnh, chưa hiểu hoàn cảnh ăn uống lúc mở app. "
            "[Slide 3] Nhóm xây dựng kiến trúc 3 tầng tách biệt: Mobile App bằng Flutter cho thực khách, Web Admin bằng Vue 3 cho quản trị viên, "
            "Backend FastAPI làm cổng xử lý nghiệp vụ và tích hợp OpenWeatherMap, OpenStreetMap/OSRM. "
            "[Slide 4] Điểm nhấn ở tầng dữ liệu là CSDL PostgreSQL 14.15 kết hợp PostGIS 3.6.1 chuẩn hóa 3NF gồm 25 bảng, lưu trữ 204 quán ăn và 768 món ăn thật. "
            "Tọa độ mỗi quán lưu dưới dạng Geography Point SRID 4326 kèm chỉ mục không gian GiST, giúp lọc bán kính ST_DWithin và tính khoảng cách thực tế theo mét ngay trong SQL. "
            "Tiếp theo, bạn {TV2} sẽ trình bày về lõi thuật toán gợi ý theo ngữ cảnh."
        ),
    },
    {
        "member": f"2. Thành viên 2 — {TEAM_MEMBERS['TV2']} (Data & Logic) — 1:30 – 3:00 (Slide 5–6)",
        "cue": "Trình chiếu Slide 5 → Slide 6. Nhấn mạnh quy trình 4 bước và tính an toàn của lọc dị ứng / fallback.",
        "speech": (
            "Thưa thầy cô, em là {TV2}, phụ trách phần Dữ liệu và Thuật toán gợi ý CARS. "
            "[Slide 5] Để giải quyết bài toán chọn món chính xác và minh bạch, hệ thống vận hành qua quy trình 4 bước: "
            "Bước 1 là Lọc cứng an toàn — loại tuyệt đối món chứa nguyên liệu người dùng dị ứng, lọc quán trong bán kính cho phép và đang mở cửa. "
            "Bước 2 là Chấm điểm đa chiều trên 5 trục: Khung giờ bữa ăn, Dinh dưỡng calo theo mục tiêu BMI, Khoảng cách phi tuyến, Sở thích cá nhân và Độ khớp thời tiết; "
            "với người dùng mới chưa có lịch sử, hệ thống tự chuyển sang bộ trọng số Cold-Start để vẫn gợi ý chuẩn xác. "
            "Bước 3 chống lặp quán liên tiếp và Bước 4 xoay vòng Softmax giữ giao diện luôn mới mẻ. "
            "[Slide 6] Toàn bộ tri thức thời tiết được tách khỏi mã nguồn Python đưa vào bảng context_rules trong PostgreSQL, ghép thời tiết + nhiệt độ + buổi trong ngày thành các tags gợi ý. "
            "Khi bộ lọc quá khắt khe làm rỗng kết quả, cơ chế Fallback nhiều nấc sẽ tự nới bán kính hoặc lấy các cụm quán quanh trường nhưng vẫn khóa chặt nguyên tắc không vi phạm dị ứng. "
            "Sau đây mời bạn {TV4} trình bày luồng Mobile App."
        ),
    },
    {
        "member": f"3. Thành viên 4 — {TEAM_MEMBERS['TV4']} (Mobile UI/UX) — 3:00 – 4:45 (Slide 7–8 + Demo Mobile)",
        "cue": "Slide 7–8 → Chuyển màn hình sang Mobile App (hoặc phát Video dự phòng ptc1_product_demo_3d.mp4 nếu mất mạng, ghi rõ đây là video 3D minh họa).",
        "speech": (
            "Em là {TV4}, xin trình bày luồng trải nghiệm trên Mobile App Flutter. "
            "[Slide 7] Ngay sau khi đăng nhập và lưu phiên bảo mật bằng FlutterSecureStorage, sinh viên thực hiện khảo sát Onboarding 1 lần để tính chỉ số BMI, nhu cầu calo/ngày, "
            "khẩu vị, ngân sách mỗi bữa và khai báo dị ứng. Tại Trang chủ, ứng dụng tự động đọc thời tiết thực tế từ Backend để hiển thị Banner ngữ cảnh cùng danh sách món gợi ý phù hợp. "
            "[Slide 8 & Demo trực tiếp] Để chứng minh thuật toán phản ứng theo hoàn cảnh ngay trong hội trường, em sử dụng tính năng giả lập đổi thời tiết: "
            "khi chuyển từ trạng thái Nắng nóng 35 độ C sang Mưa lạnh 16 độ C, hệ thống gọi lại API ngữ cảnh và lập tức đổi danh sách sang các món nóng, nước, hợp trời mưa. "
            "Ngoài ra ở Tab Khám phá và Chi tiết quán, sinh viên có thể xem thực đơn, giá tiền và ảnh minh chứng giấy phép ATTP/PCCC. "
            "Mời bạn {TV3} tiếp tục phần Bản đồ và Đánh giá."
        ),
    },
    {
        "member": f"4. Thành viên 3 — {TEAM_MEMBERS['TV3']} (Mobile Maps) — 4:45 – 6:15 (Slide 9 + Demo Bản đồ & Review)",
        "cue": "Slide 9 → Thao tác trực tiếp trên bản đồ flutter_map: chạm marker → Chỉ đường → Đánh giá 5 sao.",
        "speech": (
            "Em là {TV3}, phụ trách phân hệ Bản đồ và Chỉ đường. "
            "[Slide 9 & Demo] Trên Tab Bản đồ, ứng dụng sử dụng thư viện flutter_map kết hợp dữ liệu đường phố OpenStreetMap và geolocator để định vị vị trí hiện tại của sinh viên, "
            "hiển thị các điểm quán ăn lân cận kèm trạng thái mở cửa. Khi chạm vào một điểm quán trên bản đồ, thẻ tóm tắt hiện lên cho phép xem chi tiết và bấm nút 'Chỉ đường'. "
            "Lúc này, Mobile gửi yêu cầu qua Backend Proxy để gọi OSRM theo từng phương tiện đi bộ, xe máy hoặc ô tô, trả về tuyến đường GeoJSON và tự động căn khung nhìn LatLngBounds ôm trọn cả người dùng lẫn quán đích, "
            "đồng thời ghi nhận ngầm sự kiện click_route vào bảng lịch sử tương tác. "
            "Sau khi trải nghiệm, sinh viên có thể gửi đánh giá 1–5 sao kèm bình luận; điểm trung bình rating và lượt đánh giá của quán sẽ được cập nhật đồng bộ ngay lập tức trên toàn hệ thống. "
            "Cuối cùng mời bạn {TV5} trình bày Web Admin và phần tổng kết."
        ),
    },
    {
        "member": f"5. Thành viên 5 — {TEAM_MEMBERS['TV5']} (Web Admin & QA) — 6:15 – 8:00 (Slide 10–12 + Demo Web Admin)",
        "cue": "Slide 10 → Mở nhanh trình duyệt Web Admin Vue 3 chỉ biểu đồ & Context Rules → Slide 11–12 chốt bài.",
        "speech": (
            "Kính thưa hội đồng, em là {TV5}, phụ trách Web Admin Vue 3 và kiểm thử hệ thống. "
            "[Slide 10 & Demo Web] Trên cổng quản trị, quản trị viên theo dõi Dashboard với 4 thẻ KPI tổng quan và biểu đồ Chart.js thống kê Top 5 quán được tìm đường nhiều nhất cùng phân bố tương tác theo thời tiết; "
            "đồng thời có thể chọn tọa độ quán trực quan trên bản đồ Leaflet, kiểm duyệt đánh giá, khóa tài khoản vi phạm và thêm mới luật ngữ cảnh context_rules để áp dụng ngay xuống Mobile mà không cần sửa code. "
            "[Slide 11] Về hiệu năng thực nghiệm qua 6 kịch bản thời tiết và bán kính chuẩn trên dữ liệu 204 quán, thời gian phản hồi API đạt từ 19.44 đến 73.66 ms, vượt xa ngưỡng mục tiêu dưới 500 ms. "
            "[Slide 12] Toàn bộ hệ thống đã vượt qua bộ test tự động và kiểm thử thủ công trên Mobile, Web Admin và Swagger API. "
            "Trong thời gian tới, nhóm định hướng mở rộng dữ liệu ra các quận nội thành Hà Nội, nâng cấp bộ nhớ đệm Redis phân tán và áp dụng lọc cộng tác Collaborative Filtering khi đủ dữ liệu người dùng. "
            "Phần trình bày của Nhóm 30 xin kết thúc, rất mong nhận được ý kiến đóng góp và câu hỏi phản biện từ quý thầy cô!"
        ),
    },
]


def atomic_write_bytes(data: bytes, target_path: Path) -> None:
    """Ghi tệp nhị phân nguyên tử qua tệp tạm rồi đổi tên để tránh hỏng tệp gốc nếu lỗi."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(suffix=target_path.suffix or ".tmp", dir=str(target_path.parent))
    os.close(fd)
    try:
        with open(tmp_name, "wb") as f:
            f.write(data)
        os.replace(tmp_name, target_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise


def atomic_save_docx(doc: Document, target_path: Path) -> None:
    """Lưu tài liệu Word `.docx` nguyên tử vào `target_path`."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(suffix=".docx", dir=str(target_path.parent))
    os.close(fd)
    try:
        doc.save(tmp_name)
        os.replace(tmp_name, target_path)
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise


def _configure_base_doc(doc: Document) -> None:
    """Thiết lập lề, font mặc định tiếng Việt sạch cho tài liệu Word."""
    for section in doc.sections:
        section.top_margin = Cm(2.0)
        section.bottom_margin = Cm(2.0)
        section.left_margin = Cm(2.5)
        section.right_margin = Cm(2.0)
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(12)
    normal.font.color.rgb = COLOR_BODY
    rpr = normal._element.get_or_add_rPr()
    rfonts = rpr.find(qn("w:rFonts"))
    if rfonts is None:
        rfonts = OxmlElement("w:rFonts")
        rpr.insert(0, rfonts)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rfonts.set(qn(attr), "Times New Roman")


def _shade_cell(cell: Any, hex_fill: str) -> None:
    """Tô màu nền ô bảng Word."""
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def update_qa_docx(target_path: Path, dry_run: bool = False) -> Tuple[int, int]:
    """Tạo mới/cập nhật idempotent `Câu hỏi.docx` gồm đủ 15 câu hỏi gốc và đáp án chuẩn.

    Args:
        target_path: Đường dẫn tuyệt đối tới `Câu hỏi.docx`.
        dry_run: Nếu True thì chỉ kiểm đếm, không ghi ra đĩa.

    Returns:
        Tuple `(số_nhóm, tổng_câu_hỏi)` đã dựng.
    """
    doc = Document()
    _configure_base_doc(doc)

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_after = Pt(4)
    title_run = title_p.add_run("BỘ CÂU HỎI PHẢN BIỆN & ĐÁP ÁN CHUẨN — NHÓM 30 (PTC1)")
    title_run.bold = True
    title_run.font.size = Pt(15)
    title_run.font.color.rgb = COLOR_TITLE

    sub_p = doc.add_paragraph()
    sub_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    sub_p.paragraph_format.space_after = Pt(14)
    sub_run = sub_p.add_run(
        "Đề tài: Hệ thống gợi ý địa điểm ẩm thực thông minh theo ngữ cảnh (PTC1 Food Platform) — "
        "Số liệu đối chiếu trực tiếp từ mã nguồn và thực nghiệm"
    )
    sub_run.italic = True
    sub_run.font.size = Pt(10.5)
    sub_run.font.color.rgb = COLOR_MUTED

    q_count = 0
    for sec in QA_SECTIONS:
        sec_p = doc.add_paragraph()
        sec_p.paragraph_format.space_before = Pt(10)
        sec_p.paragraph_format.space_after = Pt(2)
        sec_p.paragraph_format.keep_with_next = True
        sec_run = sec_p.add_run(sec["title"])
        sec_run.bold = True
        sec_run.font.size = Pt(13)
        sec_run.font.color.rgb = COLOR_SECTION

        owner_p = doc.add_paragraph()
        owner_p.paragraph_format.space_after = Pt(6)
        owner_p.paragraph_format.keep_with_next = True
        owner_run = owner_p.add_run(sec["owner"])
        owner_run.italic = True
        owner_run.font.size = Pt(11)
        owner_run.font.color.rgb = COLOR_ACCENT

        for idx, item in enumerate(sec["items"], 1):
            q_count += 1
            qp = doc.add_paragraph()
            qp.paragraph_format.space_before = Pt(6)
            qp.paragraph_format.space_after = Pt(3)
            qp.paragraph_format.keep_with_next = True
            q_label = qp.add_run(f"Câu {q_count}: ")
            q_label.bold = True
            q_label.font.color.rgb = COLOR_QUESTION
            q_text = qp.add_run(item["q"])
            q_text.bold = True
            q_text.font.color.rgb = COLOR_QUESTION

            _validate_clean_handover_text(item["q"], "Câu hỏi.docx")
            _validate_clean_handover_text(item["a"], "Câu hỏi.docx")

            ap = doc.add_paragraph()
            ap.paragraph_format.left_indent = Cm(0.5)
            ap.paragraph_format.space_after = Pt(6)
            ap.paragraph_format.line_spacing = 1.25
            a_label = ap.add_run("Trả lời chuẩn: ")
            a_label.bold = True
            a_label.font.color.rgb = COLOR_ACCENT
            a_body = ap.add_run(item["a"])
            a_body.font.color.rgb = COLOR_BODY

    if not dry_run:
        atomic_save_docx(doc, target_path)
    return len(QA_SECTIONS), q_count


def update_presentation_script_docx(target_path: Path, dry_run: bool = False) -> int:
    """Cập nhật idempotent `Thuyết trình.docx` với bảng 8 phút và kịch bản lời thoại 5 thành viên.

    Args:
        target_path: Đường dẫn tới `Thuyết trình.docx`.
        dry_run: Nếu True thì chỉ tính tổng số từ lời thoại, không ghi tệp.

    Returns:
        Tổng số từ tiếng Việt phần lời thoại của cả 5 thành viên.
    """
    doc = Document()
    _configure_base_doc(doc)

    title_p = doc.add_paragraph()
    title_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_p.paragraph_format.space_after = Pt(4)
    title_run = title_p.add_run("KỊCH BẢN THUYẾT TRÌNH BẢO VỆ ĐỒ ÁN (8 PHÚT) — NHÓM 30")
    title_run.bold = True
    title_run.font.size = Pt(15)
    title_run.font.color.rgb = COLOR_TITLE

    note_p = doc.add_paragraph()
    note_p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    note_p.paragraph_format.space_after = Pt(12)
    note_run = note_p.add_run(
        "Khớp 12 slide PTC1_Presentation.pptx · Tốc độ nói khuyến nghị: 115–130 từ/phút (~950–1.050 từ) · "
        "Dự phòng mất mạng: Video ptc1_product_demo_3d.mp4 (ghi chú rõ video 3D minh họa)"
    )
    note_run.italic = True
    note_run.font.size = Pt(10.5)
    note_run.font.color.rgb = COLOR_MUTED

    h1 = doc.add_paragraph()
    h1.paragraph_format.space_after = Pt(6)
    h1_run = h1.add_run("Bảng phân bổ thời gian & Vai trò trình bày")
    h1_run.bold = True
    h1_run.font.size = Pt(13)
    h1_run.font.color.rgb = COLOR_SECTION

    table = doc.add_table(rows=1, cols=4)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Thời gian", "Thời lượng", "Người trình bày", "Nội dung & Slide phụ trách"]
    col_widths = [Cm(2.6), Cm(2.4), Cm(4.6), Cm(6.9)]
    for i, text in enumerate(headers):
        cell = table.rows[0].cells[i]
        cell.width = col_widths[i]
        _shade_cell(cell, "FEF3C7")
        p = cell.paragraphs[0]
        r = p.add_run(text)
        r.bold = True
        r.font.size = Pt(11)
        r.font.color.rgb = COLOR_TITLE

    for row_data in PRESENTATION_SCHEDULE:
        row = table.add_row()
        for i, val in enumerate(row_data):
            _validate_clean_handover_text(val, "Thuyết trình.docx (Schedule)")
            cell = row.cells[i]
            cell.width = col_widths[i]
            p = cell.paragraphs[0]
            r = p.add_run(val)
            r.font.size = Pt(10.5)
            r.font.color.rgb = COLOR_BODY

    h2 = doc.add_paragraph()
    h2.paragraph_format.space_before = Pt(14)
    h2.paragraph_format.space_after = Pt(6)
    h2_run = h2.add_run("Kịch bản lời thoại chi tiết cho 5 thành viên")
    h2_run.bold = True
    h2_run.font.size = Pt(13)
    h2_run.font.color.rgb = COLOR_SECTION

    total_words = 0
    for part in PRESENTATION_SCRIPTS:
        mp = doc.add_paragraph()
        mp.paragraph_format.space_before = Pt(8)
        mp.paragraph_format.space_after = Pt(2)
        mp.paragraph_format.keep_with_next = True
        mr = mp.add_run(part["member"])
        mr.bold = True
        mr.font.size = Pt(12)
        mr.font.color.rgb = COLOR_ACCENT

        cp = doc.add_paragraph()
        cp.paragraph_format.space_after = Pt(3)
        cp.paragraph_format.keep_with_next = True
        cr = cp.add_run(f"Chỉ dẫn sân khấu: {part['cue']}")
        cr.italic = True
        cr.font.size = Pt(10.5)
        cr.font.color.rgb = COLOR_MUTED

        speech_text = render_speech(part["speech"])
        _validate_clean_handover_text(part["member"], "Thuyết trình.docx")
        _validate_clean_handover_text(part["cue"], "Thuyết trình.docx")
        _validate_clean_handover_text(speech_text, "Thuyết trình.docx")

        sp = doc.add_paragraph()
        sp.paragraph_format.left_indent = Cm(0.5)
        sp.paragraph_format.space_after = Pt(6)
        sp.paragraph_format.line_spacing = 1.25
        sr = sp.add_run(speech_text)
        sr.font.color.rgb = COLOR_BODY

        total_words += len(speech_text.split())

    summary_p = doc.add_paragraph()
    summary_p.paragraph_format.space_before = Pt(8)
    summary_run = summary_p.add_run(f"Tổng dung lượng kịch bản lời thoại: {total_words} từ (~8 phút trình bày).")
    summary_run.italic = True
    summary_run.font.size = Pt(10.5)
    summary_run.font.color.rgb = COLOR_MUTED

    if not dry_run:
        atomic_save_docx(doc, target_path)
    return total_words


def export_postman_collection(out_path: Path, dry_run: bool = False) -> Tuple[int, int]:
    """Sinh Postman Collection v2.1 từ OpenAPI schema thật của FastAPI (`server.app.main:app`).

    Args:
        out_path: Đường dẫn file `.postman_collection.json` đích.
        dry_run: Nếu True thì không ghi ra đĩa.

    Returns:
        Tuple `(số_nhóm_tag, tổng_số_endpoint)`.
    """
    if str(REPO_ROOT) not in sys.path:
        sys.path.insert(0, str(REPO_ROOT))
    from server.app.main import app

    spec = app.openapi()
    grouped: Dict[str, List[Dict[str, Any]]] = {}
    valid_methods = {"get", "post", "put", "patch", "delete"}

    for path, methods in sorted(spec.get("paths", {}).items()):
        if not isinstance(methods, dict):
            continue
        for method, op in methods.items():
            if method.lower() not in valid_methods or not isinstance(op, dict):
                continue
            tags = op.get("tags") or ["General"]
            tag_name = str(tags[0])
            summary = str(op.get("summary") or path)
            path_segments = [seg for seg in path.strip("/").split("/") if seg]

            headers: List[Dict[str, str]] = [
                {"key": "Authorization", "value": "Bearer {{access_token}}", "type": "text"}
            ]
            req_obj: Dict[str, Any] = {
                "method": method.upper(),
                "header": headers,
                "url": {
                    "raw": "{{base_url}}" + path,
                    "host": ["{{base_url}}"],
                    "path": path_segments,
                },
                "description": str(op.get("description") or summary),
            }

            query_params = [
                {
                    "key": p.get("name", ""),
                    "value": "",
                    "disabled": not bool(p.get("required", False)),
                }
                for p in (op.get("parameters") or [])
                if isinstance(p, dict) and p.get("in") == "query"
            ]
            if query_params:
                req_obj["url"]["query"] = query_params

            if "requestBody" in op and method.lower() in {"post", "put", "patch"}:
                headers.append({"key": "Content-Type", "value": "application/json", "type": "text"})
                req_obj["body"] = {"mode": "raw", "raw": "{}"}

            grouped.setdefault(tag_name, []).append(
                {
                    "name": f"[{method.upper()}] {summary}",
                    "request": req_obj,
                }
            )

    collection = {
        "info": {
            "name": "PTC1 Food Platform — API Contract",
            "description": "Đặc tả API tự động xuất từ FastAPI OpenAPI schema của dự án PTC1.",
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "variable": [
            {"key": "base_url", "value": "http://127.0.0.1:8001"},
            {"key": "access_token", "value": ""},
        ],
        "item": [{"name": tag, "item": items} for tag, items in sorted(grouped.items())],
    }

    if not dry_run:
        payload = json.dumps(collection, ensure_ascii=False, indent=2).encode("utf-8")
        atomic_write_bytes(payload, out_path)
    return len(grouped), sum(len(v) for v in grouped.values())


def build_init_and_seed_sql(
    dump_sql_path: Path,
    rules_sql_path: Path,
    out_path: Path,
    dry_run: bool = False,
) -> int:
    """Hợp nhất script SQL khởi tạo cấu trúc bảng, dữ liệu quán ăn và bộ luật ngữ cảnh.

    Args:
        dump_sql_path: Đường dẫn `database_dump.sql`.
        rules_sql_path: Đường dẫn `context_rules_and_dish_tags.sql`.
        out_path: Đường dẫn `init_and_seed.sql` đích.
        dry_run: Nếu True thì không ghi tệp.

    Returns:
        Dung lượng tính bằng byte của nội dung SQL hợp nhất.

    Raises:
        FileNotFoundError: Nếu thiếu tệp SQL nguồn bắt buộc.
    """
    for src in (dump_sql_path, rules_sql_path):
        if not src.is_file():
            raise FileNotFoundError(f"Thiếu tệp SQL nguồn: {src}")

    dump_text = dump_sql_path.read_text(encoding="utf-8")
    rules_text = rules_sql_path.read_text(encoding="utf-8")
    combined = (
        "-- ============================================================================\n"
        "-- PTC1 Food Platform — Unified Init & Seed SQL\n"
        "-- Tong hop tu: scripts/data/sql/database_dump.sql + context_rules_and_dish_tags.sql\n"
        "-- ============================================================================\n\n"
        + dump_text.rstrip()
        + "\n\n"
        "-- ============================================================================\n"
        "-- CONTEXT RULES & DISH TAGS\n"
        "-- ============================================================================\n\n"
        + rules_text.lstrip()
    )
    raw = combined.encode("utf-8")
    if not dry_run:
        atomic_write_bytes(raw, out_path)
    return len(raw)


def export_slides_pdf(src_pptx: Path, dst_pdf: Path, dry_run: bool = False) -> None:
    """Xuất PDF chuẩn font tiếng Việt từ `.pptx` thông qua PowerPoint COM trên Windows.

    Dùng tệp `.ps1` tạm lưu bằng UTF-8 có BOM để Windows PowerShell 5.1 đọc đúng
    đường dẫn Unicode (`Nhóm 30 ...`), đồng thời ép đường dẫn tuyệt đối và giải phóng
    COM object trong `finally` để không rò tiến trình `POWERPNT.EXE`.

    Args:
        src_pptx: Đường dẫn tệp `.pptx` nguồn.
        dst_pdf: Đường dẫn tệp `.pdf` đích.
        dry_run: Nếu True thì chỉ kiểm tra tệp nguồn tồn tại.

    Raises:
        FileNotFoundError: Nếu không tìm thấy `src_pptx`.
        RuntimeError: Nếu PowerPoint COM trả lỗi khi xuất PDF.
    """
    if not src_pptx.is_file():
        raise FileNotFoundError(f"Không tìm thấy tệp slide nguồn: {src_pptx}")
    if dry_run:
        return

    src_abs = str(src_pptx.resolve())
    dst_pdf.parent.mkdir(parents=True, exist_ok=True)
    dst_abs = str(dst_pdf.resolve())

    # Lưu script .ps1 tạm dạng UTF-8 BOM để PowerShell 5.1 đọc đúng ký tự tiếng Việt trong path
    ps_script = f"""$ErrorActionPreference = 'Stop'
$src = '{src_abs.replace("'", "''")}'
$dst = '{dst_abs.replace("'", "''")}'
$ppt = $null
$pres = $null
try {{
    $ppt = New-Object -ComObject PowerPoint.Application
    $pres = $ppt.Presentations.Open($src, -1, 0, 0)
    # ppSaveAsPDF = 32 (tránh lỗi COM ép kiểu enum ExportAsFixedFormat trên PowerShell 5.1)
    $pres.SaveAs($dst, 32)
}} finally {{
    if ($pres -ne $null) {{
        try {{ $pres.Close() }} catch {{}}
        [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($pres)
    }}
    if ($ppt -ne $null) {{
        try {{ $ppt.Quit() }} catch {{}}
        [void][System.Runtime.InteropServices.Marshal]::ReleaseComObject($ppt)
    }}
    [GC]::Collect()
    [GC]::WaitForPendingFinalizers()
}}
"""
    fd, ps1_path = tempfile.mkstemp(suffix=".ps1")
    os.close(fd)
    try:
        Path(ps1_path).write_text(ps_script, encoding="utf-8-sig")
        proc = subprocess.run(
            ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", ps1_path],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=120,
        )
        if proc.returncode != 0 or not dst_pdf.is_file() or dst_pdf.stat().st_size == 0:
            raise RuntimeError(
                f"Xuất PDF thất bại (code={proc.returncode}): {proc.stderr.strip() or proc.stdout.strip()}"
            )
    finally:
        if os.path.exists(ps1_path):
            os.remove(ps1_path)


def copy_file_atomic(src: Path, dst: Path) -> None:
    """Sao chép tệp an toàn qua tệp tạm cùng thư mục đích."""
    if not src.is_file():
        raise FileNotFoundError(f"Không tìm thấy tệp nguồn để copy: {src}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(suffix=dst.suffix or ".tmp", dir=str(dst.parent))
    os.close(fd)
    try:
        shutil.copy2(src, tmp_name)
        os.replace(tmp_name, dst)
    except Exception:
        if os.path.exists(tmp_name):
            os.remove(tmp_name)
        raise


def build_handover(
    drive_dir: Path,
    *,
    skip_pdf: bool = False,
    skip_apk_copy: bool = False,
    dry_run: bool = False,
) -> Dict[str, Any]:
    """Điều phối toàn bộ quy trình hoàn thiện hồ sơ và gom tệp vào `<drive_dir>/Handover/`.

    Args:
        drive_dir: Đường dẫn thư mục `drive/Nhóm 30 - Food Map App`.
        skip_pdf: Bỏ qua bước gọi PowerPoint COM xuất PDF nếu cần.
        skip_apk_copy: Bỏ qua sao chép `app-release.apk` nếu chưa build APK.
        dry_run: Chạy thử kiểm tra đầu vào mà không ghi tệp.

    Returns:
        Từ điển thống kê kết quả từng đầu mục bàn giao.

    Raises:
        FileNotFoundError: Nếu `drive_dir` hoặc các tệp nguồn cốt lõi không tồn tại.
    """
    if not drive_dir.is_dir():
        raise FileNotFoundError(f"Thư mục Drive đích không tồn tại: {drive_dir}")

    handover_dir = drive_dir / "Handover"
    qa_path = drive_dir / "Câu hỏi.docx"
    script_path = drive_dir / "Thuyết trình.docx"
    postman_path = handover_dir / "PTC1_API_Contract.postman_collection.json"
    sql_out_path = handover_dir / "init_and_seed.sql"

    sec_cnt, q_cnt = update_qa_docx(qa_path, dry_run=dry_run)
    word_cnt = update_presentation_script_docx(script_path, dry_run=dry_run)
    tag_cnt, ep_cnt = export_postman_collection(postman_path, dry_run=dry_run)
    sql_bytes = build_init_and_seed_sql(
        DEFAULT_DB_DUMP_SQL, DEFAULT_CONTEXT_RULES_SQL, sql_out_path, dry_run=dry_run
    )

    if not skip_pdf:
        export_slides_pdf(DEFAULT_PPTX_PATH, DEFAULT_PDF_PATH, dry_run=dry_run)

    copied: List[str] = []
    copy_pairs: List[Tuple[Path, Path]] = [
        (DEFAULT_PPTX_PATH, handover_dir / "PTC1_Presentation.pptx"),
        (DEFAULT_TEST_CASES_PATH, handover_dir / "Test_Cases_He_Thong.xlsx"),
        (DEFAULT_DEMO_VIDEO_PATH, handover_dir / "ptc1_product_demo_3d.mp4"),
    ]
    if not skip_pdf:
        copy_pairs.append((DEFAULT_PDF_PATH, handover_dir / "PTC1_Presentation.pdf"))
    if not skip_apk_copy and DEFAULT_APK_PATH.is_file():
        copy_pairs.append((DEFAULT_APK_PATH, handover_dir / "app-release.apk"))

    for src, dst in copy_pairs:
        if not src.is_file():
            raise FileNotFoundError(f"Thiếu tệp bàn giao nguồn: {src}")
        if not dry_run:
            copy_file_atomic(src, dst)
        copied.append(dst.name)

    return {
        "drive_dir": str(drive_dir),
        "handover_dir": str(handover_dir),
        "qa_sections": sec_cnt,
        "qa_questions": q_cnt,
        "script_words": word_cnt,
        "postman_tags": tag_cnt,
        "postman_endpoints": ep_cnt,
        "init_and_seed_bytes": sql_bytes,
        "copied_files": copied,
        "dry_run": dry_run,
    }


def parse_args(argv: Optional[Sequence[str]] = None) -> argparse.Namespace:
    """Phân tích tham số dòng lệnh cho script đóng gói bàn giao."""
    parser = argparse.ArgumentParser(description="Hoàn thiện hồ sơ bảo vệ & gói bàn giao PTC1.")
    parser.add_argument(
        "--drive-dir",
        type=Path,
        default=DEFAULT_DRIVE_DIR,
        help="Đường dẫn tới thư mục Nhóm 30 - Food Map App trong drive/.",
    )
    parser.add_argument("--skip-pdf", action="store_true", help="Bỏ qua xuất PDF bằng PowerPoint COM.")
    parser.add_argument("--skip-apk-copy", action="store_true", help="Bỏ qua copy app-release.apk.")
    parser.add_argument("--dry-run", action="store_true", help="Kiểm tra hợp lệ không ghi tệp.")
    return parser.parse_args(argv)


def main(argv: Optional[Sequence[str]] = None) -> int:
    """Điểm vào CLI trả mã thoát 0 nếu thành công, 1 nếu lỗi."""
    args = parse_args(argv)
    try:
        summary = build_handover(
            args.drive_dir,
            skip_pdf=args.skip_pdf,
            skip_apk_copy=args.skip_apk_copy,
            dry_run=args.dry_run,
        )
    except Exception as exc:
        print(f"[ERROR] {exc}", file=sys.stderr)
        return 1

    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
