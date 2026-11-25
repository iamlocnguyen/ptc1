# Thiết kế Cơ sở Dữ liệu (Database Design & Schema) - PTC1

Tài liệu này lưu trữ toàn bộ thiết kế kiến trúc cơ sở dữ liệu, sơ đồ ERD, từ điển dữ liệu (Data Dictionary), các ràng buộc toàn vẹn và mã SQL DDL khởi tạo của hệ thống PTC1 dựa trên mã nguồn hiện hữu tại `server/app/models/`.

---

## 1. Tổng quan Thiết kế

- **Hệ quản trị CSDL:** PostgreSQL 14 (chuẩn hóa quốc tế).
- **Phần mở rộng không gian địa lý:** PostGIS 3.6.1 (hỗ trợ kiểu dữ liệu `GEOGRAPHY(POINT, 4326)` và các hàm tính toán khoảng cách cầu, tìm kiếm lân cận `ST_DWithin`, `ST_Distance`).
- **Mô hình tài khoản (Role Separation):** Phân chia 2 bảng tài khoản độc lập (`users`, `admins`) dùng chung cấu trúc xác thực qua mixin, giúp tối ưu hóa nghiệp vụ riêng của từng đối tượng và đảm bảo an toàn phân quyền ở tầng dữ liệu.
- **Khách vãng lai (Guest):** Không lưu trữ thông tin trong DB, chỉ truy vấn dữ liệu công khai.

---

## 2. Sơ đồ Thực thể Liên kết (ERD)

![Sơ đồ ERD Cơ sở dữ liệu PTC1](erd-diagram.png)

> 💡 *Bạn có thể xem bản vẽ vector sắc nét tại [erd-diagram.svg](erd-diagram.svg)*

<details>
<summary><b>Nhấn vào đây để xem mã nguồn sơ đồ (Mermaid code)</b></summary>

