# ingredients
Mục đích: Master pool nguyên liệu ẩm thực thực tế.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/ingredient.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| name | VARCHAR(100) | NO | - | UNIQUE | name |
| description | TEXT | YES | - | - | description |
| group_id | INTEGER | YES | - | FK | group_id |
| allergen_group | VARCHAR(100) | YES | - | - | allergen_group |
| is_active | BOOLEAN | NO | True | - | is_active |
| created_at | DATETIME | NO | <function Ingredient.<lambda> at 0x0000015D6F3A2790> | - | created_at |

- Khoá chính: id
- Khoá ngoại: group_id -> ingredient_groups.id
- Unique / Check: name
- Index: ix_ingredients_name, ix_ingredients_group_id, ix_ingredients_allergen_group
- Quan hệ: ingredient_groups
- Ghi chú dễ nhầm: FK group_id trỏ tới ingredient_groups.
- Được dùng bởi: server/app/services/ingredient_service.py, server/app/api/v1/endpoints/ingredients.py
