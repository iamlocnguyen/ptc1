# ingredient_groups
Mục đích: Nhóm nguyên liệu chuẩn F&B (Hải sản, Thịt bò, Gia vị...) và ánh xạ nhóm dị ứng.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/ingredient_group.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| name | VARCHAR(100) | NO | - | UNIQUE | name |
| description | TEXT | YES | - | - | description |
| display_order | INTEGER | NO | 0 | - | display_order |
| is_active | BOOLEAN | NO | True | - | is_active |
| created_at | DATETIME | NO | <function IngredientGroup.<lambda> at 0x0000015D6F3A2F70> | - | created_at |

- Khoá chính: id
- Khoá ngoại: không
- Unique / Check: name
- Index: ix_ingredient_groups_name
- Quan hệ: không có FK
- Ghi chú dễ nhầm: allergen_group ánh xạ trực tiếp vào bộ lọc CARS loại trừ món dị ứng.
- Được dùng bởi: server/app/services/ingredient_service.py, server/app/api/v1/endpoints/ingredient_groups.py