```mermaid
erDiagram
    USERS {
        int id PK "Khóa chính tự tăng"
        string email UK "Email đăng nhập (Unique, Index)"
        string hashed_password "Mật khẩu băm PBKDF2"
        string full_name "Họ tên người dùng (Nullable)"
        string phone "Số điện thoại liên hệ (Nullable)"
        string avatar_url "URL ảnh đại diện người dùng (Nullable, http/https, max 1000)"
        float height_cm "Chiều cao (50-260 cm, Nullable)"
        float weight_kg "Cân nặng (10-500 kg, Nullable)"
        string gender "Giới tính: male, female, other (Nullable)"
        int birth_year "Năm sinh (1920-2026, Nullable)"
        string activity_level "Mức vận động: sedentary, light, moderate, active (Nullable)"
        string target_goal "Mục tiêu: maintain, lose_weight, gain_muscle, eat_healthy (Nullable)"
        string favorite_category_ids "Mảng ID danh mục yêu thích ARRAY(Integer)"
        string dietary_preferences "Mảng chế độ ăn ARRAY(Text)"
        string spicy_tolerance "Khẩu vị cay: none, mild, medium, hot (Nullable)"
        string allergies "Mảng dị ứng thực phẩm ARRAY(Text)"
        string budget_range "Khung ngân sách: budget, moderate, premium (Nullable)"
        boolean is_onboarded "Đã hoàn thành khảo sát (Default: false)"
        timestamp onboarded_at "Thời điểm hoàn thành khảo sát (UTC, Nullable)"
        timestamp created_at "Thời điểm tạo tài khoản (UTC)"
        timestamp updated_at "Thời điểm cập nhật hồ sơ (UTC)"
    }

    ADMINS {
        int id PK "Khóa chính tự tăng"
        string email UK "Email đăng nhập (Unique, Index)"
        string hashed_password "Mật khẩu băm PBKDF2"
        string full_name "Họ tên admin (Nullable)"
        boolean is_active "Trạng thái kích hoạt (Default: true)"
        timestamp created_at "Thời điểm tạo tài khoản (UTC)"
    }

    RESTAURANTS {
        int id PK "Khóa chính tự tăng"
        string name "Tên quán ăn"
        string address "Địa chỉ quán ăn"
        float latitude "Vĩ độ (-90 đến 90)"
        float longitude "Kinh độ (-180 đến 180)"
        string phone "Hotline quán ăn (Nullable)"
        string description "Mô tả quán ăn (Nullable)"
        string image_url "URL ảnh đại diện quán ăn độc bản (Nullable)"
        time open_time "Giờ mở cửa HH:MM (Nullable)"
        time close_time "Giờ đóng cửa HH:MM (Nullable)"
        string service_licenses "Mảng giấy phép dịch vụ ARRAY(Text) GIN index"
        boolean is_sponsor "Nhà tài trợ (Default: false, Index)"
        float rating "Điểm đánh giá chất lượng 0.0-5.0 (Nullable)"
        float admin_rating "Điểm Admin thẩm định 0.0-5.0 (Nullable)"
        float seed_rating "Điểm khởi tạo seed bất biến (Nullable)"
        string maps_url "Đường dẫn Google Maps (Nullable)"
        string coords_source "Nguồn dữ liệu tọa độ (Nullable)"
        int reviews_count "Số lượng lượt đánh giá (Default: 0, Check >= 0)"
        int seed_reviews_count "Số lượt đánh giá khởi tạo seed (Default: 0)"
        int closure_reports_count "Số báo cáo đóng cửa đang chờ xử lý (Default: 0)"
        boolean is_closure_highlighted "Đánh dấu nổi bật cảnh báo đóng cửa (Default: false)"
        boolean is_open "Trạng thái mở cửa crawler (Nullable)"
        string open_status "Mô tả trạng thái mở cửa (Nullable)"
        string open_status_raw "Chuỗi trạng thái mở cửa gốc (Nullable)"
        boolean is_active "Trạng thái hoạt động (Default: true)"
        timestamp created_at "Thời điểm tạo quán (UTC)"
        geography location "PostGIS POINT(SRID 4326) - Cột tính toán tự động (Nullable)"
    }

    CATEGORIES {
        int id PK "Khóa chính tự tăng"
        string name UK "Tên nhóm danh mục (Unique toàn hệ thống, lower index)"
        string description "Mô tả danh mục (Nullable)"
        int display_order "Thứ tự sắp xếp hiển thị (Default: 0)"
        string weather_labels "Mảng mã nhãn thời tiết số nguyên ARRAY(Integer) 0..14 (GIN Index)"
        boolean is_active "Trạng thái hiển thị (Default: true)"
        timestamp created_at "Thời điểm tạo (UTC)"
    }

    MEAL_TYPES {
        int id PK "Khóa chính tự tăng"
        string code UK "Mã bữa ăn (Unique, Index)"
        string name "Tên bữa ăn"
        string description "Mô tả bữa ăn (Nullable)"
        time start_time "Giờ bắt đầu gợi ý (Nullable)"
        time end_time "Giờ kết thúc gợi ý (Nullable)"
        int sort_order "Thứ tự sắp xếp (Default: 0)"
        boolean is_active "Trạng thái kích hoạt (Default: true)"
        timestamp created_at "Thời điểm tạo (UTC)"
    }

    SEASONS {
        int id PK "Khóa chính cố định (1..5)"
        string code UK "Mã mùa duy nhất (spring, summer, autumn, winter, all_year)"
        string name "Tên mùa hiển thị (Xuân, Hạ, Thu, Đông, Quanh năm)"
        string description "Mô tả đặc trưng mùa (Nullable)"
        string start_date "Ngày bắt đầu chu kỳ MM-DD (Nullable)"
        string end_date "Ngày kết thúc chu kỳ MM-DD (Nullable)"
        int sort_order "Thứ tự sắp xếp (1..5)"
        boolean is_active "Trạng thái kích hoạt (Default: true)"
        timestamp created_at "Thời điểm tạo (UTC)"
    }

    WEATHER {
        int id PK "Khóa chính tự tăng (1..96000)"
        int season_id FK "Khóa ngoại trỏ về SEASONS(id) ON DELETE SET NULL (Nullable, Index)"
        string code UK "Mã thời tiết (Unique, Index: SPRING_PATTERN_0001_H00...)"
        string pattern_code "Mã nhóm mẫu gốc (Index: SPRING_PATTERN_0001...)"
        int hour "Khung giờ quan trắc trong ngày (0..23, Index, Nullable)"
        string name "Tên trạng thái thời tiết"
        string description "Mô tả thời tiết (Nullable)"
        float temperature "Nhiệt độ quan trắc (°C) (Nullable)"
        float humidity "Độ ẩm quan trắc (%) (Nullable)"
        float precipitation "Lượng mưa tại thời điểm (mm, Nullable)"
        int weather_code "Mã phân loại thời tiết số WMO (Nullable)"
        string condition "Điều kiện khí hậu (Nullable)"
        string icon "Tên icon thời tiết (Nullable)"
        string season "Mùa trong năm (spring, summer, autumn, winter) (Index, Nullable)"
        int label "Mã nhãn ngữ cảnh thời tiết tổng hợp (0..14) (Nullable, Index)"
        int sort_order "Thứ tự sắp xếp (Default: 0)"
        boolean is_active "Trạng thái kích hoạt (Default: true)"
        timestamp created_at "Thời điểm tạo (UTC)"
    }

    DISHES {
        int id PK "Khóa chính tự tăng"
        int restaurant_id FK "Khóa ngoại trỏ về RESTAURANTS(id) ON DELETE CASCADE"
        int category_id FK "Khóa ngoại trỏ về CATEGORIES(id) ON DELETE SET NULL (Nullable)"
        string name "Tên món ăn"
        float price "Giá bán (>= 0)"
        int calories "Lượng calo món ăn kcal (Nullable, Check >= 0)"
        string description "Mô tả món ăn (Nullable)"
        string image_url "Đường dẫn ảnh món (Nullable)"
        string category "Tên nhóm món dự phòng (Nullable)"
        int spicy_level "Độ cay: 0-không cay, 1-nhẹ, 2-vừa, 3-rất cay"
        string tags "Mảng nhãn đặc tính món ăn ARRAY(Text) (CARS)"
        string dietary_tags "Mảng chế độ ăn ARRAY(Text): vegetarian, vegan..."
        string meal_types "Mảng loại bữa ăn ARRAY(Text): breakfast, lunch..."
        string allergens "Mảng dị ứng ARRAY(Text): peanut, seafood..."
        string ingredients "Mảng nguyên liệu món ăn ARRAY(Text)"
        string main_ingredients "Mảng nguyên liệu chính ARRAY(Text)"
        string sub_ingredients "Mảng nguyên liệu phụ ARRAY(Text)"
        boolean is_available "Trạng thái còn món (Default: true)"
        boolean best_seller "Món bán chạy chủ lực của quán (Default: false)"
        timestamp created_at "Thời điểm tạo món (UTC)"
    }

    INGREDIENT_GROUPS {
        int id PK "Khóa chính tự tăng"
        string name UK "Tên nhóm nguyên liệu (Unique, Index)"
        string description "Mô tả nhóm nguyên liệu (Nullable)"
        int display_order "Thứ tự hiển thị (Default: 0)"
        boolean is_active "Trạng thái kích hoạt (Default: true)"
        timestamp created_at "Thời điểm tạo (UTC)"
    }

    INGREDIENTS {
        int id PK "Khóa chính tự tăng"
        int group_id FK "Khóa ngoại trỏ về INGREDIENT_GROUPS(id) ON DELETE SET NULL (Nullable, Index)"
        int weather_season_id FK "Khóa ngoại trỏ về SEASONS(id) ON DELETE SET NULL (1..4 mùa, 5=Quanh năm, Nullable, Index)"
        string name UK "Tên nguyên liệu duy nhất (Unique, Index)"
        string description "Mô tả nguyên liệu (Nullable)"
        string allergen_group "Nhóm dị ứng thực phẩm (Nullable, Index)"
        boolean is_active "Trạng thái kích hoạt (Default: true)"
        timestamp created_at "Thời điểm tạo (UTC)"
    }

    DISH_INGREDIENTS {
        int id PK "Khóa chính tự tăng"
        int dish_id FK "Khóa ngoại trỏ về DISHES(id) ON DELETE CASCADE (Index)"
        int ingredient_id FK "Khóa ngoại trỏ về INGREDIENTS(id) ON DELETE CASCADE (Index)"
        boolean is_main "Đánh dấu nguyên liệu chính của món (Default: false)"
        timestamp created_at "Thời điểm tạo liên kết (UTC)"
    }

    OPINION {
        int id PK "Khóa chính tự tăng"
        int user_id FK "Khóa ngoại trỏ về USERS(id) ON DELETE CASCADE (Index)"
        int category_id FK "Khóa ngoại trỏ về CATEGORIES(id) ON DELETE CASCADE (Index)"
        boolean hide "Trạng thái ẩn danh mục (true: ẩn, false: hiển thị)"
        int score "Điểm quan tâm tích lũy (>= 0, onboarding=100, +1 khi ấn món)"
        timestamp created_at "Thời điểm tạo (UTC)"
        timestamp updated_at "Thời điểm cập nhật (UTC)"
    }

    FAVOURITE_DISHES {
        int id PK "Khóa chính tự tăng"
        int user_id FK "Khóa ngoại trỏ về USERS(id) ON DELETE CASCADE (Index)"
        int dish_id FK "Khóa ngoại trỏ về DISHES(id) ON DELETE CASCADE (Index)"
        timestamp created_at "Thời điểm yêu thích món (UTC)"
    }

    FAVOURITE_RESTAURANTS {
        int id PK "Khóa chính tự tăng"
        int user_id FK "Khóa ngoại trỏ về USERS(id) ON DELETE CASCADE (Index)"
        int restaurant_id FK "Khóa ngoại trỏ về RESTAURANTS(id) ON DELETE CASCADE (Index)"
        timestamp created_at "Thời điểm yêu thích quán (UTC)"
    }

    REVIEWS {
        int id PK "Khóa chính tự tăng"
        int user_id FK "Khóa ngoại trỏ về USERS(id) ON DELETE CASCADE (Index)"
        int restaurant_id FK "Khóa ngoại trỏ về RESTAURANTS(id) ON DELETE CASCADE (Index)"
        int rating "Điểm đánh giá 1-5 sao"
        string comment "Nội dung bình luận (Nullable)"
        timestamp created_at "Thời điểm tạo đánh giá (UTC)"
        timestamp updated_at "Thời điểm cập nhật đánh giá (UTC)"
    }

    RESTAURANT_REPORTS {
        int id PK "Khóa chính tự tăng"
        int restaurant_id FK "Khóa ngoại trỏ về RESTAURANTS(id) ON DELETE CASCADE (Index)"
        int user_id FK "Khóa ngoại trỏ về USERS(id) ON DELETE SET NULL (Nullable, Index)"
        string user_name "Tên người gửi báo cáo (Nullable)"
        string device_id "Định danh thiết bị gửi báo cáo (Nullable)"
        string client_ip "Địa chỉ IP gửi báo cáo (Nullable)"
        string report_type "Loại báo cáo: CLOSED (Default: CLOSED)"
        string note "Ghi chú chi tiết (Nullable)"
        string status "Trạng thái duyệt: PENDING, APPROVED, REJECTED"
        timestamp created_at "Thời điểm tạo báo cáo (UTC)"
        timestamp resolved_at "Thời điểm xử lý (Nullable)"
        int resolved_by FK "Khóa ngoại trỏ về ADMINS(id) ON DELETE SET NULL (Nullable, Index)"
    }

    PRECOMPUTED_HUB_RESTAURANTS {
        int id PK "Khóa chính tự tăng"
        string hub_code "Mã trung tâm: HVNN, OCEAN_PARK_1 (Index)"
        string hub_name "Tên trung tâm"
        float hub_lat "Vĩ độ trung tâm"
        float hub_lon "Kinh độ trung tâm"
        int restaurant_id FK "Khóa ngoại trỏ về RESTAURANTS(id) ON DELETE CASCADE (Index)"
        float walking_distance_m "Quãng đường đi bộ OSRM (mét)"
        float walking_duration_s "Thời gian đi bộ ước tính (giây)"
        float straight_distance_m "Khoảng cách đường chim bay (mét)"
        int rank_order "Thứ tự sắp xếp gần nhất (Index)"
        boolean is_fallback "Đánh dấu tuyến fallback đường thẳng"
        timestamp created_at "Thời điểm tạo liên kết (UTC)"
    }

    NOTIFICATIONS {
        int id PK "Khóa chính tự tăng"
        string title "Tiêu đề thông báo"
        string message "Nội dung thông báo"
        boolean is_active "Trạng thái kích hoạt (Default: true)"
        timestamp created_at "Thời điểm tạo thông báo (UTC, Index)"
    }

    CONTEXT_RULES {
        int id PK "Khóa chính tự tăng"
        string rule_code UK "Mã luật ngữ cảnh duy nhất (Unique, Index)"
        string rule_name "Tên mô tả luật ngữ cảnh"
        string weather_condition "Điều kiện thời tiết áp dụng"
        float min_temp "Nhiệt độ tối thiểu (độ C)"
        float max_temp "Nhiệt độ tối đa (độ C)"
        string meal_period "Buổi ăn trong ngày"
        string suggested_tags "Mảng từ khóa tags gợi ý ARRAY(Text)"
        string suggested_categories "Danh mục món gợi ý (Nullable)"
        string user_intent "Ý định người dùng tương ứng (Nullable)"
        boolean is_active "Trạng thái kích hoạt (Default: true)"
        timestamp created_at "Thời điểm tạo luật (UTC)"
    }

    SEED_META {
        string key PK "Khóa định danh tác vụ seed"
        int version "Phiên bản dữ liệu seed hiện tại"
        timestamp applied_at "Thời điểm áp dụng gần nhất (UTC)"
    }

    RESTAURANTS ||--o{ DISHES : "offers (1-N, cascade delete)"
    CATEGORIES |o--o{ DISHES : "categorizes (1-N, set null)"
    DISHES ||--o{ DISH_INGREDIENTS : "contains (1-N, cascade delete)"
    INGREDIENTS ||--o{ DISH_INGREDIENTS : "used in (1-N, cascade delete)"
    INGREDIENT_GROUPS |o--o{ INGREDIENTS : "categorizes (1-N, set null)"
    SEASONS |o--o{ INGREDIENTS : "seasonal suitability (1-N, set null)"
    SEASONS |o--o{ WEATHER : "categorizes (1-N, set null)"
    USERS ||--o{ OPINION : "opinions & scores (1-N, cascade delete)"
    CATEGORIES ||--o{ OPINION : "rated by (1-N, cascade delete)"
    USERS ||--o{ FAVOURITE_DISHES : "favourites (1-N, cascade delete)"
    DISHES ||--o{ FAVOURITE_DISHES : "referenced by (1-N, cascade delete)"
    USERS ||--o{ FAVOURITE_RESTAURANTS : "favourites (1-N, cascade delete)"
    RESTAURANTS ||--o{ FAVOURITE_RESTAURANTS : "favourited by (1-N, cascade delete)"
    USERS ||--o{ REVIEWS : "writes (1-N, cascade delete)"
    RESTAURANTS ||--o{ REVIEWS : "reviewed by (1-N, cascade delete)"
    RESTAURANTS ||--o{ RESTAURANT_REPORTS : "reported by (1-N, cascade delete)"
    USERS |o--o{ RESTAURANT_REPORTS : "submits (1-N, set null)"
    ADMINS |o--o{ RESTAURANT_REPORTS : "resolves (1-N, set null)"
    RESTAURANTS ||--o{ PRECOMPUTED_HUB_RESTAURANTS : "located near hub (1-N, cascade delete)"
    CATEGORIES }o..o{ WEATHER : "weather_labels ARRAY(0..14) <-> label (logical)"
    USERS }o..o{ CATEGORIES : "favorite_category_ids ARRAY (logical)"
    MEAL_TYPES }o..o{ DISHES : "meal_types ARRAY (logical)"
    MEAL_TYPES |o..o{ CONTEXT_RULES : "meal_period (logical)"
```
</details>

