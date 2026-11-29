# 🎬 Hướng Dẫn & Kịch Bản Video Demo Sản Phẩm 3D PTC1 (Mobile)

> Video Product Demo Full HD (`1920×1080`, `30fps`, `84.0 giây`, 8 phân cảnh) quay trực tiếp giao diện ứng dụng **PTC1 Mobile** chạy trên bản CSDL cô lập (`ptc1_demo`) nhân bản từ dữ liệu thật, kể trọn hành trình nhân quả của thực khách từ lúc đăng ký thiết lập hồ sơ dinh dưỡng đến tìm kiếm, lắc chọn quán, xem biểu đồ Donut Macro, lưu sổ tay yêu thích 2 tầng, lịch sử đã xem và dẫn đường vệ tinh tận quán.

---

## 1. Kiến trúc Sản xuất Tự động (2 Pha)

1. **Pha 1 — Quay màn hình ứng dụng thật trên CSDL cô lập (`scripts/capture_demo_clips.py`):**
   - Tự động nhân bản `ptc1_db` → `ptc1_demo`, xác thực kết nối bằng `SELECT current_database() == 'ptc1_demo'` trước khi chạy Backend FastAPI + bản build Flutter Web release (`mobile/build/web`), và xóa sạch `ptc1_demo` ở khối `finally` (không làm bẩn `ptc1_db`).
   - Thực hiện đăng ký mới (`Minh Anh`), mở `OnboardingSurveyDialog` 3 tab với nhịp dừng đọc rõ ràng: chọn nhóm món (`Phở · Cơm · Lẩu`), nhập chỉ số cơ thể (`170 cm · 70 kg · 2003 → BMI 24.2 Thừa cân`, mục tiêu `Giảm cân`), dị ứng `Sữa bò` và ngân sách `Vừa phải (40k–80k)`.
   - Ghi hình đầy đủ **7 luồng tính năng thật** nối liền mạch trên cùng một quán (`Dan Dan | Hong Kong BBQ Kitchen` — `★ 4.6`, `ATTP · HACCP`, `Há cảo tôm tươi 280 kcal · 45.000đ`, `487 m`): `Onboarding` → `Home` (thẻ thời tiết động + dải tag `Ưu tiên: Nóng · Nước · Thanh đạm` + khử trùng lặp thực đơn) → `Search` (Top 5 quán tài trợ + gõ `"Bún"` lọc tức thì) → `Explore & Gacha` (Chuẩn Calo `<= 80k` + lắc 2 nhịp chốt `Dan Dan`) → `RestaurantDetail` (biểu đồ `PieChart` Donut Macro `Đạm 57% · Tinh bột 15% · Béo 28%` + lưu tim món + tab `Đánh giá`) → `Favourites & History` (Yêu thích 2 tầng `Nhà hàng` & `Món ăn` + `Lịch sử đã xem`) → `Map` (áp dụng bán kính `2 km` + đổi `Xe máy` + lộ trình OSRM `5 phút · 886 m` + chuyển lớp `Vệ tinh`).
2. **Pha 2 — Sân khấu Điện thoại 3D Studio & Âm thanh Ấm (`scripts/build_showcase_video.py`):**
   - Phóng lớn khung máy điện thoại (`scale 1.04–1.05`, góc nghiêng phẳng `-2.0°..-3.2°`) và thu gọn thẻ HUD bên trái (`576px`) tập trung giải thích **ý nghĩa tính năng (WHY)** không lặp lại chữ trên màn hình, tắt alpha-blend chuyển cảnh (`crossfade_s = 0.0`) để triệt tiêu 100% bóng mờ chữ giữa 2 màn hình.
   - Giữ màn hình sáng trong (`FOCUS_DIM_ALPHA = 0.0`), bật kính lúp 2D (`2.1×`) đúng lúc chạm nút nhỏ `Xem menu →`, kiểm tra tự động `window.__layoutViolations == []` trên mọi khung hình `1080p`.
   - Tổng hợp nhạc nền Rhodes Lo-fi ấm (`low-pass FIR 2.5 kHz`) + SFX tick gỗ chọn lọc (`select_sfx_tap_times`) + fade-out đồng bộ (`0.9s`), xuất `docs/ptc1_product_demo_3d.mp4` (`H.264 yuv420p tv/bt709` + `AAC 44100Hz stereo` + `+faststart`).

---

## 2. Kịch bản 8 Phân Cảnh (84.0 giây — Hành trình Nhân quả Mobile)

