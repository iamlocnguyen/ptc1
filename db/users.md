# users
Mục đích: Lưu tài khoản thực khách, chỉ số thể chất BMI, mục tiêu và sở thích ăn uống tích hợp.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/user.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| email | VARCHAR(255) | NO | - | UNIQUE | email |
| hashed_password | VARCHAR(255) | NO | - | - | hashed_password |
| full_name | VARCHAR(255) | YES | - | - | full_name |
| created_at | DATETIME | NO | <function AccountMixin.<lambda> at 0x0000015D6F1795E0> | - | created_at |
| phone | VARCHAR(50) | YES | - | - | phone |
| height_cm | FLOAT | YES | - | - | height_cm |
| weight_kg | FLOAT | YES | - | - | weight_kg |
| gender | VARCHAR(20) | YES | - | - | gender |
| birth_year | INTEGER | YES | - | - | birth_year |
| activity_level | VARCHAR(30) | YES | - | - | activity_level |
| target_goal | VARCHAR(50) | YES | - | - | target_goal |
| favorite_category_ids | ARRAY | NO | - | - | favorite_category_ids |
| dietary_preferences | ARRAY | NO | - | - | dietary_preferences |
| spicy_tolerance | VARCHAR(20) | YES | - | - | spicy_tolerance |
| allergies | ARRAY | NO | - | - | allergies |
| budget_range | VARCHAR(20) | YES | - | - | budget_range |
| is_onboarded | BOOLEAN | NO | False | - | is_onboarded |
| onboarded_at | DATETIME | YES | - | - | onboarded_at |
| updated_at | DATETIME | NO | <function User.<lambda> at 0x0000015D6F13C9D0> | - | updated_at |

- Khoá chính: id
- Khoá ngoại: không
- Unique / Check: email
- Index: ix_users_id, ix_users_email
- Quan hệ: không có FK
- Ghi chú dễ nhầm: Kế thừa AccountMixin (email, hashed_password). height_cm, weight_kg phục vụ tính BMI.
- Được dùng bởi: server/app/services/user_service.py, server/app/services/auth_service.py, server/app/api/v1/endpoints/users.py
