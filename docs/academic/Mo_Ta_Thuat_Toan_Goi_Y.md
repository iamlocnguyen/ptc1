# GIẢI THÍCH CHI TIẾT THUẬT TOÁN GỢI Ý MÓN ĂN VÀ QUÁN ĂN (CARS)

Tài liệu này mô tả đầy đủ, dễ hiểu và chính xác theo mã nguồn hiện hành về: hệ thống nhận đầu vào gì, trả đầu ra gì, cơ chế lọc – chấm điểm – sắp xếp 3 tầng (CARS) hoạt động ra sao, cách tính Calo/thời tiết/ngân sách bằng công thức cụ thể, cách số hóa dữ liệu và phần nào đã động 100% trên Web Quản trị.

---

## 1. HỆ THỐNG NHẬN ĐẦU VÀO GÌ?

- **Vị trí của bạn:** tọa độ GPS (`lat`, `lon`) để truy vấn không gian (PostGIS) và tính khoảng cách thực tế tới từng quán.
- **Trạng thái tài khoản:** đã đăng nhập (`user_id`) hay Khách vãng lai (Khách chỉ xem được các quán tài trợ `is_sponsor = TRUE`).
- **Thời gian và mùa hiện tại:** hệ thống tự lấy giờ Việt Nam (`Asia/Ho_Chi_Minh`) để xác định 1 trong 6 khung bữa ăn (*Sáng, Trưa, Xế, Tối, Tối muộn, Đêm*) và xác định mùa hiện tại (*Xuân, Hạ, Thu, Đông*) theo ngày/tháng.
- **Thời tiết lúc đó:** tự lấy thời tiết thực tế quanh vị trí GPS (ưu tiên Open-Meteo, dự phòng OpenWeatherMap hoặc tham số truyền vào) gồm: nhiệt độ (°C), độ ẩm (%), lượng mưa (mm) và trạng thái trời (`condition`).
- **Thông tin cá nhân (nếu đã đăng nhập):** chiều cao (`cm`), cân nặng (`kg`), năm sinh, giới tính, mức độ vận động, mục tiêu ăn uống (*giữ cân, giảm cân, tăng cơ, ăn lành mạnh*), gói ngân sách (*Tiết kiệm / Vừa phải / Cao cấp*), mức ăn cay (*không cay / ít / vừa / nhiều*), chế độ ăn (*ăn chay / thuần chay / thẻ ăn kiêng*) và danh sách dị ứng.
- **Thói quen & tương tác của bạn:** các món đã thả tim (`favourite_dishes`) và điểm quan tâm từng nhóm món (`opinion.score`: chọn thích từ đầu được `100`, mỗi lần bấm xem món cộng `+1`).
- **Dữ liệu quán ăn, món ăn & cấu hình thuật toán động:** vị trí, giờ mở/đóng cửa, chứng nhận ATTP, cờ tài trợ, điểm đánh giá cộng đồng & thẩm định Admin, thực đơn, giá, calo, độ cay, nguyên liệu, mùa nguyên liệu, thẻ món ăn, bảng liên kết 15 kiểu thời tiết (`category_weather_labels`), luật ngữ cảnh (`context_rules`) và cấu hình trọng số/từ điển động (`algorithm_configs`).

---

## 2. HỆ THỐNG TRẢ ĐẦU RA GÌ?