---

## 3. Từ điển Dữ liệu (Data Dictionary)

### 3.1. Bảng `users` (Khách hàng & Hồ sơ ẩm thực tích hợp)
Model ORM: `server/app/models/user.py` kế thừa `AccountMixin`. Bảng tích hợp thông tin tài khoản xác thực kèm toàn bộ chỉ số thể chất, sở thích ẩm thực và trạng thái khảo sát Onboarding (denormalized 1-1 tối ưu hiệu năng).

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY`, `INDEX` | Định danh người dùng |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE`, `INDEX` | Email đăng nhập |
| `hashed_password` | `VARCHAR(255)` | `NOT NULL` | Mật khẩu băm chuẩn PBKDF2-HMAC-SHA256 |
| `full_name` | `VARCHAR(255)` | `NULLABLE`, Default: `NULL` | Họ tên khách hàng |
| `phone` | `VARCHAR(50)` | `NULLABLE`, Default: `NULL` | Số điện thoại liên hệ |
| `avatar_url` | `VARCHAR(1000)` | `NULLABLE`, Default: `NULL`, `CHECK (ck_users_avatar_url_format)` | URL ảnh đại diện người dùng (`http`/`https`) |
| `height_cm` | `DOUBLE PRECISION` | `NULLABLE`, `CHECK (height_cm BETWEEN 50 AND 260)` | Chiều cao thực khách (cm) |
| `weight_kg` | `DOUBLE PRECISION` | `NULLABLE`, `CHECK (weight_kg BETWEEN 10 AND 500)` | Cân nặng thực khách (kg) |
| `gender` | `VARCHAR(20)` | `NULLABLE`, `male / female / other` | Giới tính |
| `birth_year` | `INTEGER` | `NULLABLE`, `1920 - 2026` | Năm sinh |
| `activity_level` | `VARCHAR(30)` | `NULLABLE`, `sedentary / light / moderate / active` | Mức độ vận động thể chất |
| `target_goal` | `VARCHAR(50)` | `NULLABLE`, `maintain / lose_weight / gain_muscle / eat_healthy` | Mục tiêu dinh dưỡng |
| `favorite_category_ids` | `INTEGER[]` | `NOT NULL`, Default: `'{}'::integer[]` | Mảng ID danh mục món ăn yêu thích |
| `dietary_preferences` | `TEXT[]` | `NOT NULL`, Default: `'{}'::text[]` | Mảng chế độ ăn (eat clean, low-carb, keto, ăn chay...) |
| `spicy_tolerance` | `VARCHAR(20)` | `NULLABLE`, `none / mild / medium / hot` | Khẩu vị ăn cay |
| `allergies` | `TEXT[]` | `NOT NULL`, Default: `'{}'::text[]` | Mảng thành phần dị ứng thực phẩm |
| `budget_range` | `VARCHAR(20)` | `NULLABLE`, `budget / moderate / premium` | Khung chi tiêu ẩm thực |
| `is_onboarded` | `BOOLEAN` | `NOT NULL`, Default: `FALSE` | Trạng thái hoàn thành khảo sát ban đầu |
| `onboarded_at` | `TIMESTAMP WITH TIME ZONE` | `NULLABLE` | Thời điểm hoàn thành khảo sát (UTC) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời gian đăng ký (UTC) |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời gian cập nhật gần nhất (UTC) |

> 💡 **Tính toán động (Virtual Field):**
> Chỉ số **BMI** (`weight_kg / (height_m^2)`) và phân loại **thể trạng** (`underweight`, `normal`, `overweight`, `obese`) được tự động tính toán trực tiếp trong Pydantic schema `UserProfileResponse` ở tầng ứng dụng, giúp đảm bảo tính nhất quán dữ liệu mà không cần thêm cột dư thừa vào CSDL.

---

