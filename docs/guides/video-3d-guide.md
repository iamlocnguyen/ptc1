# 🎬 Hướng Dẫn & Kịch Bản Video Demo Sản Phẩm 3D PTC1 (Mobile)

> Video Product Demo Full HD (`1920×1080`, `30fps`, `84.0 giây`, 8 phân cảnh) quay trực tiếp giao diện ứng dụng **PTC1 Mobile** chạy trên bản CSDL cô lập (`ptc1_demo`) nhân bản từ dữ liệu thật, kể trọn hành trình nhân quả của thực khách từ lúc đăng ký thiết lập hồ sơ dinh dưỡng đến tìm kiếm, lắc chọn quán, xem biểu đồ Donut Macro, lưu sổ tay yêu thích 2 tầng, lịch sử đã xem và dẫn đường vệ tinh tận quán.

---

## 1. Kiến trúc Sản xuất Tự động (2 Pha)

1. **Pha 1 — Quay màn hình ứng dụng thật trên CSDL cô lập (`scripts/media/capture_demo_clips.py`):**
   - Tự động nhân bản `ptc1_db` → `ptc1_demo`, xác thực kết nối bằng `SELECT current_database() == 'ptc1_demo'`, nạp song song toàn bộ ảnh hợp lệ (kiểm tra magic bytes) vào bộ nhớ đệm Playwright (`page.route`) để triệt tiêu ô ảnh trống, làm sạch hậu tố persona trong ngoặc và khử trùng lặp ảnh đại diện quán theo chữ ký byte + slug mẫu món chỉ trên `ptc1_demo`, chạy Backend FastAPI + bản build Flutter Web release (`mobile/build/web`) tại mốc giờ tối `19:30`, và xóa sạch `ptc1_demo` ở khối `finally` (ghi log rõ ràng nếu dọn dẹp lỗi, không làm bẩn `ptc1_db`).
   - Thực hiện đăng ký mới (`Minh Anh`), mở `OnboardingSurveyDialog` 3 tab với nhịp dừng đọc rõ ràng: chọn nhóm món (`Phở · Cơm · Lẩu`), nhập chỉ số cơ thể (`170 cm · 70 kg · 2003 → BMI 24.2 Thừa cân`, mục tiêu `Giảm cân`), chọn mức độ cay (`Cay nhẹ`) và chặn dị ứng `Sữa`.
   - Ghi hình đầy đủ **7 luồng tính năng thật** nối liền mạch (`Dan Dan | Hong Kong BBQ Kitchen` — `★ 4.6`, `ATTP · HACCP`, `Há cảo tôm tươi hấp xửng tre 280 kcal · 45.000đ`, và `Trạm Tea & Coffee` — `750 m · 3 phút · 1,1 km` trên bản đồ): `Onboarding` → `Home` (thẻ bầu trời đêm `19:30 · 16°C Trời nhiều mây` tự động, không còn chuông thông báo, 100% ảnh món thật) → `Search` (lưới 10 nhóm thể loại + gõ `"Bún"` lọc tức thì `18` quán) → `Explore & Gacha` (Chuẩn Calo `<= 80k` + lắc 2 nhịp chốt `Dan Dan · Há cảo 45.000đ`) → `RestaurantDetail` (biểu đồ `PieChart` Donut Macro `Đạm 57% · Tinh bột 15% · Béo 28%` + lưu tim món + cuộn xem ảnh minh chứng chứng chỉ `ATTP · HACCP` WebP thật dưới thực đơn + tab `Đánh giá`) → `Favourites & History` (Yêu thích 2 tầng `Nhà hàng` & `Món ăn` từ `AccountScreen` mới + `Lịch sử đã xem` đồng bộ `19:30`) → `Map` (áp dụng bán kính `2 km` + đổi `Xe máy` + lộ trình OSRM `3 phút · 1,1 km` tới `Trạm Tea & Coffee` + nút `Bắt đầu` + chuyển lớp `Vệ tinh`).
2. **Pha 2 — Sân khấu Điện thoại 3D Studio & Âm thanh Ấm (`scripts/media/build_showcase_video.py`):**
   - Phóng lớn khung máy điện thoại (`scale 1.04–1.05`, góc nghiêng phẳng `-2.0°..-3.2°`), đồng bộ đồng hồ status bar (`19:30`) từ `manifest.json` và thu gọn thẻ HUD bên trái (`576px`) tập trung giải thích **ý nghĩa tính năng (WHY)** không lặp lại chữ trên màn hình, tắt alpha-blend chuyển cảnh (`crossfade_s = 0.0`) để triệt tiêu 100% bóng mờ chữ giữa 2 màn hình.
   - Giữ màn hình sáng trong (`FOCUS_DIM_ALPHA = 0.0`), bật kính lúp 2D (`2.1×`) đúng lúc chạm nút nhỏ `Xem menu →`, kiểm tra tự động `window.__layoutViolations == []` trên mọi khung hình `1080p`.
   - Tổng hợp nhạc nền Rhodes Lo-fi ấm (`low-pass FIR 2.5 kHz`) + SFX tick gỗ chọn lọc (`select_sfx_tap_times`) + fade-out đồng bộ (`0.9s`), xuất `docs/media/ptc1_product_demo_3d.mp4` (`H.264 yuv420p tv/bt709` + `AAC 44100Hz stereo` + `+faststart`).

---

## 2. Kịch bản 8 Phân Cảnh (84.0 giây — Hành trình Nhân quả Mobile)

