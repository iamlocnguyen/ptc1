# Database Schema Overview - PTC1
Loại DB: PostgreSQL 14 + PostGIS 3.6.1
Cập nhật: 2026-11-16 20:25:36
Nguồn: Model ORM SQLModel/SQLAlchemy (`server/app/models/`) & DDL Patches (`server/app/db/init_db.py`).

## Danh sách bảng (16 bảng)
- [admins](admins.md): Lưu tài khoản quản trị viên hệ thống quản lý web admin.
- [categories](categories.md): Danh mục thể loại món ăn toàn cục (Món Việt, Lẩu, Nướng, Trà sữa...).
- [dish_ingredients](dish_ingredients.md): Bảng liên kết Nhiều-Nhiều giữa Món ăn và Nguyên liệu thành phần.
- [dishes](dishes.md): Danh sách món ăn thuộc từng quán ăn kèm giá cả, calo, độ cay, vị giác và cảnh báo dị ứng.
- [favourite_dishes](favourite_dishes.md): Bảng liên kết lưu trữ món ăn yêu thích của thực khách.
- [ingredient_groups](ingredient_groups.md): Nhóm nguyên liệu chuẩn F&B (Hải sản, Thịt bò, Gia vị...) và ánh xạ nhóm dị ứng.
- [ingredients](ingredients.md): Master pool nguyên liệu ẩm thực thực tế.
- [meal_types](meal_types.md): Loại bữa ăn theo khung giờ trong ngày (Sáng, Trưa, Tối, Đêm).
- [notifications](notifications.md): Lưu trữ thông báo hệ thống, khuyến mãi và gợi ý thực đơn tới người dùng.
- [option_users](option_users.md): Tùy chọn cá nhân hóa ẩn/hiện danh mục món ăn của từng người dùng.
- [restaurants](restaurants.md): Lưu thông tin quán ăn, điểm bán ẩm thực, toạ độ không gian PostGIS, giờ đóng mở, rating và ảnh đại diện.
- [seasons](seasons.md): Bảng định nghĩa 4 mùa trong năm (Xuân, Hạ, Thu, Đông).
- [seed_meta](seed_meta.md): Lưu metadata phiên bản và thời điểm thực thi migration/seeding tự động.
- [users](users.md): Lưu tài khoản thực khách, chỉ số thể chất BMI, mục tiêu và sở thích ăn uống tích hợp.
- [weather](weather.md): Mẫu quan trắc trạng thái thời tiết, nhiệt độ, độ ẩm và tương quan khí tượng.
- [weather_categories](weather_categories.md): Bảng liên kết Nhiều-Nhiều giữa điều kiện thời tiết và danh mục món ăn phù hợp.

## Sơ đồ quan hệ FK
```
users (id)
  |--< option_users (user_id)
  |--< favourite_dishes (user_id)
  |--< notifications (user_id)

restaurants (id)
  |--< dishes (restaurant_id)

categories (id)
  |--< dishes (category_id)
  |--< weather_categories (category_id)
  |--< option_users (category_id)

dishes (id)
  |--< favourite_dishes (dish_id)
  |--< dish_ingredients (dish_id)

ingredient_groups (id)
  |--< ingredients (group_id)

ingredients (id)
  |--< dish_ingredients (ingredient_id)

weather (id)
  |--< weather_categories (weather_id)
```
