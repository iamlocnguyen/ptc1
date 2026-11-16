# categories
Mục đích: Danh mục thể loại món ăn toàn cục (Món Việt, Lẩu, Nướng, Trà sữa...).
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/category.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| name | VARCHAR(100) | NO | - | - | name |
| description | VARCHAR(500) | YES | - | - | description |
| display_order | INTEGER | NO | 0 | - | display_order |
| is_active | BOOLEAN | NO | True | - | is_active |
| created_at | DATETIME | NO | <function Category.<lambda> at 0x0000015D6F33ED30> | - | created_at |

- Khoá chính: id
- Khoá ngoại: không
- Unique / Check: không
- Index: uq_categories_name_lower
- Quan hệ: không có FK
- Ghi chú dễ nhầm: name_en dùng cho hiển thị đa ngôn ngữ.
- Được dùng bởi: server/app/services/category_service.py, server/app/api/v1/endpoints/categories.py
