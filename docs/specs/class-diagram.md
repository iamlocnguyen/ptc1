# Sơ đồ Lớp Hệ thống (UML Class Diagram) - PTC1

Tài liệu này lưu trữ toàn bộ thiết kế hướng đối tượng (Object-Oriented Design), **Sơ đồ Lớp Hệ thống (UML Class Diagram 2.5)**, từ điển thuộc tính & phương thức (Class Dictionary) bám sát **100% mã nguồn thực tế** tại thư mục `server/app/`.

---

## 1. Tổng quan Thiết kế

- **Chuẩn UML 2.5 Quốc tế:** Sử dụng đúng cú pháp và biểu tượng UML Class Diagram (`classDiagram`), bao gồm:
  - **Tên lớp (PascalCase):** `User`, `Admin`, `Restaurant`, `Category`, `Dish`, `UserService`, `DishService`...
  - **Ký hiệu phạm vi truy cập (Visibility):** `+` (public), `-` (private), `#` (protected).
  - **Kế thừa / Khái quát hóa (Generalization):** `BaseModelMixin <|-- Restaurant`, `BaseModelMixin <|-- Category`, `BaseModelMixin <|-- Dish`.
  - **Kết hợp & Chứa đựng (Composition / Aggregation):** `Restaurant "1" *-- "0..*" Dish`, `Category "1" o-- "0..*" Dish`.
  - **Phụ thuộc nghiệp vụ (Dependency):** `DishService ..> Dish`, `UserService ..> RoleLoginResponse`.
- **Phân tách 3 tầng kiến trúc:**
  1. **Domain Models (SQLAlchemy ORM):** Ánh xạ bảng quan hệ và kiểu không gian PostGIS (`GEOGRAPHY(POINT, 4326)`).
  2. **Service Layer:** Logic nghiệp vụ, validation và điều phối cơ sở dữ liệu.
  3. **Schemas & DTOs (Pydantic v2):** Hợp đồng dữ liệu API request và response.
- **Xác thực phiên (Session Management):** Phản hồi đăng nhập qua `RoleLoginResponse` với mã phiên ngẫu nhiên `session_id` (UUID4 hex 32 ký tự).

---

## 2. Sơ đồ Lớp Hệ thống (UML Class Diagram)

![Sơ đồ Lớp Hệ thống PTC1](../diagrams/class-diagram.png)

> 💡 *Bạn có thể xem bản vẽ vector sắc nét, phóng to không vỡ nét tại [class-diagram.svg](../diagrams/class-diagram.svg)*

<details open>
<summary><b>Nhấn vào đây để xem mã nguồn sơ đồ (Mermaid code)</b></summary>

