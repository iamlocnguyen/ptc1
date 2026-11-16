# dishes
Mục đích: Danh sách món ăn thuộc từng quán ăn kèm giá cả, calo, độ cay, vị giác và cảnh báo dị ứng.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/dish.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| restaurant_id | INTEGER | NO | - | FK | restaurant_id |
| name | VARCHAR(255) | NO | - | - | name |
| name_en | VARCHAR(255) | YES | - | - | name_en |
| price | FLOAT | NO | - | - | price |
| calories | INTEGER | YES | - | - | calories |
| description | VARCHAR(1000) | YES | - | - | description |
| description_en | TEXT | YES | - | - | description_en |
| image_url | VARCHAR(1000) | YES | - | - | image_url |
| category_id | INTEGER | YES | - | FK | category_id |
| category | VARCHAR(100) | YES | - | - | category |
| spicy_level | SMALLINT | NO | 0 | - | spicy_level |
| dietary_tags | ARRAY | NO | - | - | dietary_tags |
| meal_types | ARRAY | NO | - | - | meal_types |
| allergens | ARRAY | NO | - | - | allergens |
| ingredients | ARRAY | NO | - | - | ingredients |
| is_available | BOOLEAN | NO | True | - | is_available |
| created_at | DATETIME | NO | <function Dish.<lambda> at 0x0000015D6F361940> | - | created_at |

- Khoá chính: id
- Khoá ngoại: category_id -> categories.id, restaurant_id -> restaurants.id
- Unique / Check: không
- Index: ix_dishes_meal_types_gin, ix_dishes_category_id, ix_dishes_category, ix_dishes_restaurant_id, ix_dishes_ingredients_gin, ix_dishes_allergens_gin, ix_dishes_restaurant_category, ix_dishes_dietary_tags_gin
- Quan hệ: categories, restaurants
- Ghi chú dễ nhầm: restaurant_id và category_id là FK. allergens là mảng cảnh báo dị ứng.
- Được dùng bởi: server/app/services/dish_service.py, server/app/api/v1/endpoints/dishes.py
