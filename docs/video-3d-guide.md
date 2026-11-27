# 🎬 Hướng Dẫn & Kịch Bản Video Demo Sản Phẩm 3D PTC1

> Video Product Demo Full HD (`1920×1080`, `30fps`, `60.0 giây`, 6 cảnh) quay giao diện ứng dụng **PTC1** chạy trên bản DB cô lập (`ptc1_demo`) nhân bản từ dữ liệu thật, kể trọn hành trình từ lúc người mới đăng ký thiết lập sở thích/dị ứng đến dẫn đường tận quán.

---

## 1. Kiến trúc Sản xuất Tự động (2 Pha)

1. **Pha 1 — Quay màn hình ứng dụng thật (`scripts/capture_demo_clips.py`):**
   - Tự động nhân bản `ptc1_db` → `ptc1_demo` (chỉ đụng DB tạm rồi xóa sạch ở `finally`, không làm rác DB gốc), khởi động Backend FastAPI trên cổng cô lập + bản build Flutter Web release (`mobile/build/web`).
   - Thực hiện đăng ký mới (`Minh Anh`), để popup `OnboardingSurveyDialog` 3 tab tự bật chọn thể loại yêu thích, thể trạng BMI/mục tiêu và dị ứng `Sữa bò`; cài đặt bộ lọc an toàn ở tầng mạng Playwright (loại bỏ quán nhạy cảm/kaomoji) và làm nóng cache OSRM trước khi ghi 5 phân cảnh thật ở `30fps` CFR vào `docs/demo-captures/`.
2. **Pha 2 — Sân khấu Điện thoại 3D Studio & Âm thanh (`scripts/build_showcase_video.py`):**
   - Giữ điện thoại 3D trôi liên tục mượt mà bên phải màn hình từ Cảnh 1 → Cảnh 5 (không nhảy cóc trái-phải) rồi mở quạt 3 máy ở Cảnh 6 Outro, nhãn chú thích đa pha đặt ngoài viền máy (`calc(100% + 22px)`).
   - Nhúng font tiếng Việt cục bộ (`BeVietnamPro`, `Nunito`) từ `mobile/assets/fonts/`.
   - Tổng hợp nhạc nền Lo-fi Ambient stereo + SFX chạm kính + chuông chuyển cảnh êm dịu + fade-out hình & âm đồng bộ (`0.9s`), xuất `docs/ptc1_product_demo_3d.mp4` (`H.264 yuv420p tv/bt709` + `AAC 44100Hz stereo` + `+faststart`).

---

## 2. Kịch bản 6 Phân Cảnh (60.0 giây — Một hành trình xuyên suốt)

| Cảnh | Thời lượng | Màn hình app thật | Thông điệp hiển thị |
|---|---|---|---|
| **01 / 06** | `0:00 – 0:13` (13.0s) | `OnboardingSurveyDialog` → `AccountScreen` | **Chọn gu ăn & lọc dị ứng ngay khi vào app** — đăng ký mới tự bật khảo sát 3 tab (`Thể loại → Thể chất → Dị ứng Sữa bò`), lưu xong cập nhật BMI & lọc dị ứng tức thì. |
| **02 / 06** | `0:13 – 0:21.5` (8.5s) | `HomeScreen` | **Mở app là thấy quán hợp gu & thời tiết** — thẻ thời tiết thực tế (`Gia Lâm`), quán đang mở, giá từng món & nhãn `Hợp gu`/`Hợp thời tiết`. |
| **03 / 06** | `0:21.5 – 0:31.5` (10.0s) | `ExploreScreen` + Gacha | **Chuẩn Calo & Lắc chọn quán tức thì** — Top quán & Chuẩn Calo tách biệt không trùng lặp, lắc `"Ăn Gì Cũng Được!"` và chạm `Xem menu`. |
| **04 / 06** | `0:31.5 – 0:40` (8.5s) | `RestaurantDetailScreen` | **Minh bạch Calo, dinh dưỡng & ATTP** — ảnh chuẩn quán Sushi, chứng nhận ATTP/HACCP, thả tim yêu thích, tỷ lệ `Tinh bột · Đạm · Béo` và nguyên liệu từng món. |
| **05 / 06** | `0:40 – 0:54.5` (14.5s) | `MapScreen` | **Lọc 2 km quanh bạn, hiện lộ trình tức thì** — chọn bán kính `2 km`, phương tiện `Xe máy` & xem trọn vẹn tuyến đường OSRM màu xanh suốt 7+ giây. |
| **06 / 06** | `0:54.5 – 1:00` (5.5s) | Hero Outro (3 máy) | **Ăn đúng vị · Hợp thời tiết · Ngay gần bạn** — đóng khung thương hiệu PTC1. |

---

## 3. Lệnh Chạy Lại

```powershell
# 1. Build Flutter Web release (khi UI Mobile có thay đổi)
cd mobile && flutter build web --release --no-tree-shake-icons && cd ..

# 2. Quay lại chuỗi khung hình thật từ app (trên DB cô lập ptc1_demo)
.venv\Scripts\python scripts/capture_demo_clips.py

# 3. Dựng video Product Demo 3D Full HD kèm nhạc & SFX
.venv\Scripts\python -m scripts.build_showcase_video
```

- **Đầu ra chính:** `docs/ptc1_product_demo_3d.mp4`
- **Kiểm thử tự động:** `.venv\Scripts\pytest server/tests/test_build_showcase_video.py -v`
