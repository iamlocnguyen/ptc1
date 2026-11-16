# meal_types
Mục đích: Loại bữa ăn theo khung giờ trong ngày (Sáng, Trưa, Tối, Đêm).
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/meal_type.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| code | VARCHAR(30) | NO | - | UNIQUE | code |
| name | VARCHAR(100) | NO | - | - | name |
| description | VARCHAR(500) | YES | - | - | description |
| start_time | TIME | YES | - | - | start_time |
| end_time | TIME | YES | - | - | end_time |
| sort_order | INTEGER | NO | 0 | - | sort_order |
| is_active | BOOLEAN | NO | True | - | is_active |
| created_at | DATETIME | NO | <function MealType.<lambda> at 0x0000015D6F3EBEE0> | - | created_at |

- Khoá chính: id
- Khoá ngoại: không
- Unique / Check: code
- Index: ix_meal_types_code
- Quan hệ: không có FK
- Ghi chú dễ nhầm: start_time và end_time định nghĩa khoảng giờ.
- Được dùng bởi: server/app/services/meal_type_service.py, server/app/api/v1/endpoints/meal_types.py