- **Thông tin hoàn cảnh hiện tại (`ContextInfo`):** tên bữa ăn & khung giờ, mô tả thời tiết dễ hiểu, nhãn kiểu thời tiết (`0..14`) và tên nhãn, tên mùa, các từ khóa ngữ cảnh đang áp dụng, khoảng calo gợi ý cho bữa ăn (`±15%`), danh sách dị ứng chưa xác minh (nếu có) và cảnh báo an toàn thực phẩm.
- **3 kiểu kết quả gợi ý cho từng màn hình:**
  1. **Màn hình chính (`/contextual`):** chọn ra **1 quán nổi bật nhất (Hero)** bằng Softmax từ Top 8 + danh sách các quán xếp hạng tiếp theo (xáo trộn Softmax trong Top 10, đã lọc đa dạng và chèn thêm **1 quán khám phá hương vị mới** ở vị trí thứ 3).
  2. **Trung tâm 4 nhóm (`/curated-hub`):** chia riêng 4 danh sách có cơ chế chống trùng quán/trùng món với nhau:
     - *Top 3 chốt đơn nhanh:* 3 quán điểm cao và đa dạng nhất.
     - *Chuẩn calo thể trạng:* ưu tiên món có thông tin Calo và nằm trong trần ngân sách người dùng.
     - *Quán uy tín do thẩm định viên khuyên:* quán có `admin_rating ≥ 4.0`, hoặc có chứng nhận `ATTP`, hoặc `rating ≥ 4.5`.
     - *Bữa ăn vừa túi tiền:* chọn món đúng dải ngân sách người dùng với cơ chế fallback 3 tầng (tuyệt đối không vượt trần giá).
  3. **Bốc thăm ngẫu nhiên (`/lucky-pick`):** chọn ngẫu nhiên 1 quán từ nhóm an toàn đứng đầu (Hero + Top 10, loại trừ quán vừa bốc trước đó) kèm câu nhắn gợi ý.
- **Thông tin đi kèm mỗi quán:** khoảng cách thực tế (vd `850m`, `1.2 km`), điểm phù hợp (`0–100`), món tiêu biểu hợp nhất của quán, các nhãn nổi bật (`🔥 Bán chạy`, `Hợp thời tiết`, `Hợp mùa ...`, `Hợp gu`, `Chuẩn ATTP`, `⭐ Đánh giá cao`, `✨ Khám phá hương vị mới`) và câu giải thích vì sao gợi ý quán này.

---

## 3. THUẬT TOÁN CHỌN QUÁN VÀ TÍNH ĐIỂM HOẠT ĐỘNG RA SAO?

Hệ thống áp dụng kiến trúc **Gợi ý theo ngữ cảnh 3 tầng — 7 bước (Context-Aware Recommender System — CARS)**: kết hợp lọc cứng an toàn không gian (PostGIS), chấm điểm đa tiêu chí cá nhân hóa và hậu xử lý đa dạng hóa.

![Hình 1: Quy trình 3 bước lọc, chấm điểm và sắp xếp gợi ý](../diagrams/act-cars-recommendation.png)

### 3.1. Tổng quan 3 tầng xử lý (7 bước)

- **Chuẩn bị ngữ cảnh (Bước 1–3):**
  - Nạp cấu hình thuật toán đang kích hoạt từ `algorithm_configs` (cache 30 giây).
  - Xác định hồ sơ dinh dưỡng (TDEE, mục tiêu Calo bữa ăn) và mở rộng dị ứng 2 pha (cha → con, con → cha) kết hợp từ điển động & bảng `ingredients`.
  - Xác định mùa hiện tại, phân loại thời tiết vào 1 trong 15 nhãn (`0..14`) bằng mô hình Random Forest, lấy tập danh mục hợp thời tiết (ưu tiên `category_weather_labels` trong DB, cộng thêm `context_rules.suggested_categories`) và danh sách từ khóa ngữ cảnh (`active_context_tags`).
  - Nạp sở thích người dùng (`favourite_dishes` và `opinion`).
