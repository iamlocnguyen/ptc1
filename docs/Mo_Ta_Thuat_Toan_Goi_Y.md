# GIẢI THÍCH THUẬT TOÁN GỢI Ý MÓN ĂN VÀ QUÁN ĂN

Tài liệu viết theo cách đơn giản, dễ hiểu về: hệ thống nhận vào gì, trả ra gì, chấm điểm chọn quán như thế nào, số hóa dữ liệu ra sao, phần nào đã động 100% và ai là người quản lý.

---

## 1. HỆ THỐNG NHẬN ĐẦU VÀO GÌ?

- **Vị trí của bạn:** tọa độ GPS để biết bạn đang đứng ở đâu và tính khoảng cách tới từng quán.
- **Trạng thái tài khoản:** bạn đã đăng nhập hay chỉ là Khách vãng lai (Khách chỉ thấy các quán tài trợ).
- **Thời gian và mùa hiện tại:** hệ thống tự xem giờ Việt Nam để biết đang là bữa nào (trong 6 khung: Sáng, Trưa, Xế, Tối, Tối muộn, Đêm) và đang là mùa nào (Xuân, Hạ, Thu, Đông).
- **Thời tiết lúc đó:** tự lấy thời tiết thực tế quanh vị trí của bạn (hoặc nhận từ tham số truyền vào) gồm nhiệt độ, độ ẩm, lượng mưa và trạng thái nắng/mây/mưa.
- **Thông tin cá nhân (nếu đã đăng nhập):** chiều cao, cân nặng, tuổi, giới tính, mức vận động, mục tiêu (giữ cân, giảm cân, tăng cơ, ăn lành mạnh), túi tiền (dưới mức Tiết kiệm, Vừa phải, hoặc Cao cấp — mặc định 40k / 80k / 300k và có thể đổi trên Web Admin), mức ăn cay, có ăn chay không và bị dị ứng món gì.
- **Thói quen của bạn:** những món bạn từng thả tim và nhóm món bạn hay bấm xem nhiều lần.
- **Dữ liệu quán ăn, món ăn & cấu hình thuật toán:** vị trí, giờ mở/đóng cửa, giấy phép an toàn thực phẩm (ATTP), đánh giá sao, thực đơn, giá, calo, nguyên liệu, tag món ăn, từ điển dị ứng, bảng luật ngữ cảnh và bộ trọng số chấm điểm đang kích hoạt trong cơ sở dữ liệu.

---

## 2. HỆ THỐNG TRẢ ĐẦU RA GÌ?

- **Thông tin hoàn cảnh hiện tại:** tên bữa ăn, mô tả thời tiết dễ hiểu, nhãn kiểu thời tiết (0..14), tên mùa, các từ khóa ngữ cảnh đang áp dụng, khoảng calo nên ăn trong bữa đó và cảnh báo an toàn thực phẩm.
- **3 kiểu kết quả gợi ý cho từng màn hình:**
  - **Màn hình chính:** chọn ra 1 quán nổi bật nhất (Hero) + danh sách các quán xếp hạng tiếp theo (có xen kẽ 1 quán mới lạ để bạn đổi gió).
  - **Trung tâm 4 nhóm:** chia riêng 4 danh sách gồm: (1) Top 3 chốt đơn nhanh, (2) Chuẩn calo thể trạng, (3) Quán uy tín do thẩm định viên khuyên, (4) Bữa ăn vừa túi tiền.
  - **Bốc thăm ngẫu nhiên:** chọn đại 1 quán an toàn điểm cao quanh bạn (không trùng quán vừa lắc trước đó) kèm câu nhắn vui.
- **Thông tin đi kèm mỗi quán:** khoảng cách thực tế (vd `850m`, `1,2 km`), điểm phù hợp (`0–100`), món tiêu biểu hợp nhất của quán, các nhãn nổi bật (`Bán chạy`, `Hợp thời tiết`, `Hợp mùa`, `Hợp gu`, `Chuẩn ATTP`...) và câu giải thích vì sao gợi ý quán này.

---

## 3. THUẬT TOÁN CHỌN QUÁN VÀ TÍNH ĐIỂM HOẠT ĐỘNG RA SAO?

Hệ thống dùng mô hình **Gợi ý theo ngữ cảnh (CARS)**: vừa hiểu hoàn cảnh (giờ, thời tiết, vị trí), vừa giữ an toàn sức khỏe (lọc dị ứng, ăn chay), vừa học theo thói quen của bạn và cho phép Admin tinh chỉnh trực tiếp các tham số trên Web Quản trị.

### 3.1. Hiểu đơn giản về 3 bước xử lý

