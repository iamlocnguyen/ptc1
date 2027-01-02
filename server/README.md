# FastAPI Backend Platform (PTC1)

Hệ thống backend chuẩn hoá sử dụng **FastAPI**, **SQLAlchemy 2.0 ORM** (kết nối **PostgreSQL 14** qua driver `psycopg` kèm tiện ích không gian **PostGIS**), **Pydantic v2**, và **Pytest**.

---

## 🚀 Tính năng nổi bật
- **FastAPI hiện đại**: Sử dụng `lifespan` context manager, khởi tạo cơ sở dữ liệu và seed dữ liệu ban đầu qua `server/app/dbs/init_db.py` (đã tắt Swagger UI / ReDoc theo cấu hình hiện tại trong `main.py`).
- **Cơ sở dữ liệu PostgreSQL & PostGIS**:
  - Quản lý dữ liệu quan hệ và không gian địa lý (**33 bảng nghiệp vụ** + `spatial_ref_sys`): tính khoảng cách thực tế, lọc quán ăn theo bán kính (`ST_DWithin`), tìm đường đi bộ/xe máy/ô tô qua OSRM.
  - Phân chia vai trò rõ ràng: `users` (khách hàng kèm hồ sơ thể trạng & sở thích ẩm thực cá nhân hóa) và `admins` (quản trị viên hệ thống).
  - Tự động tạo bảng, chạy migration (`schema_v36_migration.py`) và seed tài khoản Admin mặc định (`admin@example.com` / `admin123`) khi khởi động.
- **Thời tiết & Quy tắc ngữ cảnh**:
  - Tích hợp **OpenWeatherMap Current Weather API** (nguồn duy nhất) kèm cache PostgreSQL **30 phút** trong bảng `weather_records`.
  - Hỗ trợ **8 quy tắc ngữ cảnh** (7 theo nhiệt độ & khung bữa, 1 cho trời mưa `requires_rain` khớp mã `2xx/3xx/5xx` hoặc lượng mưa `> 0`).
- **Cấu hình tập trung**: Quản lý bằng `pydantic-settings`, hỗ trợ nạp tự động từ file `.env`.

---

## 📁 Cấu trúc thư mục

```
server/
├── app/
│   ├── main.py                  # Entrypoint: cấu hình FastAPI, CORS, lifespan, exception handlers
│   ├── api/
│   │   └── router.py            # Router tổng hợp API v1 (/api/v1)
│   ├── controllers/             # Endpoint routers theo từng tài nguyên
│   ├── cores/                   # Cấu hình hệ thống (config, auth, recommendation_config, url_validation, ...)
│   ├── dbs/                     # Kết nối DB, init_db.py, schema_v36_migration.py (33 bảng)
│   ├── dtos/                    # DTOs Pydantic v2 (Request validation & Response serialization)
│   ├── models/                  # 33 ORM models SQLModel (1 file = 1 bảng)
│   ├── repositories/            # Tầng truy xuất DB (BaseRepository + 19 repositories)
│   └── services/                # Nghiệp vụ backend chia theo nhóm chức năng
│       ├── auth/                # admin, user, user_profile, user_history
│       ├── catalog/             # category, ingredient, ingredient_group, meal_type
│       ├── map/                 # map_service (Nominatim, OSRM), hub_precompute_service, geo, cache
│       ├── media/               # image_upload_service (lưu cục bộ tại /uploads)
│       ├── recommendation/      # input_preparation, filtering, scorers, service
│       ├── restaurant/          # restaurant, dish, review, favourite_restaurant, restaurant_report
│       └── weather/             # service (OpenWeatherMap + cache 30 phút trong weather_records)
├── requirements.txt             # Danh sách dependencies
└── README.md                    # Tài liệu hướng dẫn
```

---

## 🛠️ Hướng dẫn cài đặt & chạy

### 1. Khởi tạo môi trường ảo Python
```bash
# Tạo môi trường ảo
python -m venv .venv

# Kích hoạt môi trường (Windows PowerShell)
.\.venv\Scripts\Activate.ps1
```

### 2. Cài đặt thư viện
```bash
pip install -r server/requirements.txt
```

### 3. Cấu hình file .env
Tạo file `.env` từ `.env.example`:
```env
DATABASE_URL="postgresql+psycopg://postgres:2005@localhost:5432/ptc1_db"
TEST_DATABASE_URL="postgresql+psycopg://postgres:2005@localhost:5432/ptc1_test_db"
```

### 4. Chạy Server ở chế độ Development
Có thể chạy trực tiếp bằng file `CHAY_SERVER.bat` hoặc lệnh:
```bash
uvicorn server.app.main:app --reload --host 0.0.0.0 --port 8001
```
- Swagger UI tại: [http://localhost:8001/docs](http://localhost:8001/docs)
- Tài khoản Admin mặc định có sẵn: `admin@example.com` / `admin123`.

### 5. Chạy kiểm thử (Pytest)
```bash
pytest server/tests -v
```
Toàn bộ 104 test cases sẽ được thực thi trực tiếp trên database `ptc1_test_db` của PostgreSQL với transaction rollback tự động.
