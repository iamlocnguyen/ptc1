# dish_ingredients
Mục đích: Bảng liên kết Nhiều-Nhiều giữa Món ăn và Nguyên liệu thành phần.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/ingredient.py (DishIngredient)`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| dish_id | INTEGER | NO | - | FK | dish_id |
| ingredient_id | INTEGER | NO | - | FK | ingredient_id |
| created_at | DATETIME | NO | <function DishIngredient.<lambda> at 0x0000015D6F361E50> | - | created_at |

- Khoá chính: id
- Khoá ngoại: ingredient_id -> ingredients.id, dish_id -> dishes.id
- Unique / Check: không
- Index: ix_dish_ingredients_ingredient_id, ix_dish_ingredients_dish_id
- Quan hệ: ingredients, dishes
- Ghi chú dễ nhầm: dish_id và ingredient_id tạo thành khoá chính phức hợp hoặc surrogate key.
- Được dùng bởi: server/app/services/dish_service.py, server/app/services/ingredient_service.py