- **Tầng 1 — Lọc cứng không gian & an toàn trong SQL (Bước 4):**
  - Dùng PostGIS (`ST_DWithin`, `ST_Distance`) tìm tối đa **80 quán** gần nhất đang hoạt động: bán kính **5 km** cho Khách (tự động nới lên **15 km** nếu tìm thấy ít hơn 4 quán tài trợ) và **15 km** cho người dùng đã đăng nhập.
  - Chỉ giữ quán đang mở cửa và còn **ít nhất 30 phút** trước giờ đóng (hỗ trợ cả quán bán qua nửa đêm như `18:00 - 02:00`). Nếu không có quán nào thỏa mãn (ví dụ lúc nửa đêm), tự động chạy truy vấn dự phòng bỏ qua điều kiện giờ mở cửa.
  - Lọc cứng cấp món ngay trong SQL: món phải đang bán (`is_available = TRUE`), độ cay `spicy_level <= spicy_max`, đúng chế độ ăn chay (`'Món chay'` trong `dietary_tags`), thuần chay (`vegan`: loại thêm món chứa `Sữa`, `Bơ (sữa)`, `Phô mai`, `Trứng`), và không chứa nhãn dị ứng mở rộng hoặc `allergen_group` trong nguyên liệu.
- **Tầng 2 — Lọc dị ứng bổ sung & Chấm điểm đa tiêu chí 0–100 (Bước 5–6):**
  - Rà soát bổ sung 2 lớp bằng Python: khớp từ khóa tên món theo regex động (có hỗ trợ `exclude_keywords`, ví dụ dị ứng `"Sữa"` nhưng loại trừ `"sữa đậu"`), đối chiếu tên từng nguyên liệu (`dish_ingredients`) và `allergen_group`.
  - Chấm điểm từng món theo **5 trục thành phần**, nhân **hệ số ngân sách**, cộng **điểm thưởng mùa / bán chạy / gu tích lũy**, rồi tổng hợp thành **điểm cả quán** (kèm điểm uy tín).
- **Tầng 3 — Đa dạng hóa, chọn Hero Softmax & Khám phá (Bước 7):**
  - Sắp xếp và tách các quán trùng danh mục hoặc trùng tên món tiêu biểu.
  - Bốc **Hero** từ Top 8 bằng phân phối **Softmax (`T = 12`)** và xáo trộn danh sách còn lại trong Top 10 (`T = 12`) để xoay vòng tự nhiên mà vẫn ưu tiên quán điểm cao nhất.
  - Chèn **1 quán ngoài gu quen thuộc** (thuộc danh mục người dùng chưa từng tương tác và có chứng nhận `ATTP`) vào **vị trí thứ 3** để giúp người dùng đổi gió an toàn.

---

### 3.2. Chi tiết công thức chấm điểm (Tầng 2)

*(Hình 2 minh họa công thức gộp 5 điểm thành phần xem trực tiếp trong bản Word [Mo_Ta_Thuat_Toan_Goi_Y.docx](Mo_Ta_Thuat_Toan_Goi_Y.docx))*

#### Bước A — Tính 5 điểm thành phần cho mỗi món ăn (thang 0–100)

1. **Điểm đúng bữa ăn ($S_{\text{time}}$):**
   - Món khớp đúng khung bữa hiện tại: **$100$ điểm**.
   - Món phục vụ cả ngày (`all_day`): **$70$ điểm**.
   - Món trái bữa: **$20$ điểm**.

2. **Điểm hợp lượng Calo ($S_{\text{nutrition}}$):**
   - Nếu món chưa có dữ liệu Calo: tạm chấm **$55$ điểm** (nếu mục tiêu là Giảm cân / Tăng cơ) hoặc **$70$ điểm** (nếu Giữ cân / Ăn lành mạnh / Mặc định).
   - Khi có dữ liệu Calo, tính độ lệch tương đối: $\Delta = \frac{\text{Cal}_{\text{món}} - \text{Cal}_{\text{mục tiêu}}}{\text{Cal}_{\text{mục tiêu}}}$.
   - Hệ thống dùng **hàm phạt bất đối xứng** tùy theo mục tiêu:
     - **Giảm cân (`lose_weight`):** thiếu calo phạt nhẹ $80 \times |\Delta|$; **dư calo phạt rất nặng** $180 \times \Delta$.
     - **Tăng cơ (`gain_muscle`):** **thiếu calo phạt rất nặng** $160 \times |\Delta|$; dư calo phạt nhẹ $60 \times \Delta$.
     - **Giữ cân / Ăn lành mạnh:** phạt đối xứng $120 \times |\Delta|$.
   - Điểm cuối cùng: $S_{\text{nutrition}} = \text{clamp}(100 - \text{phạt},\; 0,\; 100)$.

