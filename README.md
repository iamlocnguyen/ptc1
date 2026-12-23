# 🍽️ PTC1 — Hệ Thống Gợi Ý Ẩm Thực Thông Minh Theo Thời Tiết & Vị Trí Địa Lý

> **PTC1 (Smart Weather-Aware & Location-Based Food Recommendation System)** là nền tảng gợi ý và tìm kiếm ẩm thực thông minh, kết hợp **Ma trận Luật Ngữ cảnh CARS**, **15 nhãn thời tiết chi tiết**, công nghệ truy vấn không gian **PostGIS**, dữ liệu **mùa nguyên liệu** và hồ sơ **thể trạng dinh dưỡng & sở thích (`opinion`)** của thực khách.

---

## 📌 Mục Lục
- [Tổng Quan Kiến Trúc](#-tổng-quan-kiến-trúc)
- [Công Nghệ Sử Dụng (Tech Stack)](#-công-nghệ-sử-dụng-tech-stack)
- [Cấu Trúc Thư Mục](#-cấu-trúc-thư-mục)
- [Cài Đặt Môi Trường](#-cài-đặt-môi-trường)
  - [Cách 1: Cài đặt Tự Động 1-Click (Khuyến nghị trên Windows)](#cách-1-cài-đặt-tự-động-1-click-khuyến-nghị-cho-windows)
  - [Cách 2: Cài đặt Thủ Công (Manual Setup)](#cách-2-cài-đặt-thủ-công-manual-setup)
- [Khởi Chạy & Dừng Hệ Thống](#-khởi-chạy--dừng-hệ-thống)
  - [1-Click Launcher (Chạy / Dừng toàn bộ hệ thống)](#1-click-launcher-chạy--dừng-toàn-bộ-hệ-thống)
  - [Khởi chạy từng thành phần thủ công](#khởi-chạy-từng-thành-phần-thủ-công)
- [Tài Khoản Mặc Định](#-tài-khoản-mặc-định)
- [Các Tính Năng Nổi Bật](#-các-tính-năng-nổi-bật)
- [Kiểm Thử (Testing)](#-kiểm-thử-testing)
- [Tài Liệu Kỹ Thuật Bổ Sung](#-tài-liệu-kỹ-thuật-bổ-sung)

---

## 🏛️ Tổng Quan Kiến Trúc

Hệ sinh thái **PTC1** vận hành theo mô hình Client-Server đa tầng (REST API v1), chuẩn hóa 100% ngôn ngữ Tiếng Việt (`Locale('vi')`):
1. **Backend API (`server/`)**: Cung cấp RESTful API v1, xử lý bộ não gợi ý ngữ cảnh **CARS** (25 luật `context_rules`, 15 nhãn thời tiết, điểm sở thích `opinion`, mùa nguyên liệu chính/phụ), truy vấn không gian **PostGIS**, tải ảnh **Cloudinary CDN** (kèm fallback `/uploads`) và quản lý dữ liệu.
2. **Web Admin Dashboard (`web/`)**: Giao diện quản trị phong cách *Classic Monochrome Editorial* (Obsidian Deep Pine & Warm Alabaster) dành cho Admin quản lý mạng lưới quán ăn, giấy phép dịch vụ, thực đơn, nguyên liệu & nhóm dị ứng, 15 nhãn thời tiết, báo cáo quán ăn và tài khoản người dùng.
3. **Mobile Client (`mobile/`)**: Ứng dụng đa nền tảng (Flutter) dành cho thực khách trải nghiệm thẻ thời tiết động **GLSL Fragment Shader 60 FPS**, bản đồ **Google Maps Raster Tiles** (ẩn POI mặc định), khảo sát thể chất & sở thích (`OnboardingSurveyDialog`), tìm kiếm quán tài trợ và gợi ý món ăn cá nhân hóa.

---

## 💻 Công Nghệ Sử Dụng (Tech Stack)

| Thành phần | Công nghệ lõi | Chi tiết |
|---|---|---|
| **Backend API** | Python 3.9+, FastAPI, SQLModel / SQLAlchemy 2.0 | Uvicorn ASGI, Pydantic v2, GeoAlchemy2, Psycopg 3, `python-multipart` |
| **Cơ sở dữ liệu** | PostgreSQL 14 + PostGIS 3.6+ Spatial Extension | Lưu trữ tọa độ WGS84 (`ST_Distance`, `ST_DWithin`, `Geography Point`), 20+ bảng chuẩn hóa, băm mật khẩu PBKDF2-SHA256 |
| **Web Admin** | Vue 3 (Composition API, `<script setup>`), Vite, TypeScript | TailwindCSS, Lucide Icons, Leaflet, Vue-TSC, hệ thống animation 60 FPS (`useMotion.ts`) |
| **Mobile App** | Flutter 3.x (Dart 3.x), Material 3 | `flutter_map`, `latlong2`, `geolocator`, `fl_chart`, `shared_preferences`, GLSL Shader (`weather_atmosphere.frag`) |
| **Bản đồ & Thời tiết** | Google Maps Raster Tiles, Open-Meteo API (dự phòng OpenWeatherMap), OpenStreetMap Nominatim | Bản đồ Đường phố/Vệ tinh tiếng Việt độ phân giải cao, gợi ý theo thời tiết thực tế & Geocoding |
| **Lưu trữ Ảnh & ML** | Cloudinary CDN (+ fallback `/uploads`), Random Forest (`scripts/ml/train_weather_model.py`) | Chính sách *Zero-Duplicate Image Policy*, phân loại 15 nhãn thời tiết chi tiết (`weather.label`) |

---

## 📁 Cấu Trúc Thư Mục

```text
ptc1/
├── server/                 # Mã nguồn Backend FastAPI
│   ├── app/
│   │   ├── api/            # Router tổng hợp API v1 (router.py)
│   │   ├── controllers/    # Các Controller xử lý endpoint (auth, restaurants, dishes, opinions, reports,...)
│   │   ├── core/           # Cấu hình hệ thống, bảo mật, encoder thời tiết, luật thời tiết & mùa nguyên liệu
│   │   ├── db/             # Kết nối Database, Session, script Auto-Seed & Migration idempotent (init_db.py)
│   │   ├── models/         # Thực thể CSDL SQLModel (Restaurant, Dish, User, Opinion, Season, ContextRule,...)
│   │   ├── schemas/        # Lớp kiểm thực dữ liệu Pydantic
│   │   ├── services/       # Nghiệp vụ lõi (RecommendationService, WeatherService, OpinionService, ImageUploadService,...)
│   │   └── utils/          # Tiện ích dùng chung
│   ├── tests/              # Bộ kiểm thử Pytest tự động
│   └── requirements.txt    # Danh sách thư viện Python
├── web/                    # Ứng dụng Web Admin (Vue 3 + Vite + TypeScript)
│   ├── src/
│   │   ├── assets/         # CSS hệ thống & animation (admin-dashboard.css, animations.css)
│   │   ├── components/     # AdminDashboard.vue, AdminLogin.vue, admin/* tabs, common/* (TagInput, ImageUploadInput,...)
│   │   ├── composables/    # useMotion.ts (useCountUp, useReducedMotion),...
│   │   ├── constants/      # Hằng số cấu hình Web Admin
│   │   ├── services/       # API client giao tiếp với Backend
│   │   └── types/          # TypeScript interfaces
│   ├── test/               # Kiểm thử đơn vị Web (useMotion.test.ts)
│   └── package.json
├── mobile/                 # Ứng dụng Di Động Thực Khách (Flutter)
│   ├── lib/
│   │   ├── config/         # Cấu hình môi trường & endpoint
│   │   ├── constants/      # Hằng số giao diện & nghiệp vụ
│   │   ├── l10n/           # Chuỗi giao diện thuần Tiếng Việt (app_strings.dart)
│   │   ├── models/         # Model dữ liệu Dart
│   │   ├── painters/       # CustomPainter cho nền thời tiết & biểu đồ
│   │   ├── screens/        # HomeScreen, ExploreScreen, MapScreen, SearchScreen, AccountScreen, FavouritesScreen,...
│   │   ├── services/       # ApiService, PreferenceTracker, FavoriteRestaurantsService, FavoriteDishesService,...
│   │   ├── shell/          # MainShell (điều hướng 4 tab chính & trigger OnboardingSurveyDialog)
│   │   ├── theme/          # Bộ token màu Obsidian Deep Pine & Warm Alabaster (app_colors.dart) & animation
│   │   ├── utils/          # DisplayFormat & tiện ích
│   │   └── widgets/        # AuthFormModal, OnboardingSurveyDialog, RestaurantMenuWidget, StudentPreferencesSheet,...
│   ├── shaders/            # GLSL Fragment Shader (weather_atmosphere.frag)
│   ├── test/               # Bộ kiểm thử Flutter Widget & Unit tests
│   └── pubspec.yaml
├── scripts/                # Công cụ theo chuyên môn (env, data, seed, diagrams, ml, media, reports, qa)
│   ├── _paths.py           # Nguồn chuẩn hóa đường dẫn thư mục dự án
│   ├── env/                # Bộ script kích hoạt & quản lý PostgreSQL trong evn/ (env.cmd, pg_ctl.cmd, verify_env.ps1)
│   ├── data/               # Bộ dữ liệu JSON thời tiết & SQL dump
│   ├── seed/               # Nạp, làm giàu thực đơn & đồng bộ ảnh
│   ├── diagrams/           # Kết xuất sơ đồ ERD, Class, Sequence, Activity
│   ├── ml/                 # Huấn luyện Random Forest phân loại nhãn thời tiết
│   ├── media/              # Pipeline quay & dựng Video Demo 3D Full HD
│   ├── reports/            # Xuất bảng Excel kiểm thử & tài liệu đề cương
│   └── qa/                 # Benchmark hiệu năng gợi ý & audit UI Playwright
├── uploads/                # Thư mục lưu trữ ảnh cục bộ (fallback khi không dùng Cloudinary)
├── docs/                   # Tài liệu phân khu theo chuyên môn ([docs/README.md](docs/README.md))
│   ├── specs/              # Đặc tả hệ thống (database.md, class-diagram.md, activity-diagram.md,...)
│   ├── diagrams/           # Sơ đồ trực quan kết xuất (.svg/.png)
│   ├── guides/             # Hướng dẫn vận hành & QA (manual-test-guide.md, video-3d-guide.md)
│   ├── reports/            # Bảng Excel kiểm thử, thực đơn 50 quán & benchmark JSON
│   ├── academic/           # Báo cáo đồ án & mô tả thuật toán (.md/.docx)
│   └── media/              # Video Product Demo 3D (ptc1_product_demo_3d.mp4)
├── evn/                    # Thư mục môi trường hợp nhất (gitignored: python, venv, node, flutter, postgresql, pgdata, cache)
├── CHAY_TAT_CA.bat         # File khởi chạy đồng thời toàn bộ hệ thống (1 cửa sổ Windows Terminal gồm 4 Tab: DB, Backend, Web, Mobile)
├── DUNG_TAT_CA.bat         # File dừng toàn bộ tiến trình hệ thống (8001, 5174, 3000) và PostgreSQL evn
└── README.md               # Tài liệu hướng dẫn dự án
```

---

## ⚙️ Cài Đặt Môi Trường

### Cách 1: Dùng Môi Trường Hợp Nhất `evn\` (Khuyến nghị trên Windows)

Toàn bộ runtime của dự án (**Python 3.9.25 + `venv`**, **PostgreSQL 14.15 + PostGIS 3.6.1 + `pgdata`**, **Node.js v24.14.0 + npm**, **Flutter 3.44.9 + Dart 3.12.2 + cache**) được cài đặt tập trung bên trong thư mục **`evn/`** (đã loại trừ trong `.gitignore`), không phụ thuộc cài đặt hệ thống bên ngoài:

1. Kiểm tra nhanh tình trạng toàn bộ môi trường trong `evn/`:
   ```powershell
   powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\env\verify_env.ps1
   ```
2. Nạp biến môi trường cô lập vào shell hiện tại (nếu chạy thủ công):
   - Command Prompt (`cmd`): `call scripts\env\env.cmd`
   - PowerShell: `. .\scripts\env\env.ps1`
3. Bật / tắt PostgreSQL 14 + PostGIS trong `evn\pgdata` (mặc định lắng nghe `127.0.0.1:54314`, gồm `ptc1_db` và `ptc1_test_db`):
   ```cmd
   scripts\env\pg_ctl.cmd start
   scripts\env\pg_ctl.cmd stop
   ```

---

### Cách 2: Cài đặt Thủ Công (Manual Setup)

#### 1. Cấu hình CSDL PostgreSQL & PostGIS
- Đảm bảo PostgreSQL đang chạy trên cổng `5432`.
- Tạo cơ sở dữ liệu và kích hoạt extension PostGIS:
  ```sql
  CREATE DATABASE ptc1_db;
  CREATE DATABASE ptc1_test_db;
  \c ptc1_db;
  CREATE EXTENSION IF NOT EXISTS postgis;
  \c ptc1_test_db;
  CREATE EXTENSION IF NOT EXISTS postgis;
  ```

#### 2. Cài đặt Backend FastAPI
```bash
# Tạo và kích hoạt môi trường ảo Python trong evn\venv
evn\python\python.exe -m venv evn\venv
# Trên Windows:
evn\venv\Scripts\activate
# Trên Linux/macOS:
source evn/venv/bin/activate

# Cài đặt thư viện
pip install -r server/requirements.txt

# Tạo file cấu hình môi trường từ mẫu
cp .env.example .env
```

#### 3. Cài đặt Web Admin
```bash
cd web
npm install
cd ..
```

#### 4. Cài đặt Mobile Client
```bash
cd mobile
flutter pub get
cd ..
```

---

## 🚀 Khởi Chạy & Dừng Hệ Thống

### 1-Click Launcher (Chạy / Dừng toàn bộ hệ thống)

- **Khởi chạy:** Nhấp đúp vào file **`CHAY_TAT_CA.bat`** tại thư mục gốc (hoặc chạy từ bên trong Windows Terminal để mở tab ngay trong cửa sổ đang dùng). Hệ thống sẽ mở **1 cửa sổ Windows Terminal duy nhất gồm 4 Tab**:
  1. **Tab 1 - `PostgreSQL DB (54314)`:** Log PostgreSQL 14 + PostGIS (`127.0.0.1:54314`, `evn\pgdata`)
  2. **Tab 2 - `Backend API (8001)`:** `http://localhost:8001` (FastAPI + Uvicorn)
  3. **Tab 3 - `Web Client (5174)`:** `http://localhost:5174` (Vue 3 + Vite)
  4. **Tab 4 - `Mobile App (Android Emu)`:** Máy ảo Android `ptc1_lite` + tự build/cài APK `--profile` (hỗ trợ `--dev` khi chạy thủ công `scripts/env/run_android_emu.cmd --dev`)
- **Dừng toàn bộ:** Nhấp đúp vào file **`DUNG_TAT_CA.bat`** để tắt nhanh toàn bộ tiến trình đang chạy trên các cổng `8001`, `5174`, `3000` cùng các tiến trình Dart/Flutter liên quan.

> 💡 **Cơ chế Tự Động Nạp Dữ Liệu (Auto-Seed):** Ngay khi Backend khởi động lần đầu, hệ thống tự động khởi tạo bảng, chạy migration schema idempotent (`init_db.py`) và nạp sẵn dữ liệu mẫu từ `scripts/quan_an_Gia_Lam_Ha_Noi_full.json` (204 quán ăn Gia Lâm, thực đơn món ăn, bể nguyên liệu & mùa, 5 mùa `seasons`, ma trận 25 luật ngữ cảnh `context_rules`, 96.000 mẫu thời tiết tự động gán 15 nhãn `weather.label` và các tài khoản mặc định).

---

### Khởi chạy từng thành phần thủ công

#### 1. Khởi chạy Backend FastAPI
```bash
call scripts\env\env.cmd
scripts\env\pg_ctl.cmd start
python -m uvicorn server.app.main:app --reload --host 0.0.0.0 --port 8001
```
- Endpoint gốc (Health Check): `http://localhost:8001/`
- API Base URL: `http://localhost:8001/api/v1`

#### 2. Khởi chạy Web Admin
```bash
cd web
npm run dev
```
- Truy cập trình duyệt: `http://localhost:5174`

#### 3. Khởi chạy Mobile App
```bash
cd mobile
# Chạy trên trình duyệt Web:
flutter run -d chrome --web-port=3000

# Hoặc chạy trên thiết bị giả lập Android / iOS:
flutter run
```

---

## 🔑 Tài Khoản Mặc Định

Sau khi nạp dữ liệu khởi tạo, bạn có thể đăng nhập bằng các tài khoản chuẩn sau:

| Vai trò | Email đăng nhập | Mật khẩu | Phạm vi sử dụng |
|---|---|---|---|
| **Quản trị viên (Admin)** | `admin@example.com` | `admin123` | Đăng nhập hệ thống Web Admin (`http://localhost:5174`) |
| **Thực khách (User)** | `user@example.com` | `123456` | Đăng nhập ứng dụng Mobile / Web Mobile |
| **Khách vãng lai (Guest)** | *(Không cần đăng nhập)* | *(Trống)* | Tự động trải nghiệm khám phá các quán tài trợ (`is_sponsor = true`) |

---

## ✨ Các Tính Năng Nổi Bật

### 1. 📱 Mobile App (Dành cho Thực khách)
- **Thẻ Thời tiết Động 60 FPS (Hybrid GLSL Shader + Soft Canvas):** Hiển thị nhiệt độ, trạng thái thời tiết thực tế từ API/GPS kèm hiệu ứng bầu trời, mây, nắng, mưa, sấm sét mượt mà qua shader `weather_atmosphere.frag`.
- **Gợi ý Thông minh CARS (Thời tiết + Mùa Nguyên liệu + Sở thích `opinion`):**
  - Kết hợp ma trận 25 luật ngữ cảnh (`context_rules`), 15 nhãn thời tiết và mùa của nguyên liệu chính (`Xuân`, `Hạ`, `Thu`, `Đông`, `Quanh năm`) để gắn huy hiệu `"Hợp thời tiết"`, `"Hợp mùa"`.
  - Theo dõi hành vi ấn xem món ăn (`+1` điểm vào bảng `opinion`), ưu tiên gợi ý và gắn badge `"Hợp gu"` khi `opinion.score >= 100`.
- **Khảo sát Dinh dưỡng & Tự động Onboarding:** Tự động mở `OnboardingSurveyDialog` ngay sau khi đăng ký tài khoản mới để chọn thể loại yêu thích (đồng bộ `opinion` 100đ), tính chỉ số BMI, mục tiêu vóc dáng, khẩu vị cay, ngân sách và lọc món ăn chứa nguyên liệu dị ứng.
- **Bản đồ Google Maps Raster Tiles & PostGIS:** Định vị vị trí thực khách, hiển thị quán ăn bằng marker hạt nước, ẩn POI mặc định của Google để không che khuất quán ăn; tự động mở rộng bán kính tìm kiếm (2 km → 5 km → 10 km) khi khu vực thưa quán.
- **Tìm kiếm & Chi tiết Món ăn:** Gợi ý **Top 5 quán tài trợ** theo đánh giá trên màn hình Tìm kiếm (`SearchScreen`); xem chi tiết món ăn với biểu đồ **Donut Chart** phân tích tỷ lệ Macro (Protein, Carbs, Fat, Calo), nguyên liệu chính/phụ và lưu yêu thích đồng bộ thời gian thực.
- **Thiết kế Classic Monochrome Editorial:** Bảng màu *Obsidian Deep Pine & Warm Alabaster* đồng bộ, hỗ trợ chế độ Khách vãng lai (Guest Mode).

### 2. 💻 Web Admin (Dành cho Quản trị viên)
- **Bảng điều khiển KPI (Dashboard Overview):** Thống kê tổng quan quán ăn, trạng thái mở/đóng cửa, món ăn, danh mục và thực khách.
- **Quản lý Quán ăn & Báo cáo (`RestaurantsTab`, `ReportsTab`):** Thêm/sửa/xóa quán ăn, cấu hình giấy phép dịch vụ (ATTP, PCCC), gắn cờ tài trợ (`is_sponsor`), tích hợp bản đồ Geocoding, tải ảnh qua Cloudinary CDN / `/uploads` và xử lý báo cáo quán ăn.
- **Quản lý Thực đơn, Danh mục & 15 Nhãn Thời tiết (`MenusTab`, `CategoriesTab`):** Quản lý danh mục gắn mảng `weather_labels` (0..14), thêm/sửa món ăn với giá tiền, calo, độ cay, bộ tags ngữ cảnh, nguyên liệu chính/phụ và nhãn dị ứng.
- **Quản lý Nguyên liệu & Tài khoản (`IngredientsTab`, `UsersTab`):** Quản lý bể nguyên liệu theo 10 nhóm chuẩn F&B, gán mùa nguyên liệu (`seasons`) và quản trị danh sách thực khách.

---

## 🧪 Kiểm Thử (Testing)

### 1. Kiểm thử Backend (Pytest)
```bash
call scripts\env\env.cmd
scripts\env\pg_ctl.cmd start
# Chạy toàn bộ test suites của Backend
python -m pytest

# Chạy có hiển thị chi tiết:
python -m pytest -v
```

### 2. Kiểm thử Web Admin
```bash
cd web
npm test
npm run build
cd ..
```

### 3. Kiểm thử Mobile (Flutter)
```bash
cd mobile
flutter analyze --no-pub
flutter test
cd ..
```

---

## 📚 Tài Liệu Kỹ Thuật Bổ Sung

Các tài liệu thiết kế chi tiết được lưu trữ đầy đủ trong thư mục [`docs/`](./docs/) (xem mục lục tại [docs/README.md](docs/README.md)):
- 📊 [docs/specs/database.md](docs/specs/database.md): Đặc tả cấu trúc cơ sở dữ liệu và Data Dictionary.
- 🖼️ [docs/diagrams/erd-diagram.svg](docs/diagrams/erd-diagram.svg): Sơ đồ thực thể liên kết (ERD) trực quan.
- 📐 [docs/specs/class-diagram.md](docs/specs/class-diagram.md): Thiết kế hướng đối tượng và sơ đồ lớp.
- 🔀 [docs/specs/activity-diagram.md](docs/specs/activity-diagram.md): Sơ đồ hoạt động các luồng nghiệp vụ.
- 📋 [docs/specs/features.md](docs/specs/features.md): Danh sách toàn bộ tính năng hệ thống.
- 🔄 [docs/specs/sequence-diagrams.md](docs/specs/sequence-diagrams.md): Các luồng tuần tự nghiệp vụ.
- 👥 [docs/specs/use-cases.md](docs/specs/use-cases.md): Đặc tả Use Cases chi tiết.
- 🧪 [docs/guides/manual-test-guide.md](docs/guides/manual-test-guide.md): Hướng dẫn kiểm thử thủ công.
- 🎬 [docs/guides/video-3d-guide.md](docs/guides/video-3d-guide.md): Kịch bản & lệnh dựng Video Product Demo 3D ([ptc1_product_demo_3d.mp4](docs/media/ptc1_product_demo_3d.mp4)).

---

*Hệ thống phát triển bởi Nhóm Dự án PTC1.*