```mermaid
classDiagram
    direction TB

    class User {
        +int id
        +str email
        +str hashed_password
        +str status
        +str full_name
        +str phone
        +str avatar_url
        +float height_cm
        +float weight_kg
        +str gender
        +int birth_year
        +str activity_level
        +str target_goal
        +str spicy_tolerance
        +str budget_range
        +List~str~ dietary_preferences
        +List~str~ allergies
        +bool is_onboarded
        +datetime onboarded_at
        +datetime created_at
        +datetime updated_at
    }

    class Admin {
        +int id
        +str email
        +str hashed_password
        +str full_name
        +bool is_active
        +datetime created_at
    }

    class Restaurant {
        +int id
        +str name
        +str address
        +float latitude
        +float longitude
        +Geography location
        +str phone
        +str description
        +str image_url
        +time open_time
        +time close_time
        +List~str~ service_licenses
        +bool is_sponsor
        +float rating
        +Optional~float~ admin_rating
        +Optional~float~ seed_rating
        +str maps_url
        +str coords_source
        +int reviews_count
        +int seed_reviews_count
        +int closure_reports_count
        +bool is_closure_highlighted
        +Optional~bool~ is_open
        +str open_status
        +str open_status_raw
        +bool is_active
        +datetime created_at
    }

    class Category {
        +int id
        +str name
        +str description
        +int display_order
        +bool is_active
        +datetime created_at
    }

    class Dish {
        +int id
        +int restaurant_id
        +Optional~int~ category_id
        +str name
        +float price
        +Optional~int~ calories
        +str description
        +str image_url
        +int spicy_level
        +List~str~ tags
        +List~str~ dietary_tags
        +List~str~ allergens
        +bool is_available
        +bool best_seller
        +datetime created_at
    }

    class MealType {
        +int id
        +str code
        +str name
        +str description
        +time start_time
        +time end_time
        +int sort_order
        +bool is_active
        +datetime created_at
    }

    class DishMealType {
        +int id
        +int dish_id
        +int meal_type_id
        +datetime created_at
    }

    class IngredientGroup {
        +int id
        +str name
        +str description
        +int display_order
        +bool is_active
        +datetime created_at
    }

    class Ingredient {
        +int id
        +Optional~int~ group_id
        +Optional~int~ weather_season_id
        +str name
        +str description
        +str allergen_group
        +bool is_active
        +datetime created_at
    }

    class DishIngredient {
        +int id
        +int dish_id
        +int ingredient_id
        +bool is_main
        +datetime created_at
    }

    class Season {
        +int id
        +str code
        +str name
        +str description
        +str start_date
        +str end_date
        +int sort_order
        +bool is_active
        +datetime created_at
    }

    class WeatherLabel {
        +int id
        +str code
        +str name
        +str description
        +bool is_active
        +datetime created_at
    }

    class CategoryWeatherLabel {
        +int id
        +int category_id
        +int weather_label_id
        +datetime created_at
    }

    class Weather {
        +int id
        +Optional~int~ season_id
        +Optional~int~ label
        +str code
        +str pattern_code
        +int hour
        +str name
        +str description
        +float temperature
        +float humidity
        +float precipitation
        +int weather_code
        +str condition
        +str icon
        +int sort_order
        +bool is_active
        +datetime created_at
    }

    class Opinion {
        +int id
        +int user_id
        +int category_id
        +bool hide
        +int score
        +datetime created_at
        +datetime updated_at
    }

    class FavouriteDish {
        +int id
        +int user_id
        +int dish_id
        +datetime created_at
    }

    class FavouriteRestaurant {
        +int id
        +int user_id
        +int restaurant_id
        +datetime created_at
    }

    class Review {
        +int id
        +int user_id
        +int restaurant_id
        +int rating
        +str comment
        +datetime created_at
        +datetime updated_at
    }

    class UserHistory {
        +int id
        +int user_id
        +int restaurant_id
        +str action_type
        +datetime created_at
    }

    class RestaurantReport {
        +int id
        +int restaurant_id
        +Optional~int~ user_id
        +str user_name
        +str device_id
        +str client_ip
        +str report_type
        +str note
        +str status
        +datetime created_at
        +Optional~datetime~ resolved_at
        +Optional~int~ resolved_by
    }

    class PrecomputedHubRestaurant {
        +int id
        +str hub_code
        +str hub_name
        +float hub_lat
        +float hub_lon
        +int restaurant_id
        +float walking_distance_m
        +float walking_duration_s
        +float straight_distance_m
        +int rank_order
        +bool is_fallback
        +datetime created_at
    }

    class Notification {
        +int id
        +str title
        +str message
        +bool is_active
        +datetime created_at
    }

    class ContextRule {
        +int id
        +str rule_code
        +str rule_name
        +str weather_condition
        +float min_temp
        +float max_temp
        +Optional~int~ meal_type_id
        +List~str~ suggested_tags
        +str suggested_categories
        +str user_intent
        +bool is_active
        +datetime created_at
    }

    class AlgorithmConfig {
        +int id
        +str config_key
        +dict weights_personalized
        +dict weights_cold_start
        +float weather_blend_category_pct
        +dict budget_ceilings
        +dict bonuses
        +List~dict~ allergen_rules
        +dict tag_keyword_rules
        +datetime updated_at
    }

    class SeedMeta {
        +str key
        +int version
        +datetime applied_at
    }

    class RoleLoginResponse {
        +str message
        +str role
        +str session_id
        +dict data
    }

    class DishCreate {
        +str name
        +int price
        +str description
        +str image_url
        +int category_id
        +int spicy_level
        +List~str~ dietary_tags
        +List~str~ meal_types
        +List~str~ allergens
        +List~str~ ingredients
        +bool is_available
        +bool best_seller
    }

    class DishResponse {
        +int id
        +int restaurant_id
        +int category_id
        +str name
        +float price
        +str description
        +str image_url
        +bool is_available
        +bool best_seller
        +int spicy_level
        +List~str~ tags
        +List~str~ dietary_tags
        +List~str~ meal_types
        +List~str~ allergens
        +List~str~ ingredients
        +datetime created_at
    }

    class RestaurantCreate {
        +str name
        +str address
        +float latitude
        +float longitude
        +str phone
        +str description
        +str image_url
        +time open_time
        +time close_time
        +bool is_sponsor
        +float rating
        +Optional~float~ admin_rating
        +str maps_url
        +str coords_source
        +int reviews_count
        +Optional~bool~ is_open
        +str open_status
        +str open_status_raw
    }

    class RestaurantResponse {
        +int id
        +str name
        +str address
        +float latitude
        +float longitude
        +str phone
        +str description
        +str image_url
        +time open_time
        +time close_time
        +bool is_sponsor
        +float rating
        +Optional~float~ admin_rating
        +str maps_url
        +str coords_source
        +int reviews_count
        +Optional~bool~ is_open
        +str open_status
        +str open_status_raw
        +bool is_active
        +datetime created_at
    }

    class CategoryCreate {
        +str name
        +str description
        +int display_order
        +bool is_active
    }

    class CategoryResponse {
        +int id
        +str name
        +str description
        +int display_order
        +bool is_active
        +int dish_count
        +datetime created_at
    }

    class UserService {
        +create_user(db, user_in) User
        +authenticate_user(db, email, password) User
        +get_user_by_email(db, email) User
        +seed_default_user(db) User
    }

    class AdminService {
        +authenticate_admin(db, email, password) Admin
        +get_system_stats(db) dict
        +get_all_users(db, skip, limit) List~User~
    }

    class RestaurantService {
        +create_restaurant(db, data) Restaurant
        +get_restaurant_by_id(db, restaurant_id) Restaurant
        +get_all_active_restaurants(db, skip, limit, active_only) List~Restaurant~
        +get_nearby_restaurants(db, lat, lon, radius_km) List~dict~
        +update_restaurant(db, restaurant_id, data) Restaurant
        +delete_restaurant(db, restaurant_id) bool
    }

    class DishService {
        +create_dish(db, restaurant_id, data) Dish
        +get_dishes_by_restaurant(db, restaurant_id, ...) List~Dish~
        +get_dish_by_id(db, dish_id) Dish
        +update_dish(db, dish_id, data) Dish
        +delete_dish(db, dish_id) bool
        +add_to_favourites(db, user_id, dish_id) FavouriteDish
        +remove_from_favourites(db, user_id, dish_id) bool
    }

    class CategoryService {
        +create_category(db, data) CategoryResponse
        +get_categories(db, is_active_only) List~CategoryResponse~
        +get_category_by_id(db, category_id) CategoryResponse
        +update_category(db, category_id, data) CategoryResponse
        +delete_category(db, category_id) None
    }

    class RecommendationService {
        +get_contextual_recommendations(db, lat, lon, user_id, ...) ContextualRecommendationResponse
        +get_curated_hub(db, lat, lon, user_id, ...) CuratedHubResponse
        +get_lucky_pick(db, lat, lon, user_id, ...) LuckyPickResponse
    }

    class MapService {
        +search(query, limit) MapSearchResponse
        +reverse(lat, lon) MapReverseResponse
        +get_walking_route_to_restaurant(...) RestaurantRouteResponse
    }

    class WeatherService {
        +fetch_current_weather(db, lat, lon) CurrentWeatherResponse
        +map_condition_to_code(temp, condition_main, ...) str
        +get_all_weathers(db, active_only, ...) List~Weather~
        +get_weathers_paged(db, ...) WeatherPagedResponse
    }

    class HubPrecomputeService {
        +sync_hub_presets(db, force, max_walking_distance_m) Dict
        +get_preset_restaurants(db, hub_code, limit) List~dict~
        -_fetch_osrm_table_chunk(hub_lat, hub_lon, destinations, timeout) List
    }

    Restaurant "1" *-- "0..*" Dish : contains
    Category "1" o-- "0..*" Dish : classifies
    Dish "1" *-- "0..*" DishMealType : served_at
    MealType "1" *-- "0..*" DishMealType : includes
    Dish "1" *-- "0..*" DishIngredient : contains
    Ingredient "1" *-- "0..*" DishIngredient : used_in
    IngredientGroup "1" o-- "0..*" Ingredient : groups
    Season "1" o-- "0..*" Ingredient : seasonal
    Season "1" o-- "0..*" Weather : categorizes
    WeatherLabel "1" o-- "0..*" Weather : classifies
    WeatherLabel "1" *-- "0..*" CategoryWeatherLabel : linked_to
    Category "1" *-- "0..*" CategoryWeatherLabel : suitable_for
    MealType "1" o-- "0..*" ContextRule : applies_to
    User "1" *-- "0..*" Opinion : configures
    Category "1" *-- "0..*" Opinion : scored_by
    User "1" *-- "0..*" FavouriteDish : saves
    Dish "1" *-- "0..*" FavouriteDish : referenced
    User "1" *-- "0..*" FavouriteRestaurant : saves
    Restaurant "1" *-- "0..*" FavouriteRestaurant : favourited
    User "1" *-- "0..*" Review : writes
    Restaurant "1" *-- "0..*" Review : reviewed
    User "1" *-- "0..*" UserHistory : logs
    Restaurant "1" *-- "0..*" UserHistory : visited
    Restaurant "1" *-- "0..*" RestaurantReport : reported
    User "0..1" o-- "0..*" RestaurantReport : submits
    Admin "0..1" o-- "0..*" RestaurantReport : resolves
    Restaurant "1" *-- "0..*" PrecomputedHubRestaurant : presets

    UserService ..> User : operates
    UserService ..> RoleLoginResponse : returns
    AdminService ..> Admin : operates
    AdminService ..> RoleLoginResponse : returns
    RestaurantService ..> Restaurant : operates
    RestaurantService ..> RestaurantCreate : accepts
    RestaurantService ..> RestaurantResponse : returns
    DishService ..> Dish : operates
    HubPrecomputeService ..> PrecomputedHubRestaurant : operates
    DishService ..> Category : checks
    DishService ..> DishCreate : accepts
    DishService ..> DishResponse : returns
    CategoryService ..> Category : operates
    CategoryService ..> CategoryCreate : accepts
    CategoryService ..> CategoryResponse : returns
```