3. **Điểm khoảng cách ($S_{\text{distance}}$):**
   - Dùng hàm suy giảm phi tuyến mũ $1.8$ (càng xa điểm tụt càng nhanh, từ $15\text{ km}$ trở lên bằng $0$):
     $$S_{\text{distance}} = 100 \times \left(1 - \frac{d}{15}\right)^{1.8} \quad (d < 15\text{ km})$$
   - Ví dụ: $0\text{ km} = 100$ điểm; $2\text{ km} \approx 77{,}3$ điểm; $5\text{ km} \approx 48{,}2$ điểm; $10\text{ km} \approx 13{,}8$ điểm; $\ge 15\text{ km} = 0$ điểm.

4. **Điểm gu cá nhân ($S_{\text{personal}}$):**
   - Món đã thả tim (`favourite_dishes`): **$+40$ điểm**.
   - Nhóm món người dùng chủ động chọn thích (`explicit`): **$+30$ điểm** (nếu là nhóm món học ngầm `implicit`: **$+20$ điểm**).
   - Khớp thẻ chế độ ăn kiêng riêng (ngoài chay/thuần chay đã lọc cứng): **$+15$ điểm**.
   - Cộng dồn tối đa **$100$ điểm**.

5. **Điểm hợp thời tiết ($S_{\text{weather}}$):**
   - **Điểm nhóm món ($S_{\text{cat}}$):** nhóm món thuộc tập danh mục hợp nhãn thời tiết hiện tại (từ `category_weather_labels` + `context_rules`) được **$100$ điểm**, ngược lại **$40$ điểm**.
   - Nếu không có từ khóa ngữ cảnh đang bật: $S_{\text{weather}} = S_{\text{cat}}$.
   - Nếu có từ khóa ngữ cảnh (`active_context_tags`): hệ thống đối chiếu món với các từ khóa qua 4 lớp (thẻ `tags`/`dietary_tags` của món, tên món, giá `<= 55.000đ` cho tag `"bình dân"`, `spicy_level >= 2` cho tag `"cay"`, và từ điển `tag_keyword_rules` động). Tính tỷ lệ khớp:
     $$\text{overlap\_ratio} = \min\!\left(1{,}0,\; \frac{\text{số tag khớp}}{\min(3,\; \text{tổng tag ngữ cảnh})}\right)$$
   - Trộn theo tỷ lệ cấu hình `weather_blend_category_pct` (mặc định **$65\%$** nhóm món + **$35\%$** khớp tag ngữ cảnh), khóa trong đoạn $[10, 100]$:
     $$S_{\text{weather}} = \text{clamp}\big(0{,}65 \times S_{\text{cat}} + 0{,}35 \times (\text{overlap\_ratio} \times 100),\; 10,\; 100\big)$$
   - Món được gắn nhãn `Hợp thời tiết` nếu khớp nhóm món và có $\ge 1$ tag ngữ cảnh, hoặc khớp $\ge 2$ tag ngữ cảnh.

#### Bước B — Gộp 5 trục theo trọng số & Điều chỉnh ngân sách

- **Điểm thô món ăn ($S_{\text{raw}}$):**
  - **Người dùng có dữ liệu cá nhân (`Personalized`):** mặc định `25% Thời gian + 25% Calo + 20% Khoảng cách + 20% Gu cá nhân + 10% Thời tiết`.
  - **Khách / Người mới chưa có dữ liệu (`Cold-start`):** mặc định `30% Thời gian + 25% Calo + 30% Khoảng cách + 0% Gu cá nhân + 15% Thời tiết`.
