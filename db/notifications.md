# notifications
Mục đích: Lưu trữ thông báo hệ thống, khuyến mãi và gợi ý thực đơn tới người dùng.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/notification.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| id | INTEGER | NO | - | PK | id |
| title | VARCHAR(200) | NO | - | - | title |
| message | TEXT | NO | - | - | message |
| is_active | BOOLEAN | NO | True | - | is_active |
| created_at | DATETIME | NO | <function Notification.<lambda> at 0x0000015D6F4900D0> | - | created_at |

- Khoá chính: id
- Khoá ngoại: không
- Unique / Check: không
- Index: ix_notifications_created_at
- Quan hệ: không có FK
- Ghi chú dễ nhầm: user_id có thể null đối với thông báo toàn hệ thống (broadcast).
- Được dùng bởi: server/app/services/notification_service.py, server/app/api/v1/endpoints/notifications.py