</details>

---

## 3. Đặc Tả Chi Tiết Từng Lớp (Class Specifications)

### 3.1. Lớp Thực thể Domain Models (25 Bảng CSDL — Chuẩn 3NF)

#### `User` (`server/app/models/user.py`)
- **Vai trò:** Thực khách / Khách hàng sử dụng ứng dụng di động. Tích hợp chỉ số thể chất và khảo sát Onboarding.
- **Thuộc tính chính:**
  - `+id: int`: Định danh duy nhất (Primary Key).
  - `+email: str`: Email đăng nhập (Unique Index).
  - `+hashed_password: str`: Mật khẩu băm an toàn PBKDF2-HMAC-SHA256.
  - `+status: str`: Trạng thái tài khoản (`active` / `banned`, `ck_users_status`).
  - `+full_name: str`, `+phone: str`, `+avatar_url: str`: Thông tin liên hệ và ảnh đại diện.
  - `+height_cm: float`, `+weight_kg: float`, `+gender: str`, `+birth_year: int`: Chỉ số nhân trắc học.
  - `+activity_level: str`, `+target_goal: str`: Mức độ vận động và mục tiêu dinh dưỡng.
  - `+spicy_tolerance: str`, `+budget_range: str`: Khẩu vị cay và khung chi tiêu.
  - `+dietary_preferences: List[str]`, `+allergies: List[str]`: Mảng chế độ ăn kiêng và chất gây dị ứng.
  - `+is_onboarded: bool`, `+onboarded_at: datetime`: Trạng thái và thời điểm hoàn tất khảo sát Onboarding.
  - `+created_at: datetime`, `+updated_at: datetime`: Dấu thời gian hệ thống.