- **Hệ số ngân sách ($M_{\text{budget}}$):**
  - Nếu người dùng không đặt ngân sách: $M_{\text{budget}} = 1{,}0$.
  - Nếu giá món $\le$ trần ngân sách (mặc định: Tiết kiệm $\le 40\text{k}$, Vừa phải $\le 80\text{k}$, Cao cấp $\le 300\text{k}$ — chỉnh được trên Web Admin): thưởng nhẹ **$1{,}05$** (với gói Tiết kiệm/Vừa phải) hoặc **$1{,}0$** (Cao cấp).
  - Nếu giá vượt trần: kéo giảm tỷ lệ thuận, tối đa giảm $60\%$ (giữ tối thiểu $0{,}40$):
    $$M_{\text{budget}} = \max\!\left(0{,}40,\; 1{,}0 - 0{,}60 \times \frac{\text{giá} - \text{trần}}{\text{trần}}\right)$$

#### Bước C — Cộng điểm thưởng món & Tổng hợp điểm quán

- **Các điểm thưởng cấp món:**
  - **Mùa nguyên liệu chính (`season_bonus`):** nguyên liệu chính đúng mùa hiện tại (**$+4{,}5$đ**), quanh năm (**$+1{,}5$đ**), hoặc fallback danh mục hợp mùa khi chưa gắn nguyên liệu (**$+2{,}0$đ**).
  - **Món bán chạy (`best_seller_bonus`):** mặc định **$+4{,}5$đ** (chỉnh được trên Web Admin).
  - **Điểm tích lũy Gu cá nhân (`opinion_bonus`):** nếu `opinion.score < 100` thì **$+0$đ**; nếu $\ge 100$ thì thưởng theo hàm tiệm cận từ **$+3{,}0$đ** lên tối đa **$+6{,}0$đ**:
    $$\text{opinion\_bonus} = 3{,}0 + 3{,}0 \times \left(1 - e^{-(\text{score} - 100)/20}\right)$$
- **Chốt điểm món ăn:**
  $$S_{\text{món}} = \text{clamp}\big(S_{\text{raw}} \times M_{\text{budget}} + \text{season\_bonus} + \text{best\_seller\_bonus} + \text{opinion\_bonus},\; 0,\; 100\big)$$
- **Tổng hợp điểm quán ăn ($S_{\text{quán}}$):**
  - **Chiều sâu thực đơn:** kết hợp $75\%$ điểm món hợp nhất tại quán + $25\%$ điểm trung bình của Top 3 món tốt nhất tại quán đó.
  - **Điểm uy tín quán (`trust_boost`):** có giấy `ATTP` (**$+5{,}0$đ**), quán tài trợ (**$+3{,}0$đ**), điểm tổng hợp $\ge 4{,}5\bigstar$ (**$+4{,}0$đ**), điểm tổng hợp $< 3{,}0\bigstar$ (**$-5{,}0$đ**). *(Điểm tổng hợp = $60\%$ thẩm định Admin + $40\%$ đánh giá cộng đồng nếu đủ cả hai).*
  - **Chốt điểm quán:** $S_{\text{quán}} = \text{clamp}(0{,}75 \times S_{\text{best}} + 0{,}25 \times \overline{S}_{\text{top3}} + \text{trust\_boost},\; 0,\; 100)$.

#### Ví dụ minh họa tính điểm từng bước (bằng số cụ thể)

