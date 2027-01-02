# PTC1 — Hệ Thống Gợi Ý Quán Ăn Thông Minh Theo Ngữ Cảnh

Nền tảng gợi ý quán ăn tại chỗ khu vực **Gia Lâm, Hà Nội** (lân cận Học viện Nông nghiệp Việt Nam), kết hợp vị trí địa lý (**PostGIS + OSRM**), **thời tiết hiện tại thực tế** (OpenWeatherMap + cache 30 phút), khung giờ bữa ăn và hồ sơ thể trạng/dị ứng/sở thích của người dùng.

---

## 1. Kiến Trúc & Công Nghệ

| Thành phần | Công nghệ chính | Cổng mặc định |
|---|---|---|
| **Backend API (`server/`)** | Python 3.9+, FastAPI, SQLModel / SQLAlchemy 2.0, PostgreSQL 14 + PostGIS | `8001` |
| **Web Admin (`web/`)** | Vue 3, Vite, TypeScript, TailwindCSS, Leaflet | `5174` |
| **Mobile App (`mobile/`)** | Flutter 3.x (Dart), `flutter_map`, `geolocator` | Android Emu / Web |
| **Cơ sở dữ liệu** | PostgreSQL 14 + PostGIS (**33 bảng nghiệp vụ**) | `54314` (`evn\pgdata`) |

---

## 2. Cấu Trúc Thư Mục

```text
ptc1/
├── server/                     # Backend FastAPI
│   └── app/
│       ├── api/router.py       # Tổng hợp REST API /api/v1
│       ├── controllers/        # Endpoint HTTP
│       ├── cores/              # Cấu hình hệ thống, xác thực phiên, tham số gợi ý
│       ├── dbs/                # Kết nối DB, init_db.py, migration 33 bảng
│       ├── dtos/               # Pydantic request/response schemas
│       ├── models/             # 33 ORM models (1 file = 1 bảng)
│       ├── repositories/       # Tầng truy cập dữ liệu (BaseRepository + 19 repos)
│       └── services/
│           ├── auth/           # Xác thực & hồ sơ người dùng/admin
│           ├── catalog/        # Danh mục, nguyên liệu, nhóm nguyên liệu, khung bữa
│           ├── map/            # PostGIS, OSRM routing, cache khoảng cách hub
│           ├── media/          # Upload ảnh (lưu cục bộ tại /uploads)
│           ├── recommendation/ # Bộ máy gợi ý theo ngữ cảnh:
│           │   ├── input_preparation.py  # Bước 1: Chuẩn bị 2 nhóm dữ liệu tạm (User + System)
│           │   ├── filtering.py          # Bước 2: Lọc dữ liệu hệ thống theo điều kiện user
│           │   ├── scorers.py            # Bước 3: Chấm điểm món & quán
│           │   └── service.py            # Điều phối & trả kết quả gợi ý
│           ├── restaurant/     # Quán ăn, thực đơn, đánh giá, báo cáo, yêu thích
│           └── weather/        # OpenWeatherMap + cache 30 phút (thời tiết hiện tại)
├── web/                        # Web Admin (Vue 3 + TypeScript + Vite)
├── mobile/                     # Mobile App (Flutter)
├── scripts/
│   ├── env/                    # Khởi tạo, kiểm tra & chạy môi trường portable trong evn/
│   ├── seed/                   # Sinh ảnh minh chứng giấy phép mẫu
│   ├── _paths.py               # Đường dẫn chuẩn dùng chung
│   └── quan_an_Gia_Lam_Ha_Noi_full.json
├── uploads/                    # Ảnh lưu cục bộ (fallback khi không dùng Cloudinary)
├── evn/                        # Runtime portable (gitignored: python, venv, node, flutter, pgdata)
├── CHAY_TAT_CA.bat             # Khởi chạy nhanh toàn bộ hệ thống (DB, Backend, Web, Mobile)
├── DUNG_TAT_CA.bat             # Dừng toàn bộ tiến trình & PostgreSQL
├── docker-compose.yml
├── Dockerfile
└── .env.example
```

---

## 3. Luồng Thuật Toán Gợi Ý Theo Ngữ Cảnh

1. **Bước 1 — Chuẩn bị dữ liệu (`input_preparation.py`):** Thu thập riêng lẻ từ 2 nhóm và gom tạm trong bộ nhớ vào `PreparedRecommendationInput` (không lưu gói này vào DB):
   - **Nhóm 1 — Dữ liệu người dùng (`user_data`):** tọa độ GPS, bán kính `R` (1–5 km), phiên đăng nhập, hồ sơ thể trạng/calo mục tiêu (Mifflin–St Jeor), dị ứng, chế độ ăn, ngân sách, yêu thích, điểm danh mục và lịch sử 7 ngày.
   - **Nhóm 2 — Dữ liệu hệ thống (`system_data`):** giờ Việt Nam → 6 khung bữa ăn, thời tiết hiện tại (cache `weather_records` 30 phút / OpenWeatherMap → nhiệt độ & mô tả thực tế + `context_rules`), quán đang hoạt động trong bán kính `R` (PostGIS) và thực đơn/nguyên liệu/dị ứng/đánh giá.
2. **Bước 2 — Lọc dữ liệu hệ thống (`filtering.py`):** Chỉ lọc tập quán ăn & thực đơn của hệ thống theo điều kiện người dùng và giờ hiện tại (loại quán đóng cửa, món dị ứng, món sai chế độ ăn bắt buộc, quán rỗng) → trả về `FilteredRecommendationData`.
3. **Bước 3 — Chấm điểm & xếp hạng (`scorers.py`, `service.py`):** Chấm điểm 5 tiêu chí + điều chỉnh ngân sách + điểm uy tín quán (`S_trust`), đa dạng hóa danh mục và sinh lý do gợi ý.

---

## 4. Khởi Chạy Nhanh

### Cách 1: 1-Click trên Windows
- **Bật toàn bộ:** Nhấp đúp `CHAY_TAT_CA.bat` (tự dựng môi trường `evn\` nếu máy mới, bật PostgreSQL `54314`, Backend `8001`, Web `5174`, Android Emulator).
- **Tắt toàn bộ:** Nhấp đúp `DUNG_TAT_CA.bat`.

### Cách 2: Chạy thủ công
```cmd
:: 1. Nạp môi trường & bật PostgreSQL
call scripts\env\env.cmd
scripts\env\pg_ctl.cmd start

:: 2. Backend FastAPI (http://localhost:8001)
python -m uvicorn server.app.main:app --reload --host 0.0.0.0 --port 8001

:: 3. Web Admin (http://localhost:5174)
cd web
npm run dev

:: 4. Mobile App
cd mobile
flutter run
```

Kiểm tra tình trạng môi trường `evn\`:
```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\env\verify_env.ps1
```

---

## 5. Tài Khoản Mặc Định

| Vai trò | Email | Mật khẩu |
|---|---|---|
| **Quản trị viên (Web Admin)** | `admin@example.com` | `admin123` |
| **Thực khách (Mobile App)** | `user@example.com` | `123456` |
| **Khách vãng lai** | *(Không cần đăng nhập)* | — |
