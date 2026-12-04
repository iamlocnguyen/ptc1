# Sơ đồ Hoạt động Hệ thống (UML Activity Diagrams) - PTC1

Tài liệu này mô tả chi tiết các **Sơ đồ Hoạt động (Activity Diagrams)** của Hệ thống gợi ý ẩm thực thông minh PTC1 theo chuẩn **UML 2.5**, phản ánh chính xác 100% luồng nghiệp vụ và mã nguồn thực tế tại `server/app/`, `mobile/lib/` và `web/src/`.

---

## Danh mục Sơ đồ Hoạt động

1. [Sơ đồ 1: Luồng Hoạt động Tổng thể Hệ sinh thái PTC1](#1-sơ-đồ-1-luồng-hoạt-động-tổng-thể-hệ-sinh-thái-ptc1)
2. [Sơ đồ 2: Luồng Khởi động & Điều hướng Phân quyền (Guest vs Thực khách)](#2-sơ-đồ-2-luồng-khởi-động--điều-hướng-phân-quyền-guest-vs-thực-khách)
3. [Sơ đồ 3: Thuật toán Gợi ý Đa tầng CARS theo Ngữ cảnh Thời tiết & Dinh dưỡng](#3-sơ-đồ-3-thuật-toán-gợi-ý-đa-tầng-cars-theo-ngữ-cảnh-thời-tiết--dinh-dưỡng)
4. [Sơ đồ 4: Tìm kiếm Không gian PostGIS & Dẫn đường Bản đồ Hybrid](#4-sơ-đồ-4-tìm-kiếm-không-gian-postgis--dẫn-đường-bản-đồ-hybrid)
5. [Sơ đồ 5: Khảo sát Thể trạng Onboarding & Tính toán Chỉ số BMI](#5-sơ-đồ-5-khảo-sát-thể-trạng-onboarding--tính-toán-chỉ-số-bmi)
6. [Sơ đồ 6: Quản trị Vận hành Cổng Web Admin](#6-sơ-đồ-6-quản-trị-vận-hành-cổng-web-admin)
7. [Sơ đồ 7: Hệ thống Tin nhắn Thông báo Toàn nền tảng](#7-sơ-đồ-7-hệ-thống-tin-nhắn-thông-báo-toàn-nền-tảng)

---

## 1. Sơ đồ 1: Luồng Hoạt động Tổng thể Hệ sinh thái PTC1

Mô tả sự tương tác phân luồng giữa 3 nhóm tác nhân chính: **Khách vãng lai (Guest)**, **Thực khách (User)**, và **Quản trị viên (Admin)** qua hệ thống Backend trung tâm.

![Sơ đồ Hoạt động Tổng thể Hệ sinh thái PTC1](../diagrams/act-overall.png)

> 💡 *Xem ảnh vector độ nét cao, phóng to không vỡ nét: [act-overall.svg](../diagrams/act-overall.svg)*

<details>
<summary><b>Nhấn vào đây để xem mã nguồn Mermaid</b></summary>

```mermaid
flowchart TD
    StartNode((●)) --> CheckClient{"Tác nhân truy cập"}

    %% Phân hệ Mobile
    CheckClient -->|"Người dùng Mobile"| LaunchApp["Khởi chạy ứng dụng Flutter"]
    LaunchApp --> CheckLogin{"Đã đăng nhập tài khoản?"}

    CheckLogin -->|"Chưa (Khách vãng lai)"| GuestMode["Duyệt chế độ Guest<br>(Chỉ hiện quán tài trợ is_sponsor=true)"]
    CheckLogin -->|"Đã đăng nhập"| UserMode["Duyệt chế độ Thực khách đầy đủ<br>(Đọc hồ sơ BMI, dị ứng, khẩu vị)"]

    GuestMode --> MobileTabs["Truy cập 4 Tab Navigation<br>(Trang chủ, Bản đồ, Đã lưu, Tài khoản)"]
    UserMode --> MobileTabs

    MobileTabs --> ActionExplore["Khám phá Gợi ý CARS<br>(Thời tiết, Vị trí GPS, Dinh dưỡng)"]
    MobileTabs --> ActionMap["Tra cứu Bản đồ & Dẫn đường OSRM"]
    MobileTabs --> ActionFav["Quản lý Quán & Món Yêu thích"]
    MobileTabs --> ActionAccount["Khảo sát Onboarding & Cập nhật Hồ sơ"]

    %% Phân hệ Web Admin
    CheckClient -->|"Quản trị viên Web"| LaunchWeb["Truy cập Web Admin (Vue 3)"]
    LaunchWeb --> LoginAdmin["Đăng nhập Tài khoản Quản trị"]
    LoginAdmin --> VerifyAdmin{"Xác thực RoleLevel"}
    VerifyAdmin -->|"Không hợp lệ"| LoginAdminError["Báo lỗi & Từ chối truy cập"] --> EndFail((⨂))
    VerifyAdmin -->|"Hợp lệ"| AdminDashboard["Vào Bảng điều khiển Quản trị"]
    
    AdminDashboard --> ManageRest["Quản lý Quán ăn & Tải ảnh Cloudinary"]
    AdminDashboard --> ManageDishes["Quản lý Thực đơn & Nhóm nguyên liệu"]
    AdminDashboard --> ManageRules["Cấu hình Luật Thời tiết (Weather Rules)"]
    AdminDashboard --> ManageNotify["Phát Thông báo Tin nhắn Toàn hệ thống"]

    %% Điểm kết thúc
    ActionExplore --> EndSystem((◉))
    ActionMap --> EndSystem
    ActionFav --> EndSystem
    ActionAccount --> EndSystem
    ManageRest --> EndSystem
    ManageDishes --> EndSystem
    ManageRules --> EndSystem
    ManageNotify --> EndSystem
```
</details>

---

## 2. Sơ đồ 2: Luồng Khởi động & Điều hướng Phân quyền (Guest vs Thực khách)

Mô tả chi tiết chu trình khởi chạy tại `mobile/lib/shell/main_shell.dart`, đọc trạng thái bộ nhớ đệm cục bộ `SharedPreferences`, xử lý quyền truy cập quán tài trợ (theo **REQ-016**) và điều phối 4 Tab chính.

![Sơ đồ Khởi động và Phân quyền Mobile App](../diagrams/act-auth-nav.png)

> 💡 *Xem ảnh vector độ nét cao, phóng to không vỡ nét: [act-auth-nav.svg](../diagrams/act-auth-nav.svg)*

<details>
<summary><b>Nhấn vào đây để xem mã nguồn Mermaid</b></summary>

```mermaid
flowchart TD
    Start((●)) --> InitApp["Khởi tạo App & Nạp SharedPreferences"]
    InitApp --> ReadSession["Đọc token & session_id đã lưu"]
    ReadSession --> HasToken{"Tồn tại phiên hợp lệ?"}

    HasToken -->|"Không"| SetGuest["Thiết lập State: currentUser = null<br>(Chế độ Khách vãng lai)"]
    HasToken -->|"Có"| LoadProfile["Gọi GET /api/v1/users/{user_id}/profile<br>Nạp hồ sơ thể trạng, BMI, Dị ứng"]
    LoadProfile --> SetUser["Thiết lập State: currentUser != null<br>(Chế độ Thực khách)"]

    SetGuest --> RenderShell["Render MainShell (Giao diện 4 Tab Navigation)"]
    SetUser --> RenderShell

    RenderShell --> TabSelect{"Người dùng chọn Tab nào?"}

    %% Tab 1: Trang chủ & Khám phá
    TabSelect -->|"Tab 1: Trang chủ / Khám phá"| CheckSponsor1{"currentUser == null?"}
    CheckSponsor1 -->|"Đúng (Guest)"| FilterSponsor1["Lọc danh sách: Chỉ lấy quán is_sponsor = true"]
    CheckSponsor1 -->|"Sai (User)"| ShowAll1["Hiển thị toàn bộ 200+ quán ăn & Món AI gợi ý"]
    FilterSponsor1 --> ViewHome["Hiển thị Weather Card, Lucky Pick & Danh sách quán"]
    ShowAll1 --> ViewHome

    %% Tab 2: Bản đồ
    TabSelect -->|"Tab 2: Bản đồ tương tác"| CheckSponsor2{"currentUser == null?"}
    CheckSponsor2 -->|"Đúng (Guest)"| FilterSponsor2["Chỉ vẽ Marker các quán is_sponsor = true"]
    CheckSponsor2 -->|"Sai (User)"| ShowAll2["Vẽ toàn bộ Marker quán ăn trên địa bàn"]
    FilterSponsor2 --> ViewMap["Hiển thị Bản đồ OpenStreetMap & Pin giọt nước"]
    ShowAll2 --> ViewMap

    %% Tab 3: Yêu thích
    TabSelect -->|"Tab 3: Đã lưu (Favourites)"| CheckAuthFav{"currentUser == null?"}
    CheckAuthFav -->|"Đúng"| PromptLoginFav["Hiển thị lời nhắc đăng nhập<br>hoặc danh sách lưu tạm Offline"]
    CheckAuthFav -->|"Sai"| ShowFavs["Hiển thị 2 Tab: Quán yêu thích & Món yêu thích<br>(Đồng bộ 2 chiều SharedPreferences & API)"]

    %% Tab 4: Tài khoản
    TabSelect -->|"Tab 4: Cá nhân (Account)"| CheckAuthAcc{"currentUser == null?"}
    CheckAuthAcc -->|"Đúng"| ShowGuestCard["Hiển thị Thẻ Khách vãng lai<br>Nút Đăng nhập / Đăng ký<br>Nút Đăng nhập 1 chạm"]
    CheckAuthAcc -->|"Sai"| ShowUserProfile["Hiển thị Avatar, Chỉ số BMI, Thể trạng<br>Nút Khảo sát Onboarding & Đăng xuất"]

    ViewHome --> EndTab((◉))
    ViewMap --> EndTab
    PromptLoginFav --> EndTab
    ShowFavs --> EndTab
    ShowGuestCard --> EndTab
    ShowUserProfile --> EndTab
```
</details>

---

## 3. Sơ đồ 3: Thuật toán Gợi ý Đa tầng CARS theo Ngữ cảnh Thời tiết & Dinh dưỡng

Đây là **trái tim nghiệp vụ** của nền tảng PTC1, hiện thực hóa tại `server/app/services/recommendation_service.py` và `server/app/services/weather_service.py`. Luồng xử lý qua 4 tầng lọc nghiêm ngặt:

![Thuật toán Gợi ý Đa tầng CARS](../diagrams/act-cars-recommendation.png)

> 💡 *Xem ảnh vector độ nét cao, phóng to không vỡ nét: [act-cars-recommendation.svg](../diagrams/act-cars-recommendation.svg)*

<details>
<summary><b>Nhấn vào đây để xem mã nguồn Mermaid</b></summary>

```mermaid
flowchart TD
    Start((●)) --> InputContext["Thu nhận Bộ thông số Ngữ cảnh đầu vào:<br>- Tọa độ GPS (lat, lon)<br>- Thời gian thực (giờ trong ngày)<br>- ID người dùng (user_id nếu có)"]

    %% Tầng 1: Ngữ cảnh Khí tượng & Bữa ăn
    subgraph Layer1 ["Tầng 1: Nhận diện Ngữ cảnh Khí tượng & Bữa ăn"]
        InputContext --> GetWeather["Lấy dữ liệu thời tiết hiện tại<br>(Nhiệt độ, Độ ẩm, Mùa, Trạng thái thời tiết)"]
        GetWeather --> MatchMeal["Xác định Bữa ăn theo khung giờ:<br>Sáng (06-10h), Trưa (10-14h), Chiều (14-17h), Tối (17-22h), Đêm"]
        MatchMeal --> QueryRules["Truy vấn Bảng weather_rules:<br>Tìm các CategoryId phù hợp với Nhiệt độ + Mùa"]
    end

    %% Tầng 2: Lọc Không gian PostGIS
    subgraph Layer2 ["Tầng 2: Lọc Không gian Không giới hạn PostGIS"]
        QueryRules --> PostGISQuery["Truy vấn CSDL với hàm ST_DWithin & ST_Distance:<br>Lọc các quán ăn trong bán kính radius (km/m)"]
        PostGISQuery --> FilterOpen["Kiểm tra giờ mở cửa (is_open / open_status)"]
        FilterOpen --> CheckGuestStatus{"Người dùng là Guest?"}
        CheckGuestStatus -->|"Đúng"| FilterSponsorOnly["Loại bỏ quán không có tài trợ (is_sponsor == false)"]
        CheckGuestStatus -->|"Sai"| KeepAllRestaurants["Giữ lại toàn bộ quán ăn đủ điều kiện"]
    end

    %% Tầng 3: Lọc Ràng buộc Y tế & Dinh dưỡng
    subgraph Layer3 ["Tầng 3: Bộ lọc Ràng buộc Sức khỏe Cá nhân"]
        FilterSponsorOnly --> HasUserProfile{"Có hồ sơ thể trạng User?"}
        KeepAllRestaurants --> HasUserProfile
        
        HasUserProfile -->|"Có hồ sơ"| AllergenCheck["Kiểm tra Dị ứng Thực phẩm:<br>So khớp user.allergies với dish.allergens & dish_ingredients"]
        AllergenCheck --> RemoveAllergens["LOẠI BỎ TRIỆT ĐỂ các món ăn chứa thành phần dị ứng"]
        
        RemoveAllergens --> SpicyCheck["Kiểm tra Ngưỡng chịu cay:<br>So sánh dish.spicy_level với user.spicy_tolerance"]
        SpicyCheck --> CaloriesCheck["So khớp Calo với BMI người dùng:<br>- Thừa cân/Béo phì: Ưu tiên món <= 500 kcal, thanh đạm<br>- Gầy: Ưu tiên món giàu đạm và dinh dưỡng"]
        
        HasUserProfile -->|"Khách vãng lai / Chưa khảo sát"| GeneralRules["Áp dụng tập luật khuyến nghị đại chúng mặc định"]
    end

    %% Tầng 4: Xếp hạng Điểm số Tổng hợp
    subgraph Layer4 ["Tầng 4: Xếp hạng Đa tiêu chí (Scoring & Ranking)"]
        CaloriesCheck --> CalcScore["Tính Điểm Khuyến nghị Tổng hợp (Score):<br>Score = W_weather * S_weather + W_dist * S_dist + W_rating * S_rating + W_sponsor"]
        GeneralRules --> CalcScore
        CalcScore --> SortDishes["Sắp xếp giảm dần theo Score"]
        SortDishes --> TopK["Cắt tỉa lấy Top K món ăn & quán ăn xuất sắc nhất"]
    end

    TopK --> ReturnPayload["Đóng gói DTO Response:<br>- Danh sách món ăn kèm calo, dị ứng, độ cay<br>- Quán ăn kèm khoảng cách chính xác mét/km"]
    ReturnPayload --> OutputDisplay["Hiển thị trực quan trên Mobile (Card Lucky Pick, Hero Banner)"]
    OutputDisplay --> Finish((◉))
```
</details>

---

## 4. Sơ đồ 4: Tìm kiếm Không gian PostGIS & Dẫn đường Bản đồ Hybrid

Mô tả luồng tương tác trên `mobile/lib/screens/map_screen.dart`, kết hợp giữa tìm kiếm dữ liệu quán nội bộ, Geocoding và dịch vụ vẽ đường đi bộ OSRM.

![Tìm kiếm Không gian và Dẫn đường Bản đồ Hybrid](../diagrams/act-map-routing.png)

> 💡 *Xem ảnh vector độ nét cao, phóng to không vỡ nét: [act-map-routing.svg](../diagrams/act-map-routing.svg)*

<details>
<summary><b>Nhấn vào đây để xem mã nguồn Mermaid</b></summary>

```mermaid
flowchart TD
    Start((●)) --> OpenMap["Mở Màn hình Bản đồ (MapScreen)"]
    OpenMap --> HasRouteRequest{"Có routeRequestId chuyển từ màn khác sang?"}

    %% Nhánh 1: Tự động vẽ lộ trình từ Chi tiết quán / Trang chủ
    HasRouteRequest -->|"Có (Auto-route)"| FocusDest["Đặt điểm đến: Tọa độ Quán ăn mục tiêu"]
    FocusDest --> GetUserPos["Xác định vị trí hiện tại (GPS / Mặc định HVNNVN)"]
    GetUserPos --> CallOSRM["Gọi API dẫn đường OSRM Walking Route"]
    CallOSRM --> RenderPolyline["Vẽ đường Polyline màu xanh Teal trên bản đồ"]
    RenderPolyline --> OpenDestSheet["Mở Bottom Sheet thông tin quán đích"]
    OpenDestSheet --> UserInteract

    %% Nhánh 2: Tương tác tự do trên bản đồ
    HasRouteRequest -->|"Không"| LoadPins["Tải danh sách quán & Vẽ Pin giọt nước Google Maps"]
    LoadPins --> UserAction{"Hành động của Người dùng"}

    UserAction -->|"Chạm vào một điểm trên bản đồ"| TapMap["Sự kiện onMapTap(lat, lon)"]
    TapMap --> ReverseGeo["Gọi Reverse Geocoding OSM Nominatim"]
    ReverseGeo --> ShowCoord["Hiển thị địa chỉ / tọa độ lên Thanh vị trí Read-only"]
    ShowCoord --> MoveMarker["Cập nhật Pin đánh dấu vị trí chọn"]

    UserAction -->|"Bấm vào một Pin quán ăn"| TapPin["Chọn quán ăn r"]
    TapPin --> HighlightPin["Phát sáng Pin được chọn & Đổi nhãn thanh vị trí thành Tên quán"]
    HighlightPin --> OpenSheet["Mở Bottom Sheet chi tiết tóm tắt quán:<br>- Tên, địa chỉ, khoảng cách, reviews<br>- Nút Lưu yêu thích (Bookmark)<br>- Nút Chỉ đường"]

    OpenSheet --> ClickSheet{"Bấm nút trên Bottom Sheet"}
    ClickSheet -->|"Lưu yêu thích"| ToggleFav["Đổi trạng thái Yêu thích (Sync local + API)"]
    ClickSheet -->|"Chỉ đường"| TriggerRoute["Kích hoạt vẽ đường OSRM tới quán"] --> CallOSRM

    UserInteract{"Tiếp tục tương tác?"}
    UserInteract -->|"Có"| UserAction
    UserInteract -->|"Thoát bản đồ"| EndNode((◉))
    MoveMarker --> UserInteract
    ToggleFav --> UserInteract
```
</details>

---

## 5. Sơ đồ 5: Khảo sát Thể trạng Onboarding & Tính toán Chỉ số BMI

Mô tả quy trình thu thập dữ liệu sức khỏe người dùng qua `mobile/lib/screens/nutrition_survey_screen.dart`, tự động phân loại BMI chuẩn WPRO và cập nhật hồ sơ backend.

![Khảo sát Thể trạng Onboarding và Phân loại BMI](../diagrams/act-nutrition-survey.png)

> 💡 *Xem ảnh vector độ nét cao, phóng to không vỡ nét: [act-nutrition-survey.svg](../diagrams/act-nutrition-survey.svg)*

<details>
<summary><b>Nhấn vào đây để xem mã nguồn Mermaid</b></summary>

```mermaid
flowchart TD
    Start((●)) --> OpenSurvey["Người dùng mở Khảo sát Thể trạng & Dinh dưỡng"]
    OpenSurvey --> Step1["Bước 1: Nhập Chiều cao (cm) & Cân nặng (kg)"]
    Step1 --> Step2["Bước 2: Chọn Mức độ Vận động thể chất<br>(Ít vận động, Nhẹ, Vừa, Nặng)"]
    Step2 --> Step3["Bước 3: Chọn Ngưỡng ăn cay (0 -> 3 trái ớt)"]
    Step3 --> Step4["Bước 4: Chọn Danh mục Dị ứng thực phẩm<br>(Hải sản, Đậu phộng, Trứng, Sữa, Gluten...)"]
    Step4 --> Step5["Bước 5: Nhập Ngân sách tối đa cho một bữa ăn (VNĐ)"]

    Step5 --> ClickSubmit["Bấm 'Hoàn tất Khảo sát'"]
    ClickSubmit --> ValidateInput{"Dữ liệu hợp lệ?<br>(Chiều cao: 100-250cm, Cân nặng: 30-200kg)"}

    ValidateInput -->|"Không hợp lệ"| ShowError["Hiển thị thông báo nhắc nhở giá trị hợp lệ"] --> Step1
    ValidateInput -->|"Hợp lệ"| ComputeBMI["Backend / Mobile tính toán chỉ số:<br>BMI = Cân nặng (kg) / [Chiều cao (m)]²"]

    ComputeBMI --> ClassifyBMI{"Phân loại chỉ số BMI theo chuẩn WPRO"}
    ClassifyBMI -->|"BMI < 18.5"| Underweight["Gầy / Thiếu cân<br>(Gợi ý: Món giàu năng lượng & đạm)"]
    ClassifyBMI -->|"18.5 <= BMI < 23.0"| Normal["Bình thường / Cân đối<br>(Gợi ý: Thực đơn dinh dưỡng cân bằng)"]
    ClassifyBMI -->|"23.0 <= BMI < 25.0"| Overweight["Thừa cân<br>(Gợi ý: Giảm béo, tăng chất xơ)"]
    ClassifyBMI -->|"BMI >= 25.0"| Obese["Béo phì<br>(Gợi ý: Hạn chế Calo <= 500 kcal, ít dầu mỡ)"]

    Underweight --> SaveProfile["Gửi PUT /api/v1/users/{user_id}/profile<br>Lưu trữ BMI, Dị ứng, Khẩu vị vào CSDL"]
    Normal --> SaveProfile
    Overweight --> SaveProfile
    Obese --> SaveProfile

    SaveProfile --> CacheLocal["Lưu bản sao vào SharedPreferences"]
    CacheLocal --> UpdateUI["Cập nhật tức thì nhãn thể chất trên Tab Cá nhân"]
    UpdateUI --> TriggerRecalc["Kích hoạt làm mới thuật toán CARS gợi ý món phù hợp"]
    TriggerRecalc --> EndSurvey((◉))
```
</details>

---

## 6. Sơ đồ 6: Quản trị Vận hành Cổng Web Admin

Mô tả luồng tương tác trên Cổng Quản trị Web Admin (Vue 3 + TypeScript), bao gồm xác thực phiên làm việc, quản lý thực đơn, tải ảnh lên Cloudinary và cấu hình luật thời tiết.

![Quản trị Vận hành Cổng Web Admin](../diagrams/act-web-admin.png)

> 💡 *Xem ảnh vector độ nét cao, phóng to không vỡ nét: [act-web-admin.svg](../diagrams/act-web-admin.svg)*

<details>
<summary><b>Nhấn vào đây để xem mã nguồn Mermaid</b></summary>

```mermaid
flowchart TD
    Start((●)) --> AccessWeb["Truy cập Cổng Quản trị Web Admin"]
    AccessWeb --> CheckAdminSession{"Phiên đăng nhập còn hiệu lực?<br>(Thời gian hết hạn 8 giờ)"}

    CheckAdminSession -->|"Hết hạn / Chưa đăng nhập"| AdminLoginForm["Nhập Email Quản trị & Mật khẩu"]
    AdminLoginForm --> CallLogin["Gửi POST /api/v1/auth/admin/login"]
    CallLogin --> AuthResult{"Đúng thông tin?"}
    AuthResult -->|"Sai"| ShowAuthFail["Báo lỗi sai thông tin đăng nhập"] --> AdminLoginForm
    AuthResult -->|"Đúng"| StoreAdminToken["Lưu access_token & Khởi tạo phiên 8h"] --> DashboardView

    CheckAdminSession -->|"Còn hiệu lực"| DashboardView["Bảng điều khiển Tổng quan (Overview Tab)"]

    DashboardView --> AdminTabs{"Chọn Tab Nghiệp vụ"}

    %% Tab Quán ăn
    AdminTabs -->|"Tab Quán ăn"| RestManage["Xem danh sách quán, lọc theo trạng thái mở/đóng"]
    RestManage --> RestAction{"Hành động"}
    RestAction -->|"Thêm / Sửa quán"| RestForm["Điền thông tin: Tên, Tọa độ, Giờ mở cửa, Tài trợ"]
    RestAction -->|"Bật/Tắt hoạt động"| ToggleRest["Click 1 chạm Toggle Active Status"]
    RestForm --> SaveRest["Gửi POST /api/v1/restaurants hoặc PUT /api/v1/restaurants/{restaurant_id}"] --> RefreshRest["Làm mới danh sách quán"]

    %% Tab Thực đơn
    AdminTabs -->|"Tab Thực đơn (Dishes)"| DishManage["Xem danh sách món ăn & Lọc theo quán"]
    DishManage --> DishAction{"Thao tác món"}
    DishAction -->|"Tải ảnh đại diện"| UploadImg["Kéo thả / Chọn ảnh thiết bị (ImageUploadInput.vue)"]
    UploadImg --> CallUploadAPI["Gửi POST /api/v1/admin/upload-image"]
    CallUploadAPI --> CloudinaryCheck{"Cloudinary khả dụng?"}
    CloudinaryCheck -->|"Có"| CloudinarySave["Lưu ảnh lên Cloudinary CDN & Nhận URL an toàn"]
    CloudinaryCheck -->|"Không (Offline)"| LocalSave["Lưu ảnh vào thư mục server /uploads tĩnh"]
    CloudinarySave --> FillDishForm["Điền thông tin món: Tên, Giá, Calo, Độ cay, Dị ứng"]
    LocalSave --> FillDishForm
    FillDishForm --> SaveDish["Gửi POST /api/v1/restaurants/{restaurant_id}/dishes hoặc PUT /api/v1/dishes/{dish_id}"] --> RefreshDish["Cập nhật danh sách thực đơn"]

    %% Tab Luật thời tiết
    AdminTabs -->|"Tab Luật thời tiết"| WeatherManage["Xem danh sách Luật ánh xạ Mùa - Nhiệt độ - Danh mục"]
    WeatherManage --> RuleAction{"Cấu hình luật"}
    RuleAction -->|"Thêm luật mới"| RuleForm["Chọn Mùa (Xuân/Hạ/Thu/Đông), Khoảng nhiệt độ, Category đề xuất"]
    RuleForm --> SaveRule["Gửi POST /api/v1/context-rules"] --> RefreshRules["Cập nhật luật hệ thống"]

    %% Điểm kết thúc
    RefreshRest --> EndAdmin((◉))
    ToggleRest --> EndAdmin
    RefreshDish --> EndAdmin
    RefreshRules --> EndAdmin
```
</details>

---

## 7. Sơ đồ 7: Hệ thống Tin nhắn Thông báo Toàn nền tảng

Mô tả kiến trúc thông báo tin nhắn một chiều toàn nền tảng (theo **TASK-044**), từ khâu Admin phát hành thông báo đến chuông thông báo có Badge đỏ trên Mobile App.

![Hệ thống Tin nhắn Thông báo Toàn nền tảng](../diagrams/act-notifications.png)

> 💡 *Xem ảnh vector độ nét cao, phóng to không vỡ nét: [act-notifications.svg](../diagrams/act-notifications.svg)*

<details>
<summary><b>Nhấn vào đây để xem mã nguồn Mermaid</b></summary>

```mermaid
flowchart TD
    Start((●)) --> AdminAction["Admin đăng thông báo mới qua API POST /api/v1/notifications"]
    AdminAction --> InsertDB["Ghi bản ghi vào bảng notifications:<br>(id, title, message, is_active=true, created_at)"]
    InsertDB --> MobileLaunch["Người dùng mở Mobile App (HomeScreen)"]

    MobileLaunch --> FetchNotif["NotificationService gọi GET /api/v1/notifications"]
    FetchNotif --> ReadLocalReadList["Đọc read_notification_ids từ SharedPreferences"]
    ReadLocalReadList --> CalcUnread["So sánh danh sách Server với danh sách Đã đọc:<br>unreadCount = Số thông báo chưa có trong cache đã đọc"]

    CalcUnread --> HasUnread{"unreadCount > 0?"}
    HasUnread -->|"Đúng"| ShowBadge["Hiển thị Chuông AppNotificationBell kèm Badge đỏ chứa số lượng"]
    HasUnread -->|"Sai"| ShowBellPlain["Hiển thị Chuông bình thường, không có Badge"]

    ShowBadge --> UserClickBell["Người dùng bấm vào nút Chuông thông báo"]
    ShowBellPlain --> UserClickBell

    UserClickBell --> OpenNotifScreen["Điều hướng mở NotificationScreen"]
    OpenNotifScreen --> DisplayList["Hiển thị danh sách thông báo xếp theo thời gian mới nhất"]

    DisplayList --> UserChoice{"Hành động trên màn hình thông báo"}
    UserChoice -->|"Bấm vào 1 thông báo"| MarkOne["Thêm ID thông báo vào read_notification_ids"]
    UserChoice -->|"Bấm 'Đánh dấu tất cả đã đọc'"| MarkAll["Thêm TOÀN BỘ ID thông báo vào read_notification_ids"]
    UserChoice -->|"Kéo để làm mới (Pull-to-refresh)"| FetchNotif

    MarkOne --> SaveLocalPrefs["Ghi cập nhật vào SharedPreferences"]
    MarkAll --> SaveLocalPrefs
    SaveLocalPrefs --> NotifyListeners["Gọi notifyListeners() cập nhật trạng thái UI"]
    NotifyListeners --> ClearBadge["Ẩn Badge đỏ trên HomeScreen TopBar"]
    ClearBadge --> EndNotif((◉))
```
</details>

---

## 8. Bảng Tổng hợp Tác nhân và Quyền hạn theo Luồng Hoạt động

| Luồng Hoạt động | Khách vãng lai (Guest) | Thực khách (User) | Quản trị viên (Admin) |
| :--- | :---: | :---: | :---: |
| **1. Khởi động & Phân quyền** | Chỉ xem quán tài trợ (`is_sponsor = true`) | Xem toàn bộ quán ăn | Quản trị toàn quyền trên Web |
| **2. Gợi ý CARS** | Gợi ý theo thời tiết & vị trí (Bộ lọc mở) | Gợi ý cá nhân hóa theo BMI & Dị ứng | Cấu hình tập luật `weather_rules` |
| **3. Bản đồ & Dẫn đường** | Xem quán tài trợ, tra cứu vị trí, OSRM | Xem toàn bộ quán, OSRM, lưu yêu thích | Chỉnh sửa tọa độ quán, bán kính phục vụ |
| **4. Khảo sát Onboarding** | Được gợi ý đăng nhập để lưu trữ | Khảo sát, tính BMI, lưu dị ứng & khẩu vị | Xem danh sách người dùng & hồ sơ |
| **5. Yêu thích (Favourites)** | Lưu cục bộ tạm thời | Đồng bộ 2 chiều Local + Backend | Không áp dụng |
| **6. Thông báo** | Nhận & đọc thông báo hệ thống | Nhận & đọc thông báo hệ thống | Đăng / Sửa / Xóa thông báo |
