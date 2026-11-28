# 🎬 Hướng Dẫn & Kịch Bản Video Demo Sản Phẩm 3D PTC1

> Video Product Demo Full HD (`1920×1080`, `30fps`, `60.0 giây`, 6 cảnh) quay giao diện ứng dụng **PTC1** chạy trên bản DB cô lập (`ptc1_demo`) nhân bản từ dữ liệu thật, kể trọn hành trình từ lúc người mới đăng ký thiết lập sở thích/dị ứng đến dẫn đường tận quán.

---

## 1. Kiến trúc Sản xuất Tự động (2 Pha)

1. **Pha 1 — Quay màn hình ứng dụng thật (`scripts/capture_demo_clips.py`):**
   - Tự động nhân bản `ptc1_db` → `ptc1_demo` (chỉ đụng DB tạm rồi xóa sạch ở `finally`, không làm rác DB gốc), khởi động Backend FastAPI trên cổng cô lập + bản build Flutter Web release (`mobile/build/web`).
   - Thực hiện đăng ký mới (`Minh Anh`), để popup `OnboardingSurveyDialog` 3 tab tự bật chọn thể loại yêu thích (`Phở · Cơm · Lẩu`), điền chỉ số cơ thể (`170 cm · 70 kg · BMI 24.2 Thừa cân`), mục tiêu `Giảm cân`, dị ứng `Sữa bò` và ngân sách `Vừa phải (40k–80k)`; cuộn 1 chiều êm ái và nối liền mạch xuyên suốt 1 quán thật (`Dan Dan | Hong Kong BBQ Kitchen` — `★ 4.6`, `ATTP · HACCP`, `280 kcal`, `45.000đ`, `486 m`) từ Gacha `Xem menu →` sang `RestaurantDetailScreen` và `MapScreen` OSRM (`5 phút · 886 m`).
2. **Pha 2 — Sân khấu Điện thoại 3D Studio, Crossfade Kép & Âm thanh Ấm (`scripts/build_showcase_video.py`):**
   - Giữ màn hình điện thoại sáng trong 100% (`FOCUS_DIM_ALPHA = 0.0`, không dìm tối nền `#FAF9F6`), tích hợp **Crossfade màn hình kép** (`#screen-under` giữ `opacity = 1` + `#screen-img` fade `0 → 1` trong `0.36s` kèm `2× requestAnimationFrame`) và mở quạt 3 máy đồng bộ ở Cảnh 6 Outro.
   - Tinh gọn **Feature Proof HUD** bên trái (tối đa 2 pha chính mỗi cảnh ở Cảnh 2–5), bỏ toàn bộ các hộp Loupe `1.0×` nhân bản 3 lần dữ liệu (chỉ bật Loupe duy nhất ở nút nhỏ `Xem menu →` `2.1×`, các vùng còn lại dùng viền vàng `#C88A2E` mảnh trên máy + `#floating-callout`).
   - Nhúng font tiếng Việt cục bộ (`BeVietnamPro`, `Nunito`) từ `mobile/assets/fonts/`.
   - Tổng hợp nhạc nền Rhodes Lo-fi ấm (bồi âm hài + low-pass FIR `2.5 kHz`) + lọc `select_sfx_tap_times` giữ ~10–13 tiếng tick gỗ nhẹ ấm cho các cú chạm chính + fade-out đồng bộ (`0.9s`), xuất `docs/ptc1_product_demo_3d.mp4` (`H.264 yuv420p tv/bt709` + `AAC 44100Hz stereo` + `+faststart`).

---

## 2. Kịch bản 6 Phân Cảnh (60.0 giây — Một hành trình xuyên suốt)

| Cảnh | Thời lượng | Màn hình app thật | Thông điệp hiển thị |
|---|---|---|---|
| **01 / 06** | `0:00 – 0:13` (13.0s) | `OnboardingSurveyDialog` → `AccountScreen` | **Chọn gu ăn & lọc dị ứng ngay khi vào app** — đăng ký mới tự bật khảo sát 3 tab (`Thể loại → Thể chất 170cm/70kg → Dị ứng Sữa bò & 40k–80k`), lưu xong cập nhật `BMI 24.2` & lọc dị ứng sữa tức thì. |
| **02 / 06** | `0:13 – 0:21.5` (8.5s) | `HomeScreen` | **Mở app là thấy quán hợp gu & thời tiết** — thẻ thời tiết thực tế (`19°C · Gia Lâm`), quán đang mở `★ 4.5–4.7`, giá từng món `45k–95k` & nhãn `Hợp gu`. |
| **03 / 06** | `0:21.5 – 0:31.5` (10.0s) | `ExploreScreen` + Gacha | **Chuẩn Calo & Lắc chọn quán tức thì** — Top quán (`★ 4.5–4.7`) & Chuẩn Calo (`420–580 kcal`, sạch 100% món chứa sữa) tách biệt, lắc đúng ngân sách `40k–80k` chốt `Dan Dan (280 kcal · 45.000đ)` và chạm `Xem menu` mở thẳng thực đơn. |
| **04 / 06** | `0:31.5 – 0:40` (8.5s) | `RestaurantDetailScreen` | **Minh bạch Calo, dinh dưỡng & ATTP** — nối liền mạch trang `Dan Dan`, chứng nhận `ATTP · HACCP`, lưu yêu thích với `SnackBar` nổi không che nút đáy, tỷ lệ `Đạm 57% · Tinh bột 15% · Béo 28%` và nguyên liệu thật. |
| **05 / 06** | `0:40 – 0:54.5` (14.5s) | `MapScreen` | **Lọc 2 km quanh bạn, hiện lộ trình tức thì** — bao trọn bộ lọc bán kính `2 km`, chọn `Dan Dan (486 m)` bằng `Xe máy` & xem trọn vẹn tuyến đường OSRM `5 phút (886 m)` suốt 8.2+ giây. |
| **06 / 06** | `0:54.5 – 1:00` (5.5s) | Hero Outro (3 máy) | **Ăn đúng vị · Hợp thời tiết · Ngay gần bạn** — nâng máy chính dứt khoát trước khi mở thẻ thương hiệu đáy, 0% giao cắt khung hình. |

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
