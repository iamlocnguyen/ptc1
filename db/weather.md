# weather
Mục đích: Mẫu quan trắc trạng thái thời tiết, nhiệt độ, độ ẩm và tương quan khí tượng.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/weather.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| code | VARCHAR(60) | NO | - | UNIQUE | code |
| pattern_code | VARCHAR(50) | YES | - | - | pattern_code |
| hour | INTEGER | YES | - | - | hour |
| name | VARCHAR(255) | NO | - | - | name |
| description | TEXT | YES | - | - | description |
| temperature | FLOAT | YES | - | - | temperature |
| humidity | FLOAT | YES | - | - | humidity |
| precipitation | FLOAT | YES | 0.0 | - | precipitation |
| weather_code | INTEGER | YES | 0 | - | weather_code |
| condition | VARCHAR(100) | YES | - | - | condition |
| icon | VARCHAR(100) | YES | - | - | icon |
| season_id | INTEGER | YES | - | FK | season_id |
| season | VARCHAR(50) | YES | - | - | season |
| sort_order | INTEGER | NO | 0 | - | sort_order |
| is_active | BOOLEAN | NO | True | - | is_active |
| created_at | DATETIME | NO | <function Weather.<lambda> at 0x0000015D6F40E670> | - | created_at |

- Khoá chính: id
- Khoá ngoại: season_id -> seasons.id
- Unique / Check: code
- Index: ix_weather_pattern_code, ix_weather_season, ix_weather_hour, ix_weather_season_temp, ix_weather_season_id, ix_weather_code, ix_weather_pattern_hour
- Quan hệ: seasons
- Ghi chú dễ nhầm: Dùng cho thuật toán gợi ý món ăn theo ngữ cảnh thời tiết CARS.
- Được dùng bởi: server/app/services/weather_service.py, server/app/api/v1/endpoints/weather.py
