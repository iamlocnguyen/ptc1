# CHƯƠNG 4. TRIỂN KHAI VÀ ĐÁNH GIÁ KẾT QUẢ

## 4.1. Môi trường triển khai và đóng gói hệ thống
Hệ thống được đóng gói hoàn chỉnh để chạy độc lập qua Docker Compose (`docker-compose.yml` và `Dockerfile`):
- **Backend & Cơ sở dữ liệu:** FastAPI (`uvicorn` cổng `8001`) kết nối PostgreSQL 15 + PostGIS (`postgis/postgis:15-3.4`). Khởi chạy bằng một lệnh:
  ```bash
  docker compose up -d --build
  ```
- **Web Admin:** Build bản production (`npm run build` trong thư mục `web/`) tạo gói tĩnh `web/dist/` phục vụ qua Nginx trên cổng `5173`.
- **Mobile App (Flutter):** Cấu hình địa chỉ server qua tham số `--dart-define=API_BASE_URL=http://<IP-LAN-hoac-Domain>:8001/api/v1` khi biên dịch bản phát hành:
  ```bash
  flutter build apk --release --dart-define=API_BASE_URL=http://<IP_SERVER>:8001/api/v1
  ```

## 4.2. Giao diện thực tế của hệ thống
*(Nhóm chèn ảnh chụp màn hình thực tế từ điện thoại Android và Web Admin tại đây — lưu ý cắt bỏ thanh debug nếu có)*:
- **Hình 4.1:** Màn hình Trang chủ gợi ý món ăn theo thời tiết & vị trí.
- **Hình 4.2:** Màn hình Bản đồ PostGIS & chỉ đường tới quán ăn.
- **Hình 4.3:** Màn hình Chi tiết quán ăn, thực đơn và đánh giá (Review).
- **Hình 4.4:** Dashboard Thống kê Web Admin (4 thẻ KPI và 2 biểu đồ `vue-chartjs`).

## 4.3. Tổng hợp kết quả kiểm thử
- **Kiểm thử tự động Backend (`pytest`):** Nhóm test API quản trị, lịch sử tương tác, gợi ý ngữ cảnh và đồng bộ tài liệu/ERD đều đạt **Pass** (trong đó `test_admin_endpoints.py`, `test_history_and_moderation.py`, `test_recommendation.py` đạt 31/31; `test_docs_sync.py` đạt 17/17).
- **Kiểm thử Web Admin:** Bộ test `useMotion.test.ts` đạt **5/5 Pass**; biên dịch TypeScript & Vite (`vue-tsc -b && vite build`) thành công.
- **Kiểm thử phân tích tĩnh Mobile (`flutter analyze`):** Đạt **0 lỗi** (`No issues found!`).
- **Kiểm thử thủ công tích hợp:** Được tổng hợp chi tiết trong file `docs/reports/Test_Cases_He_Thong.xlsx` (bao gồm các ca Happy Case và Negative Case cho Mobile, Web Admin và Backend API).

## 4.4. Đánh giá thực nghiệm thuật toán gợi ý & truy vấn PostGIS
Thực hiện đo đạc qua script `scripts/qa/benchmark_recommendations.py` trên cơ sở dữ liệu PostgreSQL/PostGIS thực tế qua **6 kịch bản ngữ cảnh giả lập** (kết quả lưu tại `docs/reports/recommendations_benchmark.json`):

| Mã | Kịch bản ngữ cảnh | Endpoint | Thời gian phản hồi (ms) | Đạt ngưỡng < 500ms | Top quán nổi bật trả về |
| :--- | :--- | :--- | :---: | :---: | :--- |
| **KB-01** | Mưa lạnh buổi tối (`16°C`, `rainy`, `8.5mm`) | `/api/v1/recommendations/contextual` | **55.09 ms** | Đạt | Nem nướng nông nghiệp Hải Anh, Dan Dan \| Hong Kong BBQ Kitchen, Nhắng nướng Xuân Lan, Bún cá Trâu Quỳ, Vua ngan 39 |
| **KB-02** | Trưa nắng gắt (`36.5°C`, `hot`) | `/api/v1/recommendations/contextual` | **44.86 ms** | Đạt | Dan Dan \| Hong Kong BBQ Kitchen, Hiệp Huy - Đặc Sản Nem Nướng Nha Trang, Nhà hàng ABEO, Vua ngan 39, Mi sushi |
| **KB-03** | Sáng sớm mát mẻ (`22°C`, `mild`) | `/api/v1/recommendations/contextual` | **45.59 ms** | Đạt | Nem nướng nông nghiệp Hải Anh, Dan Dan \| Hong Kong BBQ Kitchen, Nhắng nướng Xuân Lan, Bún cá Trâu Quỳ, Vua ngan 39 |
| **KB-04** | Khu vực Ocean Park 1, trời lạnh khô (`14.5°C`, `cold`) | `/api/v1/recommendations/contextual` | **44.23 ms** | Đạt | Lavish The Multi Cuisine Restaurant, Bún Chả Thường - Ocean Park, Bún cá Trâu Quỳ, Lẩu Nấm Osakado, Mi sushi |
| **KB-05** | Tìm quán bán kính gần (`< 500m` quanh HVNN) | `/api/v1/restaurants/nearby` | **19.44 ms** | Đạt | Nem nướng Nha Trang Bà Tươi (`0.03 km`), Ốc Liên (`0.04 km`), Phở Trộn Bảo An (`0.09 km`), Soymel Dessert (`0.09 km`), Quán Ăn 1 Giá (`0.18 km`) |
| **KB-06** | Thời tiết nồm ẩm (`24°C`, độ ẩm `92%`) | `/api/v1/recommendations/contextual` | **73.66 ms** | Đạt | Nem nướng nông nghiệp Hải Anh, Dan Dan \| Hong Kong BBQ Kitchen, Nhắng nướng Xuân Lan, Bún cá Trâu Quỳ, Vua ngan 39 |