#### `Restaurant` (`server/app/models/restaurant.py`)
- **Vai trò:** Quán ăn ẩm thực trên hệ thống. Hỗ trợ dữ liệu không gian PostGIS và nhãn Nhà tài trợ.
- **Thuộc tính chính:**
  - `+id: int`, `+name: str`, `+address: str`: Định danh, tên và địa chỉ quán ăn.
  - `+latitude: float`, `+longitude: float`, `+location: Geography`: Tọa độ WGS84 và cột hình học PostGIS `POINT(SRID 4326)` có GiST Index phục vụ `ST_DWithin` / `ST_Distance`.
  - `+phone: str`, `+description: str`, `+image_url: str`: Thông tin giới thiệu và ảnh đại diện quán.
  - `+open_time: time`, `+close_time: time`: Giờ mở cửa và đóng cửa (`HH:MM`).
  - `+service_licenses: List[str]`: Mảng giấy phép dịch vụ (`TEXT[]` + GIN Index).
  - `+is_sponsor: bool`, `+rating: float`, `+admin_rating: float`, `+seed_rating: float`: Nhãn tài trợ và điểm đánh giá.
  - `+reviews_count: int`, `+closure_reports_count: int`, `+is_closure_highlighted: bool`: Thống kê đánh giá và báo cáo đóng cửa.
  - `+is_open: bool`, `+open_status: str`, `+is_active: bool`, `+created_at: datetime`: Trạng thái hoạt động.