- **Bước 1 — Lọc bỏ cái không dùng được (Lọc cứng):** khoanh vùng bán kính quanh bạn (`5 km` cho Khách, tự nới `15 km` nếu ít quán; `15 km` cho người đăng nhập), bỏ quán sắp đóng cửa (còn dưới `30 phút`), bỏ món quá cay, sai chế độ chay hoặc chứa thành phần bạn dị ứng (kiểm tra cả nhãn dị ứng, tên món và danh sách nguyên liệu theo từ điển dị ứng động).
- **Bước 2 — Chấm điểm từng món và từng quán:** chấm điểm từ `0` đến `100` cho mỗi món theo 5 yếu tố, nhân thêm hệ số túi tiền và cộng/trừ điểm thưởng, rồi tổng hợp thành điểm của cả quán.
- **Bước 3 — Sắp xếp cho dễ chọn:** tách các quán cùng thể loại hoặc bán cùng tên món ra cho đỡ nhàm chán; lấy ngẫu nhiên thông minh 1 quán nổi bật nhất từ Top 3; chèn thêm 1 quán ngoài gu quen thuộc (có chuẩn ATTP) vào vị trí thứ 3 để bạn thử món mới.

### 3.2. Cách tính điểm chi tiết

- **Bước A — Gộp 5 điểm thành phần (thang 0–100):**
  - *Đúng bữa ăn* + *Hợp lượng Calo* + *Khoảng cách* + *Gu cá nhân* + *Hợp thời tiết*.
  - Tỷ lệ mặc định:
    - **Người dùng quen** (đã có lịch sử/hồ sơ): `25% Đúng bữa + 25% Calo + 20% Khoảng cách + 20% Gu cá nhân + 10% Thời tiết`.
    - **Khách mới / chưa có dữ liệu cá nhân:** `30% Đúng bữa + 25% Calo + 30% Khoảng cách + 0% Gu cá nhân + 15% Thời tiết`.
  - *(Toàn bộ các tỷ lệ % trên đều do Admin tự điều chỉnh động trên Web Quản trị).*
- **Bước B — Điều chỉnh theo túi tiền:**
  - Nếu giá món nằm trong mức ngân sách bạn chọn (mặc định Tiết kiệm `≤ 40k`, Vừa phải `≤ 80k`, Cao cấp `≤ 300k` — chỉnh được trên Web Admin), món được ưu tiên nhẹ (`+5%` với Tiết kiệm/Vừa phải).
  - Nếu giá món vượt quá mức bạn chọn, điểm bị kéo giảm tỷ lệ thuận với mức vượt (giảm tối đa `60%`).
- **Bước C — Cộng/trừ điểm thưởng vận hành & tổng hợp quán:**
  - Cộng thưởng cho món dùng nguyên liệu đúng mùa, món bán chạy (mặc định `+4,5đ`), quán có chứng nhận ATTP (mặc định `+5,0đ`), quán tài trợ (mặc định `+3,0đ`), đánh giá cao `≥ 4.5★` (mặc định `+4,0đ`); trừ điểm nếu đánh giá thấp `< 3.0★` (mặc định `-5,0đ`).
  - Điểm quán = `75%` điểm món hợp nhất tại quán + `25%` điểm trung bình của 3 món tốt nhất quán đó + điểm cộng/trừ uy tín.

**Cách tính mức Calo bạn cần (để chấm điểm Dinh dưỡng):** dựa vào cân nặng, chiều cao, tuổi, giới tính và mức độ vận động để ước lượng năng lượng tiêu thụ cả ngày, rồi nhân với tỷ lệ của bữa hiện tại (ví dụ bữa trưa chiếm `35%`, bữa xế `10%`). Nếu bạn đang gầy (BMI < 18,5) mà lỡ chọn giảm cân, hệ thống tự chuyển về giữ cân để bảo vệ sức khỏe.

### 3.3. Quy định số lượng Calo và xử lý khi người dùng để trống không nhập dữ liệu

Khi bạn đã nhập đủ 4 thông tin cơ bản (chiều cao `100–230 cm`, cân nặng `25–250 kg`, năm sinh với tuổi `10–100`, giới tính Nam/Nữ): hệ thống tính tổng Calo cả ngày của bạn (nhân mức vận động: ít vận động `×1,2`; nhẹ `×1,375`; vừa `×1,55`; năng động `×1,725`; rất năng động `×1,9`), sau đó điều chỉnh theo mục tiêu (Giữ cân: `100%`; Giảm cân: `85%` — nếu quá gầy BMI `< 18,5` tự giữ `100%`; Tăng cơ: `110%`), rồi nhân với tỷ lệ của từng bữa ăn.

