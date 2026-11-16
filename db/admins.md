# admins
Mục đích: Lưu tài khoản quản trị viên hệ thống quản lý web admin.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/admin.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| email | VARCHAR(255) | NO | - | UNIQUE | email |
| hashed_password | VARCHAR(255) | NO | - | - | hashed_password |
| full_name | VARCHAR(255) | YES | - | - | full_name |
| is_active | BOOLEAN | NO | True | - | is_active |
| created_at | DATETIME | NO | <function Admin.<lambda> at 0x0000015D6F179820> | - | created_at |

- Khoá chính: id
- Khoá ngoại: không
- Unique / Check: email
- Index: ix_admins_email, ix_admins_id
- Quan hệ: không có FK
- Ghi chú dễ nhầm: Tách biệt hoàn toàn với bảng users để bảo vệ phân quyền tầng CSDL.
- Được dùng bởi: server/app/services/admin_service.py, server/app/api/v1/endpoints/admins.py