| Cảnh | Thời lượng | Màn hình app thật | Điểm nhấn tính năng |
|---|---|---|---|
| **01 / 08** | `0:00 – 0:13.5` (13.5s) | `OnboardingSurveyDialog` → `AccountScreen` | **Hiểu thể trạng & gu ăn ngay lần đầu** — khảo sát 3 bước (`Phở · Cơm · Lẩu` → `170cm · 70kg · BMI 24.2 · Giảm cân` → chặn `Sữa bò` & trần `40k–80k`), lưu trọn vẹn vào `Hồ sơ dinh dưỡng`. |
| **02 / 08** | `0:13.5 – 0:23.0` (9.5s) | `HomeScreen` | **Đọc thời tiết thực tế để chọn món hợp tiết trời** — thẻ thời tiết kèm dải tag `Ưu tiên: Nóng · Nước · Thanh đạm`, nhãn `Hợp thời tiết` & khử trùng lặp món chủ lực giữa các quán. |
| **03 / 08** | `0:23.0 – 0:31.5` (8.5s) | `SearchScreen` | **Tra cứu tức thì, nổi bật Top 5 tài trợ** — hiển thị ngay `Top 5 quán tài trợ` (`★ 4.8–5.0`) và gõ `"Bún"` lọc tức thì `18` quán phù hợp kèm trạng thái đóng/mở cửa. |
| **04 / 08** | `0:31.5 – 0:42.0` (10.5s) | `ExploreScreen` + Gacha | **Bí ý tưởng? Lắc chọn quán đúng tầm ví** — dải `Chuẩn thể trạng & Calo` nằm gọn dưới `80.000đ` không chứa sữa, lắc 2 nhịp chốt `Dan Dan` và chạm `Xem menu →` (kèm Loupe `2.1×`). |
| **05 / 08** | `0:42.0 – 0:55.0` (13.0s) | `RestaurantDetailScreen` | **Minh bạch biểu đồ Macro, ATTP & Review** — xác thực `ATTP · HACCP`, lưu quán yêu thích (toast nổi vùng đầu không che món), mở sheet `Há cảo tôm tươi 280 kcal` với biểu đồ **Donut Macro** (`Đạm 40g · Tinh bột 10g · Béo 9g`), thả tim lưu món và đọc nhận xét `5★` ở tab `Đánh giá`. |
| **06 / 08** | `0:55.0 – 1:04.5` (9.5s) | `FavouritesScreen` → `UserHistoryScreen` | **Lưu riêng quán & món, tự nhớ lịch sử xem** — kiểm chứng danh sách Yêu thích 2 tầng (`Nhà hàng`: `Dan Dan`, `Món ăn`: `Há cảo tôm tươi`) và mục `Lịch sử đã xem & chỉ đường` tự ghi nhận `Đã xem Dan Dan`. |
| **07 / 08** | `1:04.5 – 1:18.5` (14.0s) | `MapScreen` | **Quét bán kính 2 km, dẫn đường tận cửa quán** — bấm `Áp dụng` bán kính `2 km`, chạm ghim `Dan Dan (~490 m)`, đổi phương tiện sang `Xe máy`, vẽ tuyến đường OSRM `5 phút (886 m)` và bật lớp ảnh `Vệ tinh`. |
| **08 / 08** | `1:18.5 – 1:24.0` (5.5s) | Hero Outro (3 máy) | **Ăn đúng vị · Hợp thời tiết · Ngay gần bạn** — mở quạt 3 màn hình tiêu biểu (Trang chủ · Donut Macro · Dẫn đường Vệ tinh) không giao cắt khung hình. |

---

## 3. Lệnh Chạy Lại

```powershell
# 1. Build Flutter Web release (khi UI Mobile có thay đổi)
cd mobile; flutter build web --release --no-tree-shake-icons; cd ..

# 2. Quay lại chuỗi 7 cảnh thật từ Mobile (trên CSDL cô lập ptc1_demo)
.\.venv\Scripts\python.exe scripts/capture_demo_clips.py

# 3. Kết xuất video Product Demo 3D Full HD 8 cảnh kèm nhạc & SFX
.\.venv\Scripts\python.exe -m scripts.build_showcase_video
```

- **Đầu ra chính:** `docs/ptc1_product_demo_3d.mp4`
- **Kiểm thử tự động:**
  - Backend & Pipeline Video: `.\.venv\Scripts\python.exe -m pytest server/tests/test_build_showcase_video.py server/tests/test_recommendation.py -v`
  - Mobile UI & Donut Macro: `cd mobile; flutter test test/demo_ui_fixes_test.dart`