### 3.2. Bảng `admins` (Quản trị viên hệ thống)
Model ORM: `server/app/models/admin.py`.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY`, `INDEX` | Định danh admin |
| `email` | `VARCHAR(255)` | `NOT NULL`, `UNIQUE`, `INDEX` | Email đăng nhập |
| `hashed_password` | `VARCHAR(255)` | `NOT NULL` | Mật khẩu băm |
| `full_name` | `VARCHAR(255)` | `NULLABLE`, Default: `NULL` | Họ tên admin |
| `is_active` | `BOOLEAN` | `NOT NULL`, Default: `TRUE` | Trạng thái tài khoản |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời gian tạo tài khoản |

---

### 3.3. Bảng `restaurants` (Quán ăn / Điểm bán ẩm thực)
Model ORM: `server/app/models/restaurant.py`.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Định danh quán ăn |
| `name` | `VARCHAR(255)` | `NOT NULL` | Tên quán ăn |
| `address` | `VARCHAR(500)` | `NOT NULL` | Địa chỉ cụ thể |
| `latitude` | `DOUBLE PRECISION` | `NOT NULL`, `CHECK (latitude BETWEEN -90.0 AND 90.0)` | Vĩ độ địa lý WGS84 |
| `longitude` | `DOUBLE PRECISION` | `NOT NULL`, `CHECK (longitude BETWEEN -180.0 AND 180.0)` | Kinh độ địa lý WGS84 |
| `phone` | `VARCHAR(50)` | `NULLABLE`, Default: `NULL` | Số điện thoại quán ăn |
| `description` | `VARCHAR(1000)` | `NULLABLE`, Default: `NULL` | Giới thiệu quán ăn |
| `image_url` | `VARCHAR(1000)` | `NULLABLE`, Default: `NULL` | URL ảnh đại diện quán ăn độc bản |
| `open_time` | `TIME` | `NULLABLE`, Default: `NULL` | Giờ mở cửa (HH:MM) |
| `close_time` | `TIME` | `NULLABLE`, Default: `NULL` | Giờ đóng cửa (HH:MM) |
| `service_licenses` | `TEXT[]` | `NOT NULL`, Default: `'{}'`, `GIN INDEX` | Danh sách giấy phép dịch vụ (ATTP, PCCC, GPKD...) |
| `is_sponsor` | `BOOLEAN` | `NOT NULL`, Default: `FALSE`, `INDEX` | Đánh dấu quán là nhà tài trợ (ưu tiên hiển thị) |
| `rating` | `DOUBLE PRECISION` | `NULLABLE`, Default: `NULL`, `CHECK (0.0..5.0)` | Điểm đánh giá chất lượng quán ăn |
| `admin_rating` | `DOUBLE PRECISION` | `NULLABLE`, Default: `NULL`, `CHECK (0.0..5.0)` | Điểm đánh giá thẩm định của Quản trị viên |
| `seed_rating` | `DOUBLE PRECISION` | `NULLABLE`, Default: `NULL` | Điểm khởi tạo seed bất biến |
| `maps_url` | `TEXT` | `NULLABLE`, Default: `NULL` | Đường dẫn Google Maps của quán ăn |
| `coords_source` | `VARCHAR(50)` | `NULLABLE`, Default: `NULL` | Nguồn dữ liệu tọa độ (place, etc.) |
| `reviews_count` | `INTEGER` | `NOT NULL`, Default: `0`, `CHECK (reviews_count >= 0)` | Số lượng lượt đánh giá |
| `seed_reviews_count` | `INTEGER` | `NOT NULL`, Default: `0` | Số lượt đánh giá khởi tạo seed |
| `closure_reports_count` | `INTEGER` | `NOT NULL`, Default: `0` | Số báo cáo đóng cửa đang chờ xử lý |
| `is_closure_highlighted` | `BOOLEAN` | `NOT NULL`, Default: `FALSE` | Đánh dấu nổi bật cảnh báo đóng cửa |
| `is_open` | `BOOLEAN` | `NULLABLE`, Default: `NULL` | Trạng thái mở cửa hiện thời từ crawler |
| `open_status` | `VARCHAR(100)` | `NULLABLE`, Default: `NULL` | Mô tả trạng thái mở cửa (open / closed) |
| `open_status_raw` | `TEXT` | `NULLABLE`, Default: `NULL` | Chuỗi trạng thái mở cửa gốc |
| `is_active` | `BOOLEAN` | `NOT NULL`, Default: `TRUE` | Trạng thái hoạt động |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Ngày tạo quán |
| `location` | `GEOGRAPHY(POINT, 4326)` | `GENERATED ALWAYS AS (...) STORED`, `SPATIAL INDEX` | Tọa độ PostGIS phục vụ tìm quán lân cận |

---

### 3.4. Bảng `categories` (Nhóm món / Danh mục thực đơn toàn cục)
Model ORM: `server/app/models/category.py`.
Quan hệ: Danh mục toàn cục dùng chung hệ thống (Master Catalog). Món ăn từ bất kỳ quán nào cũng có thể liên kết (`dishes.category_id`).

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính định danh danh mục |
| `name` | `VARCHAR(100)` | `NOT NULL`, `UNIQUE(lower(name))` | Tên nhóm danh mục toàn hệ thống (vd: "Cơm đĩa", "Khai vị", "Đồ uống") |
| `description` | `VARCHAR(500)` | `NULLABLE`, Default: `NULL` | Mô tả nhóm món |
| `display_order` | `INTEGER` | `NOT NULL`, Default: `0` | Thứ tự hiển thị menu |
| `weather_labels` | `INTEGER[]` | `NOT NULL`, Default: `'{}'::integer[]`, `GIN INDEX` | Mảng mã nhãn thời tiết số nguyên `0..14` |
| `is_active` | `BOOLEAN` | `NOT NULL`, Default: `TRUE` | Trạng thái hiển thị danh mục |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời gian tạo danh mục (UTC) |

---

### 3.6. Bảng `dishes` (Món ăn / Thực đơn của Quán)
Model ORM: `server/app/models/dish.py`.
Quan hệ: Thuộc sở hữu của 1 Quán ăn (1 Restaurant - N Dishes), liên kết tùy chọn với 1 Nhóm danh mục (N Dishes - 1 Category).

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính định danh món ăn |
| `restaurant_id` | `INTEGER` | `NOT NULL`, `FK(restaurants.id ON DELETE CASCADE)`, `INDEX` | Quán ăn sở hữu món này |
| `category_id` | `INTEGER` | `NULLABLE`, `FK(categories.id ON DELETE SET NULL)`, `INDEX` | **Khóa ngoại trỏ về `categories.id`**: Nhóm danh mục của món. Khi xóa danh mục, món ăn không bị xóa mà chuyển thành NULL (chưa phân loại). |
| `name` | `VARCHAR(255)` | `NOT NULL` | Tên món ăn (vd: "Cơm tấm sườn nướng") |
| `price` | `DOUBLE PRECISION` / `NUMERIC` | `NOT NULL`, `CHECK (price >= 0)` | Đơn giá món ăn |
| `calories` | `INTEGER` | `NULLABLE`, Default: `NULL`, `CHECK (calories IS NULL OR calories >= 0)` | Lượng năng lượng calo của món ăn (Kcal) |
| `description` | `VARCHAR(1000)` | `NULLABLE`, Default: `NULL` | Giới thiệu, nguyên liệu, hương vị món ăn |
| `image_url` | `VARCHAR(1000)` | `NULLABLE`, Default: `NULL` | Đường dẫn ảnh minh họa món ăn |
| `category` | `VARCHAR(100)` | `NULLABLE`, Default: `NULL`, `INDEX` | Tên nhóm món dạng chuỗi (dự phòng tương thích ngược) |
| `spicy_level` | `SMALLINT` / `INTEGER` | `NOT NULL`, Default: `0`, `CHECK (spicy_level BETWEEN 0 AND 3)` | Mức độ cay: 0-không cay, 1-nhẹ, 2-vừa, 3-rất cay |
| `tags` | `TEXT[]` | `NOT NULL`, Default: `'{}'` | Mảng nhãn đặc tính món ăn (CARS context_rules) |
| `dietary_tags` | `TEXT[]` | `NOT NULL`, Default: `'{}'`, `GIN INDEX` | Mảng chế độ ăn (vd: `['vegetarian', 'vegan', 'halal', 'keto']`) |
| `meal_types` | `TEXT[]` | `NOT NULL`, Default: `'{}'`, `GIN INDEX` | Mảng loại bữa ăn (vd: `['breakfast', 'lunch', 'dinner', 'snack', 'all_day']`) |
| `allergens` | `TEXT[]` | `NOT NULL`, Default: `'{}'`, `GIN INDEX` | Mảng thành phần gây dị ứng thực phẩm (vd: `['peanut', 'seafood', 'dairy']`) |
| `ingredients` | `TEXT[]` | `NOT NULL`, Default: `'{}'`, `GIN INDEX` | Mảng nguyên liệu món ăn (vd: `['Thịt bò', 'Bánh phở', 'Hành lá']`) |
| `main_ingredients` | `TEXT[]` | `NOT NULL`, Default: `'{}'`, `GIN INDEX` | Mảng nguyên liệu chính của món |
| `sub_ingredients` | `TEXT[]` | `NOT NULL`, Default: `'{}'`, `GIN INDEX` | Mảng nguyên liệu phụ của món |
| `is_available` | `BOOLEAN` | `NOT NULL`, Default: `TRUE` | Trạng thái món (còn món / tạm hết món) |
| `best_seller` | `BOOLEAN` | `NOT NULL`, Default: `FALSE` | Đánh dấu món bán chạy / chủ lực của quán (partial index `ix_dishes_restaurant_best_seller`) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời gian tạo món (UTC) |

---

### 3.6b. Bảng `opinion` (Ý kiến, Điểm quan tâm & Tùy chọn Danh Mục của Người dùng)
Model ORM: `server/app/models/opinion.py` (đổi tên từ `option_users`).
Quan hệ: N-N giữa `users` và `categories` (`users ||--o{ opinion`, `categories ||--o{ opinion`), có khóa ngoại `user_id` và `category_id` kèm `ON DELETE CASCADE`, ràng buộc duy nhất `uq_opinion_user_cat (user_id, category_id)`.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính tự tăng |
| `user_id` | `INTEGER` | `NOT NULL`, `FK(users.id ON DELETE CASCADE)`, `INDEX` | Khóa ngoại trỏ về người dùng sở hữu |
| `category_id` | `INTEGER` | `NOT NULL`, `FK(categories.id ON DELETE CASCADE)`, `INDEX` | Khóa ngoại trỏ về danh mục món ăn |
| `hide` | `BOOLEAN` | `NOT NULL`, Default: `FALSE` | Trạng thái ẩn (true: ẩn, false: hiển thị) |
| `score` | `INTEGER` | `NOT NULL`, Default: `0`, `CHECK (score >= 0)` | Điểm quan tâm tích lũy (chọn onboarding = `100`, `+1` mỗi lần ấn món; `>= 100` kích hoạt hiển thị ưu tiên) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời gian tạo (UTC) |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời gian cập nhật gần nhất (UTC) |

---

### 3.7. Bảng `meal_types` (Loại Bữa Ăn)
Model ORM: `server/app/models/meal_type.py`.
Quan hệ: 1 Loại bữa ăn liên kết nhiều Món ăn (`meal_types ||--o{ dishes`, 1-N).

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính tự tăng |
| `code` | `VARCHAR(30)` | `NOT NULL`, `UNIQUE`, `INDEX` | Mã định danh duy nhất (breakfast, lunch, dinner, snack, all_day) |
| `name` | `VARCHAR(100)` | `NOT NULL` | Tên hiển thị (Bữa sáng, Bữa trưa, Bữa tối...) |
| `description` | `VARCHAR(500)` | `NULLABLE`, Default: `NULL` | Mô tả đặc trưng của bữa ăn |
| `start_time` | `TIME` | `NULLABLE`, Default: `NULL` | Giờ bắt đầu gợi ý (vd: 06:00:00) |
| `end_time` | `TIME` | `NULLABLE`, Default: `NULL` | Giờ kết thúc gợi ý (vd: 10:00:00) |
| `sort_order` | `INTEGER` | `NOT NULL`, Default: `0` | Thứ tự ưu tiên hiển thị |
| `is_active` | `BOOLEAN` | `NOT NULL`, Default: `TRUE` | Trạng thái kích hoạt |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời gian tạo (UTC) |

---

### 3.8. Bảng `weather` (Trạng thái Thời tiết - 96,000 Mẫu Quan Trắc Chi Tiết Không Date)
Model ORM: `server/app/models/weather.py`.
Bảng độc lập lưu trữ 96,000 bản ghi điều kiện thời tiết phẳng theo từng giờ (24 giờ x 4,000 mẫu quan trắc 2000-2025, tuyệt đối không lưu trường date) phục vụ gợi ý món ăn và biểu đồ thời tiết.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính tự tăng (1..96000) |
| `season_id` | `INTEGER` | `NULLABLE`, `FK(seasons.id ON DELETE SET NULL)`, `INDEX` | Khóa ngoại trỏ về 4 mùa chuẩn hóa (`seasons.id`: 1: Xuân, 2: Hạ, 3: Thu, 4: Đông) |
| `code` | `VARCHAR(60)` | `NOT NULL`, `UNIQUE`, `INDEX` | Mã định danh thời tiết từng giờ (`SPRING_PATTERN_0001_H00`...) |
| `pattern_code` | `VARCHAR(50)` | `NULLABLE`, `INDEX` | Mã nhóm mẫu gốc (`SPRING_PATTERN_0001` .. `WINTER_PATTERN_1000`) |
| `hour` | `INTEGER` | `NULLABLE`, `INDEX`, CHECK `[0..23]` | Khung giờ quan trắc trong ngày (0 đến 23) |
| `name` | `VARCHAR(255)` | `NOT NULL` | Tên hiển thị trạng thái thời tiết |
| `description` | `TEXT` | `NULLABLE`, Default: `NULL` | Mô tả chi tiết khí tượng |
| `temperature` | `DOUBLE PRECISION` | `NULLABLE`, CHECK `[-50..60]` | Nhiệt độ thời điểm (°C) |
| `humidity` | `DOUBLE PRECISION` | `NULLABLE`, CHECK `[0..100]` | Độ ẩm thời điểm (%) |
| `precipitation`| `DOUBLE PRECISION` | `NOT NULL`, Default: `0.0` | Lượng mưa tại thời điểm (mm) |
| `weather_code` | `INTEGER` | `NOT NULL`, Default: `0` | Mã số điều kiện thời tiết theo WMO |
| `condition` | `VARCHAR(100)` | `NULLABLE`, Default: `NULL` | Tình trạng khí hậu (SUNNY, CLOUDY, RAIN...) |
| `icon` | `VARCHAR(100)` | `NULLABLE`, Default: `NULL` | Tên biểu tượng thời tiết (sunny.svg...) |
| `season` | `VARCHAR(50)` | `NULLABLE`, `INDEX` | Mùa trong năm (`spring`, `summer`, `autumn`, `winter`) |
| `label` | `INTEGER` | `NULLABLE`, `INDEX` | Mã nhãn ngữ cảnh thời tiết tổng hợp (`0..14`) |
| `sort_order` | `INTEGER` | `NOT NULL`, Default: `0` | Thứ tự sắp xếp hiển thị |
| `is_active` | `BOOLEAN` | `NOT NULL`, Default: `TRUE` | Trạng thái kích hoạt |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời gian tạo (UTC) |

---

### 3.8. Bảng `favourite_dishes` (Món ăn yêu thích của User - Pure Junction Table)
Quan hệ:
- 1 User có nhiều món ăn yêu thích (`users ||--o{ favourite_dishes`, 1-N).
- 1 Món ăn có thể được nhiều User yêu thích (`dishes ||--o{ favourite_dishes`, 1-N).
- Bảng trung gian (Junction Table) thuần túy liên kết Người dùng (`users`) với Món ăn (`dishes`). Đã loại bỏ hoàn toàn trường `tag` / `tags` khỏi hệ thống.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính bản ghi món yêu thích |
| `user_id` | `INTEGER` | `NOT NULL`, `FK(users.id ON DELETE CASCADE)`, `INDEX` | **Khóa ngoại trỏ về `users.id`**: Xác định User sở hữu mục yêu thích này. Khi User bị xóa, danh sách yêu thích tự động bị xóa theo. |
| `dish_id` | `INTEGER` | `NOT NULL`, `FK(dishes.id ON DELETE CASCADE)`, `INDEX` | **Khóa ngoại trỏ về `dishes.id`**: Xác định Món ăn được yêu thích (thuộc bảng `dishes`). Khi quán xóa món, các mục yêu thích trỏ đến món này cũng tự động bị xóa. |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm người dùng nhấn yêu thích món |

---

### 3.9. Bảng `seasons` (5 Mùa chuẩn hóa: Xuân - Hạ - Thu - Đông - Quanh năm)
Model ORM: `server/app/models/season.py`.
Bảng chuẩn hóa 5 mùa cố định (`1..5`) làm nguồn sự thật (Single Source of Truth) phân loại thời tiết (`weather`) và mùa nguyên liệu (`ingredients`):

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PRIMARY KEY`, CHECK `[1..5]` | Khóa chính cố định 5 mùa (1: Xuân, 2: Hạ, 3: Thu, 4: Đông, 5: Quanh năm) |
| `code` | `VARCHAR(20)` | `NOT NULL`, `UNIQUE`, `INDEX` | Mã định danh duy nhất (`spring`, `summer`, `autumn`, `winter`, `all_year`) |
| `name` | `VARCHAR(50)` | `NOT NULL` | Tên hiển thị tiếng Việt (`Xuân`, `Hạ`, `Thu`, `Đông`, `Quanh năm`) |
| `description` | `VARCHAR(255)` | `NULLABLE`, Default: `NULL` | Mô tả đặc trưng khí hậu của mùa |
| `start_date` | `VARCHAR(5)` | `NULLABLE`, CHECK `MM-DD` | Ngày bắt đầu chu kỳ mùa lặp hàng năm (`NULL` với `all_year`) |
| `end_date` | `VARCHAR(5)` | `NULLABLE`, CHECK `MM-DD` | Ngày kết thúc chu kỳ mùa lặp hàng năm (`NULL` với `all_year`) |
| `sort_order` | `INTEGER` | `NOT NULL`, Default: `0` | Thứ tự sắp xếp hiển thị (`1..5`) |
| `is_active` | `BOOLEAN` | `NOT NULL`, Default: `TRUE` | Trạng thái kích hoạt |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm tạo bản ghi (UTC) |

---

---

### 3.11. Bảng `ingredient_groups` (Nhóm Danh mục Nguyên liệu F&B)
Model ORM: `server/app/models/ingredient_group.py`.
Bảng chuẩn hóa 10 nhóm nguyên liệu thực phẩm (Hải sản, Thịt gia súc, Thịt gia cầm, Rau củ & Nấm, Sữa & Chế phẩm, Tinh bột & Ngũ cốc, Trứng, Gia vị & Thảo mộc, Đồ uống & Tráng miệng, Khác):

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính tự tăng |
| `name` | `VARCHAR(100)` | `NOT NULL`, `UNIQUE`, `INDEX` | Tên nhóm nguyên liệu duy nhất |
| `description` | `TEXT` | `NULLABLE`, Default: `NULL` | Mô tả chi tiết nhóm nguyên liệu |
| `display_order` | `INTEGER` | `NOT NULL`, Default: `0`, `INDEX` | Thứ tự hiển thị ưu tiên |
| `is_active` | `BOOLEAN` | `NOT NULL`, Default: `TRUE` | Trạng thái kích hoạt nhóm |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm tạo bản ghi (UTC) |

- **Ràng buộc duy nhất:** `uq_ingredient_groups_name`: `UNIQUE (name)`.
- **Quan hệ:** 1 Nhóm nguyên liệu liên kết 0..N Nguyên liệu (`ingredient_groups |o--o{ ingredients`, 1-N).

---

### 3.12. Bảng `ingredients` (Nguyên liệu Thực phẩm Toàn cục - Master Ingredients)
Model ORM: `server/app/models/ingredient.py`.
Bảng danh mục nguyên liệu thực phẩm toàn cục (hơn 190 nguyên liệu thực tế) phục vụ phân tích dị ứng, gợi ý và chuẩn hóa thực đơn:

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính tự tăng |
| `name` | `VARCHAR(100)` | `NOT NULL`, `UNIQUE`, `INDEX` | Tên nguyên liệu thực phẩm duy nhất |
| `description` | `TEXT` | `NULLABLE`, Default: `NULL` | Mô tả, ghi chú dinh dưỡng hoặc nguồn gốc |
| `group_id` | `INTEGER` | `NULLABLE`, `FK(ingredient_groups.id ON DELETE SET NULL)`, `INDEX` | Khóa ngoại trỏ về `ingredient_groups.id`. Khi nhóm bị xóa, nguyên liệu chuyển về NULL. |
| `weather_season_id` | `INTEGER` | `NULLABLE`, `FK(seasons.id ON DELETE SET NULL)`, `CHECK (1..5)`, `INDEX` | Khóa ngoại trỏ về `seasons.id` (`1..4` mùa, `5=Quanh năm`) |
| `allergen_group` | `VARCHAR(100)` | `NULLABLE`, `INDEX` | Nhóm dị ứng thực phẩm (Hải sản, Sữa bò, Đậu phộng, Trứng, Gluten...) |
| `is_active` | `BOOLEAN` | `NOT NULL`, Default: `TRUE` | Trạng thái kích hoạt |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm tạo bản ghi (UTC) |

- **Ràng buộc duy nhất:** `uq_ingredients_name`: `UNIQUE (name)`.
- **Chỉ mục:** `ix_ingredients_group_id`, `ix_ingredients_allergen_group`.
- **Quan hệ:** Thuộc về 0..1 Nhóm (`group`), liên kết 1-N với bảng trung gian `dish_ingredients`.

---

### 3.13. Bảng `dish_ingredients` (Liên kết Nhiều-Nhiều Món ăn - Nguyên liệu)
Model ORM: `server/app/models/ingredient.py` (`DishIngredient`).
Bảng trung gian (Junction Table) giải quyết quan hệ Nhiều-Nhiều (M:N) giữa Món ăn (`dishes`) và Nguyên liệu toàn cục (`ingredients`):

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính bản ghi liên kết |
| `dish_id` | `INTEGER` | `NOT NULL`, `FK(dishes.id ON DELETE CASCADE)`, `INDEX` | Khóa ngoại trỏ về `dishes.id`. Khi xóa món ăn, liên kết tự động bị xóa theo. |
| `ingredient_id` | `INTEGER` | `NOT NULL`, `FK(ingredients.id ON DELETE CASCADE)`, `INDEX` | Khóa ngoại trỏ về `ingredients.id`. Khi xóa nguyên liệu, liên kết tự động bị xóa theo. |
| `is_main` | `BOOLEAN` | `NOT NULL`, Default: `FALSE`, `INDEX` | Đánh dấu nguyên liệu chính (`true`) hay phụ (`false`) của món |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm tạo liên kết (UTC) |

- **Ràng buộc duy nhất:** `uq_dish_ingredient`: `UNIQUE (dish_id, ingredient_id)` đảm bảo mỗi món ăn chỉ chứa 1 nguyên liệu cụ thể một lần duy nhất.
- **Quan hệ:** `dishes ||--o{ dish_ingredients` (1-N) và `ingredients ||--o{ dish_ingredients` (1-N).

### 3.14. Bảng `precomputed_hub_restaurants` (Quán ăn tính sẵn cự ly đi bộ quanh 2 trung tâm)
Model ORM: `server/app/models/hub_preset.py` (`PrecomputedHubRestaurant`).
Bảng lưu trữ danh sách các quán ăn có cự ly đi bộ thực tế $\le 2000\text{m}$ (2.0 km) tính từ 2 trung tâm trọng điểm (HVNN và Vinhomes Ocean Park 1) được tiền tính toán qua OSRM Foot Table API để nạp dữ liệu tức thời 0ms khi mở Mobile App:

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính bản ghi |
| `hub_code` | `VARCHAR(32)` | `NOT NULL`, `INDEX` | Mã định danh trung tâm: `HVNN` hoặc `OCEAN_PARK_1` |
| `hub_name` | `VARCHAR(100)` | `NOT NULL` | Tên trung tâm ('Học viện Nông nghiệp Việt Nam' / 'Vinhomes Ocean Park 1') |
| `hub_lat` | `DOUBLE PRECISION` | `NOT NULL` | Vĩ độ của điểm trung tâm |
| `hub_lon` | `DOUBLE PRECISION` | `NOT NULL` | Kinh độ của điểm trung tâm |
| `restaurant_id` | `INTEGER` | `NOT NULL`, `FK(restaurants.id ON DELETE CASCADE)`, `INDEX` | Khóa ngoại trỏ về `restaurants.id` |
| `walking_distance_m` | `DOUBLE PRECISION` | `NOT NULL` | Quãng đường đi bộ thực tế OSRM Foot Routing (mét, $\le 2000\text{m}$) |
| `walking_duration_s` | `DOUBLE PRECISION` | `NOT NULL` | Thời gian đi bộ ước tính (giây) |
| `straight_distance_m` | `DOUBLE PRECISION` | `NOT NULL` | Khoảng cách đường chim bay Haversine (mét) |
| `rank_order` | `INTEGER` | `NOT NULL`, Default: `1`, `INDEX` | Thứ tự ưu tiên sắp xếp tăng dần theo khoảng cách |
| `is_fallback` | `BOOLEAN` | `NOT NULL`, Default: `FALSE` | Cờ đánh dấu tuyến ước lượng dự phòng khi OSRM bận |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm tính toán & lưu trữ (UTC) |

- **Ràng buộc duy nhất:** `uq_precomputed_hub_restaurant`: `UNIQUE (hub_code, restaurant_id)`.
- **Quan hệ:** `restaurants ||--o{ precomputed_hub_restaurants` (1-N).

---

### 3.15. Bảng `favourite_restaurants` (Quán ăn yêu thích của User)
Model ORM: `server/app/models/favourite_restaurant.py`.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính tự tăng |
| `user_id` | `INTEGER` | `NOT NULL`, `FK(users.id ON DELETE CASCADE)`, `INDEX` | Người dùng yêu thích quán |
| `restaurant_id` | `INTEGER` | `NOT NULL`, `FK(restaurants.id ON DELETE CASCADE)`, `INDEX` | Quán ăn được yêu thích |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm yêu thích (UTC) |

- **Ràng buộc duy nhất:** `uq_user_favourite_restaurant`: `UNIQUE (user_id, restaurant_id)`.

---

### 3.16. Bảng `reviews` (Đánh giá & Bình luận Quán ăn)
Model ORM: `server/app/models/review.py`.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính tự tăng |
| `user_id` | `INTEGER` | `NOT NULL`, `FK(users.id ON DELETE CASCADE)`, `INDEX` | Người dùng viết đánh giá |
| `restaurant_id` | `INTEGER` | `NOT NULL`, `FK(restaurants.id ON DELETE CASCADE)`, `INDEX` | Quán ăn được đánh giá |
| `rating` | `INTEGER` | `NOT NULL`, `CHECK (rating BETWEEN 1 AND 5)` | Điểm đánh giá `1..5` sao |
| `comment` | `VARCHAR(1000)` | `NULLABLE`, Default: `NULL` | Nội dung bình luận |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm tạo đánh giá (UTC) |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm cập nhật (UTC) |

- **Ràng buộc duy nhất:** `uq_review_user_restaurant`: `UNIQUE (user_id, restaurant_id)`.

---

### 3.17. Bảng `restaurant_reports` (Báo cáo Quán ăn đóng cửa / sai thông tin)
Model ORM: `server/app/models/restaurant_report.py`.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính tự tăng |
| `restaurant_id` | `INTEGER` | `NOT NULL`, `FK(restaurants.id ON DELETE CASCADE)`, `INDEX` | Quán ăn bị báo cáo |
| `user_id` | `INTEGER` | `NULLABLE`, `FK(users.id ON DELETE SET NULL)`, `INDEX` | Người dùng gửi báo cáo (nếu đăng nhập) |
| `user_name` | `VARCHAR(255)` | `NULLABLE`, Default: `NULL` | Tên người gửi báo cáo |
| `device_id` | `VARCHAR(100)` | `NULLABLE`, Default: `NULL` | Định danh thiết bị |
| `client_ip` | `VARCHAR(50)` | `NULLABLE`, Default: `NULL` | Địa chỉ IP gửi báo cáo |
| `report_type` | `VARCHAR(50)` | `NOT NULL`, Default: `'CLOSED'` | Loại báo cáo |
| `note` | `TEXT` | `NULLABLE`, Default: `NULL` | Ghi chú chi tiết |
| `status` | `VARCHAR(20)` | `NOT NULL`, Default: `'PENDING'` | Trạng thái duyệt (`PENDING`, `APPROVED`, `REJECTED`) |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm tạo báo cáo (UTC) |
| `resolved_at` | `TIMESTAMP WITH TIME ZONE` | `NULLABLE`, Default: `NULL` | Thời điểm xử lý |
| `resolved_by` | `INTEGER` | `NULLABLE`, `FK(admins.id ON DELETE SET NULL)`, `INDEX` | Admin xử lý báo cáo |

---

### 3.18. Bảng `notifications` (Thông báo Hệ thống)
Model ORM: `server/app/models/notification.py`.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính tự tăng |
| `title` | `VARCHAR(200)` | `NOT NULL` | Tiêu đề thông báo |
| `message` | `TEXT` | `NOT NULL` | Nội dung thông báo |
| `is_active` | `BOOLEAN` | `NOT NULL`, Default: `TRUE` | Trạng thái kích hoạt |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()`, `INDEX` | Thời điểm tạo thông báo (UTC) |

---

### 3.19. Bảng `context_rules` (Ma trận Luật Ngữ cảnh CARS)
Model ORM: `server/app/models/context_rule.py`.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `id` | `SERIAL` / `INTEGER` | `PRIMARY KEY` | Khóa chính tự tăng |
| `rule_code` | `VARCHAR(100)` | `NOT NULL`, `UNIQUE`, `INDEX` | Mã định danh luật ngữ cảnh |
| `rule_name` | `VARCHAR(255)` | `NOT NULL` | Tên luật ngữ cảnh |
| `weather_condition` | `VARCHAR(100)` | `NOT NULL` | Điều kiện thời tiết áp dụng |
| `min_temp` | `DOUBLE PRECISION` | `NOT NULL` | Nhiệt độ tối thiểu (°C) |
| `max_temp` | `DOUBLE PRECISION` | `NOT NULL` | Nhiệt độ tối đa (°C) |
| `meal_period` | `VARCHAR(100)` | `NOT NULL` | Khung giờ / Buổi ăn |
| `suggested_tags` | `TEXT[]` | `NOT NULL`, Default: `'{}'::text[]`, `GIN INDEX` | Mảng từ khóa `tags` gợi ý |
| `suggested_categories` | `VARCHAR(255)` | `NULLABLE`, Default: `NULL` | Nhóm danh mục gợi ý kèm theo |
| `user_intent` | `TEXT` | `NULLABLE`, Default: `NULL` | Ý đồ & tâm lý người dùng |
| `is_active` | `BOOLEAN` | `NOT NULL`, Default: `TRUE` | Cờ kích hoạt luật |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm tạo (UTC) |

---

### 3.20. Bảng `seed_meta` (Theo dõi Phiên bản Seed Dữ liệu)
Model ORM: `server/app/models/seed_meta.py`.

| Cột | Kiểu dữ liệu | Ràng buộc / Mặc định | Ý nghĩa & Mục đích |
| :--- | :--- | :--- | :--- |
| `key` | `VARCHAR(100)` | `PRIMARY KEY` | Khóa định danh tác vụ seed |
| `version` | `INTEGER` | `NOT NULL` | Phiên bản dữ liệu seed hiện tại |
| `applied_at` | `TIMESTAMP WITH TIME ZONE` | `NOT NULL`, Default: `NOW()` | Thời điểm áp dụng gần nhất (UTC) |

---

## 4. Các Ràng buộc & Chỉ mục (Indexes & Constraints)

1. **Ràng buộc kiểm tra hợp lệ tọa độ (Check Constraints):**
   - `ck_restaurant_latitude`: `latitude >= -90.0 AND latitude <= 90.0`
   - `ck_restaurant_longitude`: `longitude >= -180.0 AND longitude <= 180.0`
2. **Ràng buộc kiểm tra giá món ăn, độ cay & calo:**
   - `ck_dish_price`: `price >= 0` (đơn giá món ăn không được phép âm).
   - `ck_dishes_spicy_level`: `spicy_level >= 0 AND spicy_level <= 3`.
   - `ck_dishes_calories_non_negative`: `calories IS NULL OR calories >= 0`.
3. **Khóa ngoại và hành vi Cascade (19 Foreign Keys):**
   - `dishes.restaurant_id` trỏ đến `restaurants.id` với `ON DELETE CASCADE`.
   - `dishes.category_id` trỏ đến `categories.id` với `ON DELETE SET NULL`.
   - `dish_ingredients.dish_id` trỏ đến `dishes.id` với `ON DELETE CASCADE`.
   - `dish_ingredients.ingredient_id` trỏ đến `ingredients.id` với `ON DELETE CASCADE`.
   - `ingredients.group_id` trỏ đến `ingredient_groups.id` với `ON DELETE SET NULL`.
   - `ingredients.weather_season_id` trỏ đến `seasons.id` với `ON DELETE SET NULL`.
   - `weather.season_id` trỏ đến `seasons.id` với `ON DELETE SET NULL`.
   - `opinion.user_id` trỏ đến `users.id` với `ON DELETE CASCADE`.
   - `opinion.category_id` trỏ đến `categories.id` với `ON DELETE CASCADE`.
   - `favourite_dishes.user_id` trỏ đến `users.id` với `ON DELETE CASCADE`.
   - `favourite_dishes.dish_id` trỏ đến `dishes.id` với `ON DELETE CASCADE`.
   - `favourite_restaurants.user_id` trỏ đến `users.id` với `ON DELETE CASCADE`.
   - `favourite_restaurants.restaurant_id` trỏ đến `restaurants.id` với `ON DELETE CASCADE`.
   - `reviews.user_id` trỏ đến `users.id` với `ON DELETE CASCADE`.
   - `reviews.restaurant_id` trỏ đến `restaurants.id` với `ON DELETE CASCADE`.
   - `restaurant_reports.restaurant_id` trỏ đến `restaurants.id` với `ON DELETE CASCADE`.
   - `restaurant_reports.user_id` trỏ đến `users.id` với `ON DELETE SET NULL`.
   - `restaurant_reports.resolved_by` trỏ đến `admins.id` với `ON DELETE SET NULL`.
   - `precomputed_hub_restaurants.restaurant_id` trỏ đến `restaurants.id` với `ON DELETE CASCADE`.
4. **Ràng buộc duy nhất (Unique Constraints):**
   - `uq_opinion_user_cat`: `UNIQUE (user_id, category_id)`.
   - `uq_user_favourite_dish`: `UNIQUE (user_id, dish_id)` đảm bảo mỗi người dùng chỉ yêu thích một món ăn 1 lần (Idempotent).
   - `uq_user_favourite_restaurant`: `UNIQUE (user_id, restaurant_id)`.
   - `uq_review_user_restaurant`: `UNIQUE (user_id, restaurant_id)`.
   - `uq_dish_ingredient`: `UNIQUE (dish_id, ingredient_id)`.
   - `uq_precomputed_hub_restaurant`: `UNIQUE (hub_code, restaurant_id)`.

5. **Chỉ mục tổng hợp & không gian:**
   - `ix_restaurants_lat_lon` trên `(latitude, longitude)`.
   - `idx_restaurants_location` GiST Index trên cột `location`.
6. **Chỉ mục tra cứu món ăn & nhóm món:**
   - `ix_dishes_restaurant_id` trên cột `restaurant_id`.
   - `ix_dishes_restaurant_category` trên `(restaurant_id, category)`.
   - `ix_dishes_ingredients_gin` GIN Index trên mảng `ingredients` (`USING GIN (ingredients)`) giúp tối ưu toán tử lọc nguyên liệu `@>`.
7. **Chỉ mục tra cứu món yêu thích của User:**
   - `ix_favourite_dishes_user_id`: Tối ưu câu lệnh lấy danh sách món yêu thích của 1 user.
   - `ix_favourite_dishes_dish_id`: Tối ưu câu lệnh kiểm tra trạng thái yêu thích của món.
9. **Cột tính toán tự sinh (Stored Generated Column):**
   - Cột `location` được sinh tự động ngay trong PostgreSQL mỗi khi `longitude` hoặc `latitude` được thêm mới hoặc chỉnh sửa:
     ```sql
     ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
     ```

---

## 5. Kịch bản DDL SQL thuần (PostgreSQL Pure SQL Script)

Bạn có thể chạy trực tiếp kịch bản SQL này trên bất kỳ công cụ quản trị PostgreSQL nào (DBeaver, pgAdmin, DataGrip, psql):

```sql
-- 1. Kích hoạt phần mở rộng PostGIS
CREATE EXTENSION IF NOT EXISTS postgis;

-- 2. Bảng users (Tích hợp thông tin tài khoản và hồ sơ thể chất / ẩm thực)
CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) DEFAULT NULL,
    height_cm DOUBLE PRECISION DEFAULT NULL,
    weight_kg DOUBLE PRECISION DEFAULT NULL,
    gender VARCHAR(20) DEFAULT NULL,
    birth_year INTEGER DEFAULT NULL,
    activity_level VARCHAR(30) DEFAULT NULL,
    target_goal VARCHAR(50) DEFAULT NULL,
    favorite_category_ids INTEGER[] NOT NULL DEFAULT '{}',
    dietary_preferences TEXT[] NOT NULL DEFAULT '{}',
    spicy_tolerance VARCHAR(20) DEFAULT NULL,
    allergies TEXT[] NOT NULL DEFAULT '{}',
    budget_range VARCHAR(20) DEFAULT NULL,
    is_onboarded BOOLEAN NOT NULL DEFAULT FALSE,
    onboarded_at TIMESTAMPTZ DEFAULT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_users_height CHECK (height_cm IS NULL OR (height_cm >= 50 AND height_cm <= 260)),
    CONSTRAINT ck_users_weight CHECK (weight_kg IS NULL OR (weight_kg >= 10 AND weight_kg <= 500))
);
CREATE INDEX IF NOT EXISTS ix_users_id ON users (id);
CREATE INDEX IF NOT EXISTS ix_users_email ON users (email);

-- 3. Bảng admins
CREATE TABLE IF NOT EXISTS admins (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    hashed_password VARCHAR(255) NOT NULL,
    full_name VARCHAR(255) DEFAULT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    role_level INTEGER NOT NULL DEFAULT 1
);
CREATE INDEX IF NOT EXISTS ix_admins_id ON admins (id);
CREATE INDEX IF NOT EXISTS ix_admins_email ON admins (email);

-- 4. Bảng restaurants
CREATE TABLE IF NOT EXISTS restaurants (
    id SERIAL PRIMARY KEY,
    name VARCHAR(255) NOT NULL,
    address VARCHAR(500) NOT NULL,
    latitude DOUBLE PRECISION NOT NULL,
    longitude DOUBLE PRECISION NOT NULL,
    phone VARCHAR(50) DEFAULT NULL,
    description VARCHAR(1000) DEFAULT NULL,
    open_time TIME DEFAULT NULL,
    close_time TIME DEFAULT NULL,
    rating DOUBLE PRECISION DEFAULT NULL,
    admin_rating DOUBLE PRECISION DEFAULT NULL,
    maps_url TEXT DEFAULT NULL,
    coords_source VARCHAR(50) DEFAULT NULL,
    reviews_count INTEGER NOT NULL DEFAULT 0,
    is_open BOOLEAN DEFAULT NULL,
    open_status VARCHAR(100) DEFAULT NULL,
    open_status_raw TEXT DEFAULT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    location GEOGRAPHY(POINT, 4326) GENERATED ALWAYS AS (
        ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography
    ) STORED,
    CONSTRAINT ck_restaurant_latitude CHECK (latitude >= -90.0 AND latitude <= 90.0),
    CONSTRAINT ck_restaurant_longitude CHECK (longitude >= -180.0 AND longitude <= 180.0),
    CONSTRAINT ck_restaurant_rating CHECK (rating IS NULL OR (rating >= 0.0 AND rating <= 5.0)),
    CONSTRAINT ck_restaurant_admin_rating CHECK (admin_rating IS NULL OR (admin_rating >= 0.0 AND admin_rating <= 5.0)),
    CONSTRAINT ck_restaurant_reviews_count CHECK (reviews_count >= 0)
);

CREATE INDEX IF NOT EXISTS ix_restaurants_lat_lon ON restaurants (latitude, longitude);
CREATE INDEX IF NOT EXISTS idx_restaurants_location ON restaurants USING GIST (location);

-- 5. Bảng categories (Nhóm danh mục món ăn thuộc quán - Quan hệ 1-N)
CREATE TABLE IF NOT EXISTS categories (
    id SERIAL PRIMARY KEY,
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    name VARCHAR(100) NOT NULL,
    description VARCHAR(500) DEFAULT NULL,
    display_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_restaurant_category_name UNIQUE (restaurant_id, name)
);

CREATE INDEX IF NOT EXISTS ix_categories_restaurant_id ON categories (restaurant_id);

-- 6. Bảng meal_types (Loại bữa ăn)
CREATE TABLE IF NOT EXISTS meal_types (
    id SERIAL PRIMARY KEY,
    code VARCHAR(30) NOT NULL UNIQUE,
    name VARCHAR(100) NOT NULL,
    description VARCHAR(500) DEFAULT NULL,
    start_time TIME DEFAULT NULL,
    end_time TIME DEFAULT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_meal_types_code ON meal_types (code);

-- 6b. Bảng seasons (4 Mùa chuẩn hóa)
CREATE TABLE IF NOT EXISTS seasons (
    id INTEGER PRIMARY KEY,
    code VARCHAR(20) NOT NULL UNIQUE,
    name VARCHAR(50) NOT NULL,
    description VARCHAR(255) DEFAULT NULL,
    start_date VARCHAR(5) DEFAULT NULL,
    end_date VARCHAR(5) DEFAULT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_seasons_id CHECK (id >= 1 AND id <= 4)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_seasons_code ON seasons (code);

-- 7. Bảng weather (Trạng thái thời tiết mở rộng 96,000 mẫu quan trắc phẳng, không date)
CREATE TABLE IF NOT EXISTS weather (
    id SERIAL PRIMARY KEY,
    season_id INTEGER REFERENCES seasons(id) ON DELETE SET NULL,
    code VARCHAR(60) NOT NULL UNIQUE,
    pattern_code VARCHAR(50) DEFAULT NULL,
    hour INTEGER DEFAULT NULL,
    name VARCHAR(255) NOT NULL,
    description TEXT DEFAULT NULL,
    temperature DOUBLE PRECISION DEFAULT NULL,
    humidity DOUBLE PRECISION DEFAULT NULL,
    precipitation DOUBLE PRECISION DEFAULT 0.0,
    weather_code INTEGER DEFAULT 0,
    condition VARCHAR(100) DEFAULT NULL,
    icon VARCHAR(100) DEFAULT NULL,
    season VARCHAR(50) DEFAULT NULL,
    sort_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_weather_temperature_valid CHECK (temperature IS NULL OR (temperature >= -50.0 AND temperature <= 60.0)),
    CONSTRAINT ck_weather_humidity_valid CHECK (humidity IS NULL OR (humidity >= 0.0 AND humidity <= 100.0)),
    CONSTRAINT ck_weather_hour_valid CHECK (hour IS NULL OR (hour >= 0 AND hour <= 23))
);
CREATE INDEX IF NOT EXISTS ix_weather_code ON weather (code);
CREATE INDEX IF NOT EXISTS ix_weather_season_id ON weather (season_id);
CREATE INDEX IF NOT EXISTS ix_weather_pattern_code ON weather (pattern_code);
CREATE INDEX IF NOT EXISTS ix_weather_hour ON weather (hour);
CREATE INDEX IF NOT EXISTS ix_weather_pattern_hour ON weather (pattern_code, hour);
CREATE INDEX IF NOT EXISTS ix_weather_season_temp ON weather (season, temperature);

-- 8. Bảng dishes (Món ăn thuộc quán ăn - Quan hệ 1-N)
CREATE TABLE IF NOT EXISTS dishes (
    id SERIAL PRIMARY KEY,
    restaurant_id INTEGER NOT NULL REFERENCES restaurants(id) ON DELETE CASCADE,
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    meal_type_id INTEGER REFERENCES meal_types(id) ON DELETE SET NULL,
    name VARCHAR(255) NOT NULL,
    price DOUBLE PRECISION NOT NULL,
    description VARCHAR(1000) DEFAULT NULL,
    image_url VARCHAR(1000) DEFAULT NULL,
    category VARCHAR(100) DEFAULT NULL,
    meal_type VARCHAR(20) NOT NULL DEFAULT 'all_day',
    ingredients TEXT[] NOT NULL DEFAULT '{}',
    is_available BOOLEAN NOT NULL DEFAULT TRUE,
    best_seller BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT ck_dish_price CHECK (price >= 0),
    CONSTRAINT ck_dishes_meal_type CHECK (meal_type IN ('breakfast', 'lunch', 'dinner', 'snack', 'all_day'))
);

CREATE INDEX IF NOT EXISTS ix_dishes_restaurant_id ON dishes (restaurant_id);
CREATE INDEX IF NOT EXISTS ix_dishes_category_id ON dishes (category_id);
CREATE INDEX IF NOT EXISTS ix_dishes_meal_type_id ON dishes (meal_type_id);
CREATE INDEX IF NOT EXISTS ix_dishes_restaurant_category ON dishes (restaurant_id, category);
CREATE INDEX IF NOT EXISTS ix_dishes_ingredients_gin ON dishes USING GIN (ingredients);

-- 9. Bảng favourite_dishes (Món ăn yêu thích của User - Pure Junction Table)
CREATE TABLE IF NOT EXISTS favourite_dishes (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    dish_id INTEGER NOT NULL REFERENCES dishes(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_user_favourite_dish UNIQUE (user_id, dish_id)
);

CREATE INDEX IF NOT EXISTS ix_favourite_dishes_user_id ON favourite_dishes (user_id);
CREATE INDEX IF NOT EXISTS ix_favourite_dishes_dish_id ON favourite_dishes (dish_id);

-- 11. Bảng opinion (Ý kiến, điểm quan tâm & tùy chọn danh mục của người dùng)
CREATE TABLE IF NOT EXISTS opinion (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    hide BOOLEAN NOT NULL DEFAULT FALSE,
    score INTEGER NOT NULL DEFAULT 0 CHECK (score >= 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_opinion_user_cat UNIQUE (user_id, category_id)
);

CREATE INDEX IF NOT EXISTS ix_opinion_user_id ON opinion (user_id);
CREATE INDEX IF NOT EXISTS ix_opinion_category_id ON opinion (category_id);
CREATE INDEX IF NOT EXISTS ix_opinion_user_hide ON opinion (user_id, hide);

-- 12. Bảng weather_categories (Liên kết Nhiều-Nhiều Thời tiết - Danh mục món ăn)
CREATE TABLE IF NOT EXISTS weather_categories (
    id SERIAL PRIMARY KEY,
    weather_id INTEGER NOT NULL REFERENCES weather(id) ON DELETE CASCADE,
    category_id INTEGER NOT NULL REFERENCES categories(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_weather_category UNIQUE (weather_id, category_id)
);

CREATE INDEX IF NOT EXISTS ix_weather_categories_weather_id ON weather_categories (weather_id);
CREATE INDEX IF NOT EXISTS ix_weather_categories_category_id ON weather_categories (category_id);
-- 13. Bảng ingredients (Danh mục nguyên liệu toàn cục)
CREATE TABLE IF NOT EXISTS ingredients (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT DEFAULT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_ingredients_name ON ingredients (name);

-- 14. Bảng dish_ingredients (Liên kết Nhiều-Nhiều Món ăn - Nguyên liệu)
CREATE TABLE IF NOT EXISTS dish_ingredients (
    id SERIAL PRIMARY KEY,
    dish_id INTEGER NOT NULL REFERENCES dishes(id) ON DELETE CASCADE,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_dish_ingredient UNIQUE (dish_id, ingredient_id)
);
CREATE INDEX IF NOT EXISTS ix_dish_ingredients_dish_id ON dish_ingredients (dish_id);
CREATE INDEX IF NOT EXISTS ix_dish_ingredients_ingredient_id ON dish_ingredients (ingredient_id);
-- 11. Bảng ingredient_groups (Nhóm nguyên liệu chuẩn F&B)
CREATE TABLE IF NOT EXISTS ingredient_groups (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT DEFAULT NULL,
    display_order INTEGER NOT NULL DEFAULT 0,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_ingredient_groups_display_order ON ingredient_groups (display_order);

-- 12. Bảng ingredients (Nguyên liệu thực phẩm toàn cục)
CREATE TABLE IF NOT EXISTS ingredients (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    description TEXT DEFAULT NULL,
    group_id INTEGER REFERENCES ingredient_groups(id) ON DELETE SET NULL,
    allergen_group VARCHAR(100) DEFAULT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS ix_ingredients_group_id ON ingredients (group_id);
CREATE INDEX IF NOT EXISTS ix_ingredients_allergen_group ON ingredients (allergen_group);

-- 13. Bảng dish_ingredients (Bảng trung gian N-N giữa món ăn và nguyên liệu)
CREATE TABLE IF NOT EXISTS dish_ingredients (
    id SERIAL PRIMARY KEY,
    dish_id INTEGER NOT NULL REFERENCES dishes(id) ON DELETE CASCADE,
    ingredient_id INTEGER NOT NULL REFERENCES ingredients(id) ON DELETE CASCADE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_dish_ingredient UNIQUE (dish_id, ingredient_id)
);
CREATE INDEX IF NOT EXISTS ix_dish_ingredients_dish_id ON dish_ingredients (dish_id);
CREATE INDEX IF NOT EXISTS ix_dish_ingredients_ingredient_id ON dish_ingredients (ingredient_id);
```