Giả sử **bạn là người dùng đã có sở thích**, mục tiêu **Giữ cân** cần **$450\text{ kcal}$ cho Bữa sáng** (tỷ lệ $25\%$), ngân sách **Vừa phải ($\le 80.000\text{đ}$)**, đang đứng lúc **7h30 sáng trời lạnh $15^\circ\text{C}$** và quán **Phở Bò A** cách **$1{,}0\text{ km}$** (có `ATTP`, đánh giá `4.6★`, không tài trợ) bán bát phở **$55.000\text{đ}$**, **$450\text{ kcal}$**, là món `best_seller`, thuộc nhóm *Phở/Bún* mà bạn đã từng thả tim & có `opinion.score = 120`:
1. $S_{\text{time}} = 100$ (đúng bữa sáng).
2. $S_{\text{nutrition}} = 100$ (đúng $450\text{ kcal}$, độ lệch $\Delta = 0$).
3. $S_{\text{distance}} = 100 \times (1 - 1/15)^{1.8} \approx 88{,}3$ điểm.
4. $S_{\text{personal}} = 40\text{ (tim)} + 30\text{ (nhóm thích)} = 70$ điểm.
5. $S_{\text{weather}} = 0{,}65 \times 100 + 0{,}35 \times 100 = 100$ điểm (khớp cả nhóm Phở/Bún và tag trời lạnh/nước dùng nóng).
6. Điểm thô: $S_{\text{raw}} = 0{,}25(100) + 0{,}25(100) + 0{,}20(88{,}3) + 0{,}20(70) + 0{,}10(100) = \mathbf{91{,}66}$ điểm.
7. Ngân sách $55\text{k} \le 80\text{k}$ (gói Vừa phải) $\Rightarrow M_{\text{budget}} = 1{,}05 \Rightarrow 91{,}66 \times 1{,}05 = 96{,}24$.
8. Cộng thưởng `best_seller` ($+4{,}5$) + `opinion_bonus` ($\approx +4{,}9$) + mùa ($+1{,}5$) $\rightarrow$ khóa trần tối đa **$S_{\text{món}} = 100{,}0$**.
9. Nếu trung bình Top 3 món của quán đạt $88{,}0$ và cộng uy tín (`ATTP +5` + `4.6★ +4` = `+9`), điểm quán đạt trần **$100{,}0$** (hoặc xếp hạng cực cao trong Top 3 Hero).

---

### 3.3. Quy định Calo và xử lý khi người dùng để trống dữ liệu

Khi bạn đã nhập đủ 4 thông tin cơ bản (chiều cao `100–230 cm`, cân nặng `25–250 kg`, năm sinh với tuổi `10–100`, giới tính Nam/Nữ):
- Hệ thống tính **BMR** theo công thức **Mifflin-St Jeor**:
  $$\text{BMR} = 10 \times \text{cân nặng (kg)} + 6{,}25 \times \text{chiều cao (cm)} - 5 \times \text{tuổi} + \begin{cases} +5 & \text{nếu Nam} \\ -161 & \text{nếu Nữ} \end{cases}$$
- Nhân hệ số vận động (**PAL**): ít vận động `×1,2`; nhẹ `×1,375`; vừa `×1,55`; năng động `×1,725`; rất năng động `×1,9` để ra **TDEE**.
- Điều chỉnh theo mục tiêu: Giữ cân `100%`; Giảm cân `85%` *(nếu quá gầy `BMI < 18,5` tự chuyển về `100%` để bảo vệ sức khỏe)*; Tăng cơ `110%`, rồi nhân với tỷ lệ của từng bữa ăn.

Khi bạn **ĐỂ TRỐNG** hoặc nhập thiếu 1 trong 4 thông tin trên (hoặc là Khách chưa đăng nhập), hệ thống tự đặt mục tiêu là **Giữ cân** và lấy mức Calo mặc định theo bảng dưới đây:

| Bữa ăn | Khung giờ áp dụng | Tỷ lệ ngày (nếu có hồ sơ) | Calo mặc định (nếu để trống) | Khoảng Calo gợi ý hiển thị (±15%) |
| --- | --- | --- | --- | --- |
| Bữa sáng | 06:00 – 10:00 | 25% | 450 kcal | 382 – 518 kcal |
| Bữa trưa | 10:00 – 14:00 | 35% | 650 kcal | 552 – 747 kcal |
| Bữa xế | 14:00 – 17:00 | 10% | 250 kcal | 212 – 288 kcal |
| Bữa tối | 17:00 – 21:30 | 30% | 600 kcal | 510 – 690 kcal |
| Bữa tối muộn | 21:30 – 23:00 | 25% | 500 kcal | 425 – 575 kcal |
| Bữa đêm | 23:00 – 06:00 | 10% | 250 kcal | 212 – 288 kcal |

