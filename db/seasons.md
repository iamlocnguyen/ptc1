# seasons
Mục đích: Bảng định nghĩa 4 mùa trong năm (Xuân, Hạ, Thu, Đông).
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/season.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| code | VARCHAR(20) | NO | - | UNIQUE | code |
| name | VARCHAR(50) | NO | - | - | name |
| description | VARCHAR(255) | YES | - | - | description |
| start_date | VARCHAR(5) | YES | - | - | start_date |
| end_date | VARCHAR(5) | YES | - | - | end_date |
| sort_order | INTEGER | NO | 0 | - | sort_order |
| is_active | BOOLEAN | NO | True | - | is_active |
| created_at | DATETIME | NO | <function Season.<lambda> at 0x0000015D6F40EF70> | - | created_at |

- Khoá chính: id
- Khoá ngoại: không
- Unique / Check: code
- Index: ix_seasons_code
- Quan hệ: không có FK
- Ghi chú dễ nhầm: start_month, end_month xác định chu kỳ mùa.
- Được dùng bởi: server/app/services/season_service.py, server/app/api/v1/endpoints/seasons.py
