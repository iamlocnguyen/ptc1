# option_users
Mục đích: Tùy chọn cá nhân hóa ẩn/hiện danh mục món ăn của từng người dùng.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/option_user.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| user_id | INTEGER | NO | - | FK | user_id |
| category_id | INTEGER | NO | - | FK | category_id |
| hide | BOOLEAN | NO | True | - | hide |
| created_at | DATETIME | NO | <function OptionUser.<lambda> at 0x0000015D6F44C8B0> | - | created_at |
| updated_at | DATETIME | NO | <function OptionUser.<lambda> at 0x0000015D6F44CAF0> | - | updated_at |

- Khoá chính: id
- Khoá ngoại: category_id -> categories.id, user_id -> users.id
- Unique / Check: không
- Index: ix_option_users_category_id, ix_option_users_user_id
- Quan hệ: categories, users
- Ghi chú dễ nhầm: is_hidden = true biểu thị danh mục bị người dùng ẩn.
- Được dùng bởi: server/app/services/option_user_service.py, server/app/api/v1/endpoints/options.py