| Cảnh | Thời lượng | Màn hình app thật | Điểm nhấn tính năng |
|---|---|---|---|
| **01 / 08** | `0:00 – 0:13.5` (13.5s) | `OnboardingSurveyDialog` → `AccountScreen` | **Hiểu thể trạng & gu ăn ngay lần đầu** — khảo sát 3 bước (`Phở · Cơm · Lẩu` → `170cm · 70kg · BMI 24.2 · Giảm cân` → độ cay `Cay nhẹ` & chặn dị ứng `Sữa`), lưu trọn vẹn vào `Hồ sơ dinh dưỡng` (`BMI 24.2 · 1931 kcal/ngày`). |
| **02 / 08** | `0:13.5 – 0:23.0` (9.5s) | `HomeScreen` | **Thẻ bầu trời đêm thực tế & Gợi ý mở cửa tối** — tự động chuyển giao diện `19:30 · 16°C Nhiều mây` tại Gia Lâm (không còn chuông thông báo), ưu tiên quán đang mở cửa kèm **2 món nổi bật ảnh thật / quán**. |
| **03 / 08** | `0:23.0 – 0:31.5` (8.5s) | `SearchScreen` | **Tra cứu tức thì qua 10 nhóm thể loại** — hiển thị lưới `10 nhóm thể loại` dễ chạm 1 tay và gõ `"Bún"` lọc tức thì `18` quán phù hợp kèm khoảng cách thực tế & trạng thái đóng/mở cửa. |
| **04 / 08** | `0:31.5 – 0:42.0` (10.5s) | `ExploreScreen` + Gacha | **Bí ý tưởng? Lắc chọn quán đúng tầm ví** — dải `Chuẩn thể trạng & Calo` nằm gọn dưới `80.000đ` không chứa sữa, lắc 2 nhịp chốt `Dan Dan · Há cảo 45.000đ` và chạm `Xem menu →` (kèm Loupe `2.2×`). |
| **05 / 08** | `0:42.0 – 0:56.5` (14.5s) | `RestaurantDetailScreen` | **Minh bạch Macro, ảnh giấy phép & Review** — xác thực `ATTP · HACCP`, lưu quán yêu thích, mở sheet `Há cảo tôm tươi 280 kcal` với biểu đồ **Donut Macro** (`Đạm 40g · Tinh bột 10g · Béo 9g`), thả tim lưu món, cuộn xem trực tiếp **ảnh minh chứng giấy phép `ATTP · HACCP`** dưới thực đơn và đọc nhận xét `5★` ở tab `Đánh giá`. |
| **06 / 08** | `0:56.5 – 1:06.0` (9.5s) | `FavouritesScreen` → `UserHistoryScreen` | **Lưu riêng quán & món, tự nhớ lịch sử xem** — kiểm chứng danh sách Yêu thích 2 tầng (`Nhà hàng`: `Dan Dan`, `Món ăn`: `Há cảo tôm tươi`) và mục `Lịch sử đã xem & chỉ đường` tự ghi nhận `Đã xem Dan Dan` lúc `19:30`. |
| **07 / 08** | `1:06.0 – 1:18.5` (12.5s) | `MapScreen` | **Quét bán kính 2 km, dẫn đường tận cửa quán** — bấm `Áp dụng` bán kính `2 km`, chạm ghim `Trạm Tea & Coffee (750 m)`, đổi phương tiện sang `Xe máy`, vẽ tuyến đường OSRM `3 phút (1,1 km)` kèm nút `Bắt đầu` và bật lớp ảnh `Vệ tinh`. |
| **08 / 08** | `1:18.5 – 1:24.0` (5.5s) | Hero Outro (3 máy) | **Ăn đúng vị · Hợp thời tiết · Ngay gần bạn** — mở quạt 3 màn hình tiêu biểu (Donut Macro · Trang chủ Đêm · Dẫn đường Vệ tinh) không giao cắt khung hình. |

---

## 3. Lệnh Chạy Lại

```powershell
# 1. Build Flutter Web release (khi UI Mobile có thay đổi, tắt PWA service worker cache)
& .\scripts\env\env.ps1; Push-Location mobile; ..\evn\flutter\bin\flutter.bat build web --release --no-tree-shake-icons --pwa-strategy=none; Pop-Location

# 2. Khởi động PostgreSQL portable và quay chuỗi 7 cảnh thật từ Mobile (trên CSDL cô lập ptc1_demo)
.\scripts\env\pg_ctl.cmd start
.\evn\venv\Scripts\python.exe -m scripts.media.capture_demo_clips

# 3. Kết xuất video Product Demo 3D Full HD 8 cảnh kèm nhạc & SFX
.\evn\venv\Scripts\python.exe -m scripts.media.build_showcase_video

# 4. Đồng bộ gói bàn giao Handover (khớp SHA-256 sang drive/Nhóm 30 - Food Map App/Handover/)
.\evn\venv\Scripts\python.exe -m scripts.reports.build_handover_package
```

- **Đầu ra chính:** `docs/media/ptc1_product_demo_3d.mp4`
- **Kiểm thử tự động:**
  - Backend & Pipeline Video: `.\evn\venv\Scripts\python.exe -m pytest --noconftest server/tests/test_build_showcase_video.py server/tests/test_repo_layout.py -q`
  - Mobile UI & Donut Macro: `cd mobile; ..\evn\flutter\bin\flutter.bat test test/demo_ui_fixes_test.dart`
