# 🎬 Hướng Dẫn & Kịch Bản Video Demo Sản Phẩm 3D PTC1

> Video Product Demo Full HD (`1920×1080`, `30fps`, `50.0 giây`, 6 cảnh) quay giao diện ứng dụng **PTC1** chạy dữ liệu thật trong sân khấu điện thoại 3D studio liền mạch một phía, kể trọn hành trình từ cá nhân hóa thể trạng đến dẫn đường tận quán.

---

## 1. Kiến trúc Sản xuất Tự động (2 Pha)

1. **Pha 1 — Quay màn hình ứng dụng thật (`scripts/capture_demo_clips.py`):**
   - Khởi động Backend FastAPI (`uvicorn` port `8001` kết nối PostgreSQL local) + bản build Flutter Web release (`mobile/build/web`).
   - Tự động đăng nhập tài khoản demo (`user@example.com`), cài đặt bộ lọc an toàn ở tầng mạng Playwright (chỉ giữ quán sạch, loại bỏ quán nhạy cảm/kaomoji mà không thay đổi CSDL), dùng CDP `Page.startScreencast` ghi 5 phân cảnh thật ở `30fps` CFR vào `docs/demo-captures/`.
2. **Pha 2 — Sân khấu Điện thoại 3D Studio & Âm thanh (`scripts/build_showcase_video.py`):**
   - Giữ điện thoại 3D trôi liên tục mượt mà bên phải màn hình từ Cảnh 1 → Cảnh 5 (không nhảy cóc trái-phải) rồi mở quạt 3 máy ở Cảnh 6 Outro, nhãn chú thích đa pha đặt ngoài viền máy (`calc(100% + 22px)`).
   - Nhúng font tiếng Việt cục bộ (`BeVietnamPro`, `Nunito`) từ `mobile/assets/fonts/`.
   - Tổng hợp nhạc nền Lo-fi Ambient stereo + SFX chạm kính + chuông chuyển cảnh êm dịu + fade-out hình & âm đồng bộ (`0.9s`), xuất `docs/ptc1_product_demo_3d.mp4` (`H.264 yuv420p tv/bt709` + `AAC 44100Hz stereo` + `+faststart`).

---

## 2. Kịch bản 6 Phân Cảnh (50.0 giây — Một hành trình xuyên suốt)

| Cảnh | Thời lượng | Màn hình app thật | Thông điệp hiển thị |
|---|---|---|---|
| **01 / 06** | `0:00 – 0:07` (7.0s) | `AccountScreen` | **Hiểu rõ thể trạng & khẩu vị của bạn** — BMI, mục tiêu giảm cân & lọc dị ứng cá nhân hóa. |
| **02 / 06** | `0:07 – 0:15.5` (8.5s) | `HomeScreen` | **Mở app là thấy món hợp thời tiết** — thẻ thời tiết thực tế (`Gia Lâm`), quán đang mở & nhãn `Hợp thời tiết`. |
| **03 / 06** | `0:15.5 – 0:25.5` (10.0s) | `ExploreScreen` + Gacha | **Chuẩn Calo & Lắc chọn quán tức thì** — gợi ý đúng mức Calo mục tiêu & vòng quay `"Ăn Gì Cũng Được!"` sạch đẹp. |
| **04 / 06** | `0:25.5 – 0:34` (8.5s) | `RestaurantDetailScreen` | **Minh bạch Calo, dinh dưỡng & ATTP** — chứng nhận ATTP/HACCP, tỷ lệ `Tinh bột · Đạm · Béo` và nguyên liệu từng món. |
| **05 / 06** | `0:34 – 0:45` (11.0s) | `MapScreen` | **Lọc 2 km quanh bạn, dẫn lộ trình ngay** — chọn bán kính `1–20 km`, phương tiện `Xe máy` & lộ trình chỉ đường trực tiếp. |
| **06 / 06** | `0:45 – 0:50` (5.0s) | Hero Outro (3 máy) | **Ăn đúng vị · Hợp thời tiết · Ngay gần bạn** — đóng khung thương hiệu PTC1. |

---

## 3. Lệnh Chạy Lại

```powershell
# 1. Build Flutter Web release (khi UI Mobile có thay đổi)
cd mobile && flutter build web --release --no-tree-shake-icons && cd ..

# 2. Quay lại chuỗi khung hình thật từ app
.venv\Scripts\python scripts/capture_demo_clips.py

# 3. Dựng video Product Demo 3D Full HD kèm nhạc & SFX
.venv\Scripts\python -m scripts.build_showcase_video
```

- **Đầu ra chính:** `docs/ptc1_product_demo_3d.mp4`
- **Kiểm thử tự động:** `.venv\Scripts\pytest server/tests/test_build_showcase_video.py -v`
