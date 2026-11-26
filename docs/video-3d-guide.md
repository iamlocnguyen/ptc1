# 🎬 Hướng Dẫn & Kịch Bản Video Demo Sản Phẩm 3D PTC1

> Video Product Demo Full HD (`1920×1080`, `30fps`, `42.5 giây`, 5 cảnh) quay giao diện ứng dụng **PTC1** chạy dữ liệu thật trong sân khấu điện thoại 3D studio, tập trung hoàn toàn vào những tính năng nổi bật mà người dùng cuối trực tiếp nhìn thấy.

---

## 1. Kiến trúc Sản xuất Tự động (2 Pha)

1. **Pha 1 — Quay màn hình ứng dụng thật (`scripts/capture_demo_clips.py`):**
   - Khởi động Backend FastAPI (`uvicorn` port `8001` kết nối PostgreSQL local) + bản build Flutter Web release (`mobile/build/web`).
   - Playwright mở viewport di động chuẩn `390×844` (`device_scale_factor=2` → `780×1688` sắc nét), dùng CDP `Page.startScreencast` ghi mượt thời gian thực khi tự động thao tác cuộn/chạm theo kịch bản thực tế và lưu chuỗi frame 30fps CFR kèm `manifest.json` (`tap_events`) vào `docs/demo-captures/`.
2. **Pha 2 — Sân khấu Điện thoại 3D Studio & Âm thanh (`scripts/build_showcase_video.py`):**
   - Dựng khung điện thoại 3D nhiều lớp (viền kim loại, mặt lưng/độ dày 3D, nút bấm cạnh, mặt kính phản chiếu động theo góc xoay, bóng đổ sàn & ánh sáng softbox, nhãn chú thích nổi đặt ngoài viền máy không che UI) theo bộ nhận diện **Classic Monochrome Editorial** (`#FAF9F6` Warm Alabaster, `#111816` Obsidian Deep Pine, `#C88A2E` Warm Amber).
   - Nhúng font tiếng Việt cục bộ (`BeVietnamPro`, `Nunito`) từ `mobile/assets/fonts/`.
   - Tổng hợp nhạc nền Lo-fi Ambient stereo + SFX chạm kính + chuông chuyển cảnh êm dịu (chuẩn hóa đỉnh `<= 0.88`, không clipping) và xuất `docs/ptc1_product_demo_3d.mp4` (`H.264 yuv420p tv/bt709` + `AAC 44100Hz stereo` + `+faststart`).

---

## 2. Kịch bản 5 Phân Cảnh (42.5 giây — Chỉ tính năng người dùng nhìn thấy)

| Cảnh | Thời lượng | Màn hình app thật | Thông điệp hiển thị |
|---|---|---|---|
| **01 / 05** | `0:00 – 0:08` (8.0s) | `HomeScreen` | **Mở app là thấy món hợp thời tiết** — thẻ thời tiết thực tế (`22°C Gia Lâm`), quán đang mở cửa, món bán chạy & giá từng món. |
| **02 / 05** | `0:08 – 0:16` (8.0s) | `RestaurantDetailScreen` + Sheet Món | **Rõ từng nguyên liệu, calo & khẩu phần** — chứng nhận ATTP/HACCP, tỷ lệ Đạm · Bột · Béo và danh sách nguyên liệu. |
| **03 / 05** | `0:16 – 0:24` (8.0s) | `ExploreScreen` + Gacha | **Bí ý tưởng? Lắc một cái là có món ngon** — Top quán được yêu thích & vòng quay `"Ăn Gì Cũng Được!"`. |
| **04 / 05** | `0:24 – 0:35.5` (11.5s) | `MapScreen` | **Tìm quán quanh bạn, dẫn đường tận nơi** — lọc bán kính `1–20 km`, đổi phương tiện `Xe máy` & vẽ lộ trình chỉ đường trực tiếp. |
| **05 / 05** | `0:35.5 – 0:42.5` (7.0s) | Hero Outro (`HomeScreen`) | **Ăn đúng vị · Hợp thời tiết · Ngay gần bạn** — đóng khung thương hiệu PTC1. |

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