**Nhận xét:** Thời gian phản hồi thực tế dao động từ **19.44 ms đến 73.66 ms**, nhanh hơn đáng kể so với ngưỡng yêu cầu `< 500 ms`.

## 4.5. Một số khó khăn kỹ thuật đã giải quyết
1. **Lỗi truy vấn lặp N+1 Query khi tải danh sách quán và thực đơn:** Đã xử lý bằng `selectinload` và `joinedload` trong SQLAlchemy tại các service (`RestaurantService`, `DishService`, `ReviewService`, `UserHistoryService`), giúp giữ thời gian phản hồi dưới 80 ms.
2. **Đồng bộ dữ liệu thời gian thực giữa các tab Mobile:** Áp dụng `ValueNotifier` dùng chung (`ApiService.ratingOverrides`) và callback chuyển tab chỉ đường (`onNavigateToMap`) để khi người dùng đánh giá hoặc bấm chỉ đường, trạng thái mới cập nhật ngay trên Trang chủ và Bản đồ.
3. **Xử lý trạng thái biên (Edge Cases):** Bổ sung màn hình Empty State kèm nút mở rộng bán kính (`+5 km`), tự động mở lại màn hình Đăng nhập khi `session_id` hết hạn hoặc gặp HTTP `401`, và placeholder cho ảnh lỗi.

---

# CHƯƠNG 5. KẾT LUẬN VÀ HƯỚNG PHÁT TRIỂN

## 5.1. Kết luận
Hệ thống gợi ý ẩm thực theo ngữ cảnh (CARS) cho sinh viên khu vực Gia Lâm đã hoàn thành đầy đủ 3 phân hệ:
- **Backend (FastAPI + PostgreSQL/PostGIS):** Đáp ứng tìm kiếm không gian, chấm điểm gợi ý đa chiều theo thời tiết/thời gian/thể trạng/dị ứng, ghi nhận lịch sử tương tác `user_history` và cung cấp API thống kê cho quản trị.
- **Mobile App (Flutter):** Hoàn thiện luồng nghiệp vụ khép kín từ Đăng nhập → Khảo sát sở thích → Nhận gợi ý theo thời tiết → Xem chi tiết & Chỉ đường trên bản đồ → Đánh giá quán ăn.
- **Web Admin (VueJS):** Hỗ trợ quản lý quán ăn, thực đơn, luật ngữ cảnh, kiểm duyệt báo cáo/đánh giá và theo dõi Dashboard thống kê trực quan qua biểu đồ `vue-chartjs`.

## 5.2. Hạn chế hiện tại
- Dữ liệu quán ăn và thực đơn hiện tập trung chủ yếu tại khu vực Trâu Quỳ – Gia Lâm – Ocean Park 1, chưa mở rộng toàn thành phố.
- Hệ thống gợi ý hiện tập trung vào cá nhân từng thực khách, chưa hỗ trợ bài toán gợi ý cho **nhóm nhiều người** (Group Recommendation) với khẩu vị và dị ứng khác nhau.

## 5.3. Hướng phát triển trong tương lai
- Tích hợp mô hình học máy **Collaborative Filtering / Hybrid Recommendation** khai thác sâu dữ liệu `user_history` và đánh giá sao để tăng độ chính xác cá nhân hóa theo thời gian.
- Phát triển tính năng **Gợi ý ăn uống theo nhóm** (tổng hợp giao thoa sở thích và loại trừ dị ứng của tất cả thành viên trong nhóm).
- Mở rộng dữ liệu quán ăn sang nhiều khu vực trường đại học khác và tích hợp đồng bộ dữ liệu bản đồ/giờ mở cửa tự động.