Khi bạn **ĐỂ TRỐNG** hoặc nhập thiếu 1 trong 4 thông tin trên (hoặc là Khách chưa đăng nhập): hệ thống tự động đặt mục tiêu là **Giữ cân** và lấy mức Calo mặc định quy định sẵn cho từng bữa ăn:

| Bữa ăn | Khung giờ áp dụng | Tỷ lệ ngày (nếu có hồ sơ) | Calo mặc định (nếu để trống) | Khoảng Calo gợi ý hiển thị (±15%) |
| --- | --- | --- | --- | --- |
| Bữa sáng | 06:00 – 10:00 | 25% | 450 kcal | 382 – 518 kcal |
| Bữa trưa | 10:00 – 14:00 | 35% | 650 kcal | 552 – 747 kcal |
| Bữa xế | 14:00 – 17:00 | 10% | 250 kcal | 212 – 288 kcal |
| Bữa tối | 17:00 – 21:30 | 30% | 600 kcal | 510 – 690 kcal |
| Bữa tối muộn | 21:30 – 23:00 | 25% | 500 kcal | 425 – 575 kcal |
| Bữa đêm | 23:00 – 06:00 | 10% | 250 kcal | 212 – 288 kcal |

Nếu món ăn của quán chưa có dữ liệu Calo: hệ thống không loại bỏ món đó mà tạm chấm điểm Dinh dưỡng ở mức trung bình — `55 điểm` nếu bạn chọn Giảm cân/Tăng cơ, hoặc `70 điểm` nếu ở chế độ Giữ cân/Mặc định.

| Thông tin người dùng để trống | Hệ thống tự động xử lý thế nào? |
| --- | --- |
| Mức độ vận động | Mặc định là Vận động nhẹ (hệ số `1,375`). |
| Mục tiêu ăn uống | Mặc định là Giữ cân (không tăng hay giảm Calo). |
| Tài khoản (chưa đăng nhập) | Chạy chế độ Khách: chỉ hiện quán tài trợ, tìm trong `5 km` (tự nới `15 km` nếu dưới 4 quán), bỏ qua trọng số Gu cá nhân. |
| Thông số thời tiết | Tự gọi dịch vụ thời tiết theo tọa độ GPS; nếu mất kết nối thì dùng mức mát mẻ dự phòng (`26°C`, độ ẩm `65%`, không mưa). |
| Mức ngân sách (túi tiền) | Không phạt giá ở bảng xếp hạng chính; riêng mục Bữa ăn tiết kiệm sẽ lấy mức mặc định `≤ 50.000đ`. |
| Dị ứng / Ăn chay / Mức ăn cay | Coi như không có hạn chế nào (không lọc bỏ món theo các điều kiện này). |

---

## 4. HỆ THỐNG SỐ HÓA DỮ LIỆU THÀNH MA TRẬN NHƯ THẾ NÀO?

Để máy tính xử lý nhanh và chính xác các khái niệm bằng chữ (như `'trời nồm'`, `'mưa phùn'`, `'giờ khuya'`, `'gu ăn uống'`), hệ thống quy đổi chúng thành 4 dạng bảng số sau:

| Tên bảng số hóa | Cách biến chữ thành số dễ hiểu | Dùng để làm gì? |
| --- | --- | --- |
| **1. Bảng 7 con số của Thời tiết** | Gom 7 số: Nhiệt độ (°C), Độ ẩm (%), Lượng mưa (mm), Điểm trời nắng-mưa (1 đến 10), Điểm mùa (Đông 1 → Hạ 9), và 2 số vòng tròn của Giờ trong ngày (để máy hiểu 23h đêm nằm sát 0h sáng). | Đưa vào mô hình học máy **Random Forest** để phân loại ngay thời tiết lúc đó thuộc kiểu nào trong **15 kiểu chuẩn** (từ `0: Mưa to/Bão dông` đến `14: Nắng nóng gay gắt`). |
| **2. Bảng liên kết 15 kiểu thời tiết × Nhóm món** | Là bảng đánh dấu (Bật / Tắt) trong DB giữa 15 kiểu thời tiết và các nhóm món ăn (gồm cả các nhóm món mới do Admin tạo thêm). | Nguồn chính để hệ thống biết khi trời thuộc kiểu nào thì nhóm món nào được ưu tiên điểm thời tiết. *(Chỉ fallback sang ma trận 7 trục khi DB mới tinh chưa có cấu hình nào).* |
| **3. Bộ từ khóa Tag & Quy tắc Dị ứng** | Gom nhóm dị ứng cha–con, tên gọi khác (alias), từ khóa nhận diện tên món và từ khóa loại trừ (vd: dị ứng `"Sữa"` nhưng loại trừ `"sữa đậu"`). | Giúp hệ thống tự động bắt chính xác dị ứng và nhận diện tag món ăn theo tên món, ngay cả khi món chưa gắn đủ nhãn tay. |
| **4. Bảng điểm Gu cá nhân (Người dùng × Nhóm món)** | Mỗi cặp (Người dùng, Nhóm món) có 1 con số điểm từ `0` đến `100.000`. Chọn thích từ đầu được `100 điểm`; mỗi lần bấm xem món được cộng thêm `+1 điểm`. | Khi điểm của một nhóm món đạt từ `100` trở lên, hệ thống tự động thưởng thêm `3` đến `6 điểm` khi xếp hạng các món thuộc nhóm đó. |

