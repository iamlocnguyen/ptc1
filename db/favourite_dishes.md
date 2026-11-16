# favourite_dishes
Mục đích: Bảng liên kết lưu trữ món ăn yêu thích của thực khách.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/favourite_dish.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| user_id | INTEGER | NO | - | FK | user_id |
| dish_id | INTEGER | NO | - | FK | dish_id |
| created_at | DATETIME | NO | <function FavouriteDish.<lambda> at 0x0000015D6F3EB790> | - | created_at |

- Khoá chính: id
- Khoá ngoại: user_id -> users.id, dish_id -> dishes.id
- Unique / Check: không
- Index: ix_favourite_dishes_user_id, ix_favourite_dishes_dish_id
- Quan hệ: users, dishes
- Ghi chú dễ nhầm: Junction table giữa users và dishes.
- Được dùng bởi: server/app/services/favourite_dish_service.py, server/app/api/v1/endpoints/favourite_dishes.py
