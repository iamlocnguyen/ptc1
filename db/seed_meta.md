# seed_meta
Mục đích: Lưu metadata phiên bản và thời điểm thực thi migration/seeding tự động.
Nguồn: migration/model, chưa đối chiếu DB thật | Cập nhật: 2026-11-16 20:25:36
Model/Repo trong code: `server/app/models/seed_meta.py`

| Cột | Kiểu | Null | Mặc định | Ràng buộc | Ý nghĩa |
|---|---|---|---|---|---|
| key | VARCHAR(100) | NO | - | PK | key |
| version | INTEGER | NO | 1 | - | version |
| applied_at | DATETIME | NO | - | - | applied_at |

- Khoá chính: key
- Khoá ngoại: không
- Unique / Check: không
- Index: ix_seed_meta_key
- Quan hệ: không có FK
- Ghi chú dễ nhầm: Theo dõi trạng thái khởi tạo dữ liệu mẫu.
- Được dùng bởi: server/app/db/init_db.py