| Thông tin người dùng để trống | Hệ thống tự động xử lý thế nào? |
| --- | --- |
| Mức độ vận động | Mặc định là Vận động nhẹ (hệ số `1,375`). |
| Mục tiêu ăn uống | Mặc định là Giữ cân (không tăng hay giảm Calo). |
| Tài khoản (chưa đăng nhập) | Chạy chế độ Khách: chỉ hiện quán tài trợ, tìm trong `5 km` (tự nới `15 km` nếu dưới 4 quán), dùng bộ trọng số Cold-start (`0%` Gu cá nhân). |
| Thông số thời tiết | Tự gọi dịch vụ thời tiết theo tọa độ GPS; nếu không có/lỗi thì dùng mức mặc định dự phòng (`24°C`, độ ẩm `70%`, không mưa). |
| Mức ngân sách (túi tiền) | Không phạt giá ở bảng xếp hạng chính (`budget_mult = 1.0`); riêng mục *Bữa ăn tiết kiệm* sẽ lấy mức mặc định `≤ 50.000đ`. |
| Dị ứng / Ăn chay / Mức ăn cay | Coi như không có hạn chế nào (không lọc bỏ món theo các điều kiện này). |

---

## 4. HỆ THỐNG SỐ HÓA DỮ LIỆU THÀNH MA TRẬN NHƯ THẾ NÀO?

Để máy tính xử lý nhanh và chính xác các khái niệm bằng chữ (như `'trời nồm'`, `'mưa phùn'`, `'giờ khuya'`, `'gu ăn uống'`), hệ thống quy đổi chúng thành 4 cấu trúc số hóa:

| Tên bảng / cấu trúc số hóa | Cách biến dữ liệu chữ thành số | Vai trò trong thuật toán |
| --- | --- | --- |
| **1. Vector 7 chiều của Thời tiết** | Gom 7 số: Nhiệt độ (°C), Độ ẩm (%), Lượng mưa (mm), Điểm trạng thái trời (`1.0` Nắng → `10.0` Mưa bão), Điểm mùa (Đông `1.0` → Hạ `9.0`), và cặp lượng giác vòng tròn giờ ($\sin$, $\cos$ của `hour`) để `23h` nằm sát `0h`. | Đưa vào mô hình **Random Forest** để phân loại ngay thời tiết lúc đó thuộc kiểu nào trong **15 kiểu chuẩn** (`0: Mưa to/Bão dông` đến `14: Nắng nóng gay gắt`). |
| **2. Bảng liên kết 15 kiểu thời tiết × Nhóm món** | Bảng ánh xạ Bật/Tắt trong DB (`category_weather_labels`) giữa 15 kiểu thời tiết và các nhóm món ăn (gồm cả các nhóm món mới do Admin tạo thêm). | Nguồn chính để xác định nhóm món nào nhận `100đ` ở trục Thời tiết. *(Chỉ fallback sang ma trận 7 trục trong code khi DB mới tinh chưa có bất kỳ cấu hình nhãn nào).* |
| **3. Bộ từ khóa Tag & Quy tắc Dị ứng động** | Lưu trong `algorithm_configs`: nhóm dị ứng cha–con, tên gọi khác (`aliases`), `name_keywords`, `exclude_keywords` (vd dị ứng `"Sữa"` nhưng loại trừ `"sữa đậu"`), cùng từ điển từ khóa tự động bắt tag món ăn. | Bắt chính xác dị ứng 3 lớp và nhận diện ngữ cảnh món ăn ngay cả khi món chưa gắn đủ nhãn thủ công. |
| **4. Bảng điểm Gu cá nhân (`opinion`)** | Mỗi cặp `(Người dùng, Nhóm món)` có điểm tích lũy `0..100.000`. Chọn thích từ đầu được `100đ`; mỗi lần bấm xem món cộng `+1đ`. | Kích hoạt trạng thái `Hợp gu` và cộng thêm `+3,0` đến `+6,0` điểm thưởng khi `score >= 100`. |

