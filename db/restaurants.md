# restaurants
Mục đích: Lưu thông tin quán ăn, điểm bán ẩm thực, toạ độ không gian PostGIS, giờ đóng mở, rating và ảnh đại diện.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/restaurant.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| name | VARCHAR(255) | NO | - | - | name |
| name_en | VARCHAR(255) | YES | - | - | name_en |
| address | VARCHAR(500) | NO | - | - | address |
| latitude | FLOAT | NO | - | - | latitude |
| longitude | FLOAT | NO | - | - | longitude |
| phone | VARCHAR(50) | YES | - | - | phone |
| description | VARCHAR(1000) | YES | - | - | description |
| description_en | TEXT | YES | - | - | description_en |
| image_url | VARCHAR(1000) | YES | - | - | image_url |
| open_time | TIME | YES | - | - | open_time |
| close_time | TIME | YES | - | - | close_time |
| service_licenses | ARRAY | NO | - | - | service_licenses |
| is_sponsor | BOOLEAN | NO | False | - | is_sponsor |
| rating | FLOAT | YES | - | - | rating |
| admin_rating | FLOAT | YES | - | - | admin_rating |
| maps_url | TEXT | YES | - | - | maps_url |
| coords_source | VARCHAR(50) | YES | - | - | coords_source |
| reviews_count | INTEGER | NO | - | - | reviews_count |
| is_open | BOOLEAN | YES | - | - | is_open |
| open_status | VARCHAR(100) | YES | - | - | open_status |
| open_status_raw | TEXT | YES | - | - | open_status_raw |
| is_active | BOOLEAN | NO | True | - | is_active |
| created_at | DATETIME | NO | <function Restaurant.<lambda> at 0x0000015D6F33E8B0> | - | created_at |
| location | geography(POINT,4326) | YES | - | - | location |

- Khoá chính: id
- Khoá ngoại: không
- Unique / Check: không
- Index: ix_restaurants_is_sponsor, ix_restaurants_service_licenses_gin, ix_restaurants_lat_lon, idx_restaurants_location
- Quan hệ: không có FK
- Ghi chú dễ nhầm: Cột location kiểu GEOGRAPHY(POINT, 4326) đồng bộ với latitude/longitude. image_url lưu link ảnh quán.
- Được dùng bởi: server/app/services/restaurant_service.py, server/app/api/v1/endpoints/restaurants.py, web/src/components/admin/RestaurantsTab.vue