#### `Category` (`server/app/models/category.py`)
- **Vai trò:** Nhóm danh mục món ăn toàn cục (Global Categories), không chứa `restaurant_id`, ràng buộc `lower(name)` duy nhất toàn hệ thống.

#### `Dish` (`server/app/models/dish.py`)
- **Vai trò:** Món ăn trong thực đơn của quán ăn.
- **Thuộc tính chính:**
  - `+id: int`, `+restaurant_id: int`, `+category_id: Optional[int]`: Khóa chính và khóa ngoại tới `Restaurant` (`CASCADE`), `Category` (`SET NULL`).
  - `+name: str`, `+price: float`, `+calories: Optional[int]`, `+spicy_level: int`: Tên, giá bán ($\ge 0$), năng lượng (Kcal) và độ cay (`0..3`).
  - `+tags: List[str]`, `+dietary_tags: List[str]`, `+allergens: List[str]`: Mảng nhãn CARS, chế độ ăn và chất dị ứng (`TEXT[]`).
  - `+is_available: bool`, `+best_seller: bool`, `+created_at: datetime`: Trạng thái phục vụ và món chủ lực.
- **Liên kết chuẩn 3NF:** Liên kết M:N với `MealType` qua `DishMealType` và với `Ingredient` qua `DishIngredient`.