---

## 5. DỮ LIỆU CÓ ĐỘNG KHÔNG VÀ AI LÀ NGƯỜI QUẢN LÝ?

**Tóm gọn:** Hệ thống hiện đã **ĐỘNG gần như hoàn toàn** qua cơ sở dữ liệu PostgreSQL — Admin có thể tự chỉnh trực tiếp từ dữ liệu quán/món cho đến **trọng số thuật toán, trần ngân sách, điểm thưởng, liên kết 15 nhãn thời tiết, luật ngữ cảnh, từ điển dị ứng và từ khóa tag** ngay trên Web Quản trị mà không cần lập trình viên sửa code. Các giá trị mặc định trong code chỉ đóng vai trò **giá trị khởi tạo ban đầu** khi DB trống và phục vụ nút **Khôi phục mặc định**.

| Phần dữ liệu / Tham số / Từ điển | Động hay cố định? | Ai là người quản lý? |
| --- | --- | --- |
| Quán ăn, món ăn, giá, calo, độ cay, dị ứng của món, nguyên liệu, mùa, giấy phép ATTP, cờ tài trợ, điểm thẩm định | **ĐỘNG hoàn toàn** | **Quản trị viên (Admin)** thêm/sửa/xóa trực tiếp trên Web Quản trị. |
| **Bảng liên kết 15 kiểu thời tiết × Nhóm món ăn** (bao gồm nhóm món mới tạo thêm) | **ĐỘNG hoàn toàn** | **Quản trị viên (Admin)** tự bật/tắt trên Web Quản trị (hệ thống tôn trọng 100% cấu hình DB). |
| **Luật ngữ cảnh nâng cao** (dải nhiệt độ, thời tiết, buổi ăn → nhóm món & tag gợi ý) | **ĐỘNG hoàn toàn** | **Quản trị viên (Admin)** tự tạo, sửa, bật/tắt, xóa trên Web Quản trị. |
| **Trọng số chấm điểm, tỷ lệ pha trộn (Nhãn vs Luật), trần ngân sách và điểm thưởng/phạt** | **ĐỘNG hoàn toàn** | **Quản trị viên (Admin)** chỉnh trực tiếp trên Web Quản trị (tab *Gợi ý & Thời tiết → Trọng số & Ngân sách*), có nút **Khôi phục mặc định**. |
| **Quy tắc Dị ứng** (nhóm cha–con, alias, từ khóa bắt dị ứng, từ khóa loại trừ) & **Tag / Từ khóa tự động** | **ĐỘNG hoàn toàn** | **Quản trị viên (Admin)** tự thêm/sửa/gộp/xóa trên Web Quản trị (*Nguyên liệu & Dị ứng* và *Tag & Từ khóa*). |
| Thời tiết thực tế và kho mẫu thời tiết theo giờ | **ĐỘNG hoàn toàn** | Tự động cập nhật từ dịch vụ thời tiết OpenWeatherMap theo vị trí; Admin tra cứu/quản lý kho mẫu trên Web. |
| Điểm Gu cá nhân, món thả tim, hồ sơ sức khỏe, dị ứng, túi tiền | **ĐỘNG hoàn toàn** | **Người dùng (Thực khách)** tự thay đổi khi chỉnh hồ sơ hoặc bấm xem/thích món trên ứng dụng Mobile. |
| 6 khung giờ bữa ăn chuẩn, hệ số vận động PAL, bảng quy đổi 7 số thời tiết & mô hình Random Forest (15 nhãn) | **CỐ ĐỊNH trong mã nguồn** | **Kỹ sư hệ thống** quản lý trong code/model (chuẩn dinh dưỡng & khí tượng ít thay đổi; riêng mô hình học máy có script huấn luyện lại khi cần). |
