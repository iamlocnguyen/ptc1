# weather_categories
Mục đích: Bảng liên kết Nhiều-Nhiều giữa điều kiện thời tiết và danh mục món ăn phù hợp.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/weather_category.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| weather_id | INTEGER | NO | - | FK | weather_id |
| category_id | INTEGER | NO | - | FK | category_id |
| created_at | DATETIME | NO | <function WeatherCategory.<lambda> at 0x0000015D6F46B310> | - | created_at |

- Khoá chính: id
- Khoá ngoại: category_id -> categories.id, weather_id -> weather.id
- Unique / Check: không
- Index: ix_weather_categories_category_id, ix_weather_categories_weather_id
- Quan hệ: categories, weather
- Ghi chú dễ nhầm: Quy định luật gợi ý món ăn theo trời nắng, mưa, lạnh, nóng.
- Được dùng bởi: server/app/services/weather_category_service.py