#### Các lớp thực thể mở rộng & Ngữ cảnh (3NF)
- **Tương tác người dùng:** `Opinion` (điểm quan tâm và ẩn/hiện danh mục), `FavouriteDish`, `FavouriteRestaurant`, `Review`, `UserHistory` (lịch sử `view`, `click_route`, `check_in`), `RestaurantReport`.
- **Nguyên liệu & Mùa:** `IngredientGroup`, `Ingredient`, `DishIngredient`, `Season` (5 mùa chuẩn hóa).
- **Thời tiết & Ngữ cảnh CARS:** `WeatherLabel` (15 nhãn `0..14`), `CategoryWeatherLabel`, `Weather` (96,000 mẫu theo giờ), `MealType`, `DishMealType`, `ContextRule`, `AlgorithmConfig`.
- **Hệ thống & Hiệu năng:** `Admin`, `Notification`, `SeedMeta`, `PrecomputedHubRestaurant` (tính sẵn cự ly đi bộ OSRM quanh các hub).

---

### 3.2. Lớp Dịch vụ Nghiệp vụ (Service Layer)

- **`UserService`:** Đăng ký tài khoản mới kèm băm PBKDF2 muối ngẫu nhiên; xác thực đăng nhập; lấy thông tin người dùng.
- **`RestaurantService`:** Thêm, sửa, xóa quán ăn; tìm kiếm lân cận qua hàm không gian PostGIS `ST_DWithin` và sắp xếp theo `ST_Distance`.
- **`DishService`:** Thêm món ăn mới với mảng nhãn đa chiều; tìm kiếm và lọc món ăn đa tiêu chí (`category_id`, `spicy_level`, `meal_type`, `dietary_tag`, `ingredient`); quản lý món ăn yêu thích Idempotent.
- **`CategoryService`:** Quản lý danh mục toàn cục, kiểm tra trùng tên không phân biệt hoa thường, dọn dẹp khóa ngoại SET NULL khi xóa.
- **`RecommendationService`:** Bộ não gợi ý đa tầng CARS (`get_contextual_recommendations`, `get_curated_hub`, `get_lucky_pick`) kết hợp PostGIS, thời tiết 15 nhãn, `context_rules`, `algorithm_configs`, dinh dưỡng & phòng vệ dị ứng 3 lớp.
- **`HubPrecomputeService`:** Tiền tính toán cự ly đi bộ OSRM quanh trung tâm (`sync_hub_presets`, `get_preset_restaurants`).
- **`MapService`:** Tìm kiếm địa điểm (`search`), tra cứu địa chỉ ngược (`reverse`) qua OpenStreetMap Nominatim và tính tuyến đường đi bộ OSRM (`get_walking_route_to_restaurant`).
- **`WeatherService`:** Tích hợp Open-Meteo API (dự phòng OpenWeatherMap, `fetch_current_weather` cache 20 phút), ánh xạ điều kiện khí hậu và quản lý kho mẫu thời tiết (`get_all_weathers`, `get_weathers_paged`).

---

### 3.3. Lớp Đối tượng Truyền Dữ liệu (Schemas / DTOs)

- **`RoleLoginResponse`:** Phản hồi đăng nhập hợp nhất cho cả User và Admin:
  - `+message: str = "Login successful"`
  - `+role: str = "user" | "admin"`
  - `+session_id: str`: **Mã phiên ngẫu nhiên (UUID4 hex 32 ký tự)** giúp quản lý phiên làm việc chính xác và bảo mật.
  - `+data: dict`: Dữ liệu tài khoản chi tiết.
- **`DishCreate` & `DishResponse`:** DTO đầu vào và đầu ra cho món ăn với đầy đủ các mảng thuộc tính phân loại.
- **`RestaurantCreate` & `RestaurantResponse`:** DTO quản trị quán ăn kèm cờ `is_sponsor`.