---

## 5. DỮ LIỆU CÓ ĐỘNG KHÔNG VÀ AI LÀ NGƯỜI QUẢN LÝ?

**Tóm gọn:** Hệ thống hiện đã **ĐỘNG gần như hoàn toàn** qua cơ sở dữ liệu PostgreSQL — Admin có thể tự chỉnh trực tiếp từ dữ liệu quán/món cho đến **trọng số thuật toán, tỷ lệ pha trộn thời tiết, trần ngân sách, điểm thưởng/phạt, liên kết 15 nhãn thời tiết, luật ngữ cảnh, từ điển dị ứng và từ khóa tag** ngay trên Web Quản trị mà không cần lập trình viên sửa code. Các hằng số trong mã nguồn chỉ đóng vai trò **giá trị khởi tạo ban đầu** khi DB trống và phục vụ nút **Khôi phục mặc định**.

| Phần dữ liệu / Tham số / Từ điển | Động hay cố định? | Ai là người quản lý? |
| --- | --- | --- |
| Quán ăn, món ăn, giá, calo, độ cay, dị ứng của món, nguyên liệu, mùa, giấy phép ATTP, cờ tài trợ, điểm thẩm định | **ĐỘNG hoàn toàn** | **Quản trị viên (Admin)** thêm/sửa/xóa trực tiếp trên Web Quản trị. |
| **Bảng liên kết 15 kiểu thời tiết × Nhóm món ăn** (bao gồm nhóm món mới tạo thêm) | **ĐỘNG hoàn toàn** | **Quản trị viên (Admin)** tự bật/tắt trên Web Quản trị (hệ thống tôn trọng 100% cấu hình DB). |
| **Luật ngữ cảnh nâng cao** (`context_rules`: dải nhiệt độ, thời tiết, buổi ăn → nhóm món & tag gợi ý) | **ĐỘNG hoàn toàn** | **Quản trị viên (Admin)** tự tạo, sửa, bật/tắt, xóa trên Web Quản trị. |
| **Trọng số chấm điểm, tỷ lệ pha trộn (Nhãn vs Luật), trần ngân sách và điểm thưởng/phạt** | **ĐỘNG hoàn toàn** | **Quản trị viên (Admin)** chỉnh trực tiếp trên Web Quản trị (tab *Gợi ý & Thời tiết → Trọng số & Ngân sách*), có nút **Khôi phục mặc định**. |
| **Quy tắc Dị ứng** (nhóm cha–con, alias, từ khóa bắt dị ứng, từ khóa loại trừ) & **Tag / Từ khóa tự động** | **ĐỘNG hoàn toàn** | **Quản trị viên (Admin)** tự thêm/sửa/gộp/xóa trên Web Quản trị (*Nguyên liệu & Dị ứng* và *Tag & Từ khóa*). |
| Thời tiết thực tế và kho mẫu thời tiết theo giờ | **ĐỘNG hoàn toàn** | Tự động cập nhật từ dịch vụ thời tiết Open-Meteo (dự phòng OpenWeatherMap) theo vị trí; Admin tra cứu/quản lý kho mẫu trên Web. |
| Điểm Gu cá nhân, món thả tim, hồ sơ sức khỏe, dị ứng, túi tiền | **ĐỘNG hoàn toàn** | **Người dùng (Thực khách)** tự thay đổi khi chỉnh hồ sơ hoặc bấm xem/thích món trên ứng dụng Mobile. |
| 6 khung giờ bữa ăn chuẩn, công thức Mifflin-St Jeor / PAL, hàm suy giảm khoảng cách/Softmax, vector 7 số thời tiết & mô hình Random Forest (15 nhãn) | **CỐ ĐỊNH trong mã nguồn** | **Kỹ sư hệ thống** quản lý trong code/model (chuẩn dinh dưỡng, toán học & khí tượng ít thay đổi; riêng mô hình học máy có script huấn luyện lại khi cần). |
