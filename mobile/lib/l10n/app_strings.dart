import '../constants/app_constants.dart';

/// Từ điển chuỗi đa ngôn ngữ (Tiếng Việt & English) cho PTC1 Mobile App
class AppStrings {
  static const Map<String, Map<String, String>> _strings = {
    // ----------------------------------------------------
    // THANH ĐIỀU HƯỚNG CHÍNH (NavigationBar)
    // ----------------------------------------------------
    'tab_home': {'vi': 'Trang chủ', 'en': 'Home'},
    'tab_explore': {'vi': 'Khám phá', 'en': 'Explore'},
    'tab_map': {'vi': 'Bản đồ', 'en': 'Map'},
    'tab_favourites': {'vi': 'Yêu thích', 'en': 'Favourites'},
    'tab_account': {'vi': 'Cá nhân', 'en': 'Account'},

    // ----------------------------------------------------
    // CÀI ĐẶT NGÔN NGỮ
    // ----------------------------------------------------
    'item_language': {'vi': 'Ngôn ngữ', 'en': 'Language'},
    'lang_vi': {'vi': 'Tiếng Việt', 'en': 'Tiếng Việt'},
    'lang_en': {'vi': 'English', 'en': 'English'},
    'lang_choose': {'vi': 'Chọn ngôn ngữ', 'en': 'Select Language'},
    'select_language_title': {
      'vi': 'Chọn ngôn ngữ hiển thị',
      'en': 'Select Display Language',
    },

    // ----------------------------------------------------
    // NHÃN & HUY HIỆU DÙNG CHUNG (Common Badges & Labels)
    // ----------------------------------------------------
    'badge_new': {'vi': 'Mới', 'en': 'New'},
    'badge_hot': {'vi': 'Hot', 'en': 'Hot'},
    'badge_bestseller': {'vi': 'Bán chạy', 'en': 'Bestseller'},
    'sponsored': {'vi': 'Tài trợ', 'en': 'Sponsored'},
    'featured': {'vi': 'Đặc sắc', 'en': 'Featured'},
    'nearby': {'vi': 'Gần bạn', 'en': 'Nearby'},
    'phone_not_updated': {'vi': 'Chưa cập nhật SĐT', 'en': 'No phone updated'},
    'not_set': {'vi': 'Chưa thiết lập', 'en': 'Not set'},
    'enabled': {'vi': 'Đã bật', 'en': 'Enabled'},
    'btn_update': {'vi': 'Cập nhật', 'en': 'Update'},
    'select_city': {'vi': 'Chọn thành phố', 'en': 'Select City'},
    'weather_suitable_prefix': {'vi': 'Thích hợp', 'en': 'Great for'},
    'weather_suitable_default': {
      'vi': 'Thích hợp món nướng, lẩu nóng',
      'en': 'Great for BBQ & hotpot',
    },
    'weather_cloudy': {'vi': 'Có mây', 'en': 'Cloudy'},
    'featured_dish': {'vi': 'Món ngon đặc sắc', 'en': 'Signature Dish'},
    'today_suggestions': {'vi': 'Gợi ý hôm nay', 'en': "Today's Picks"},
    'hot_places': {'vi': 'Quán nổi bật', 'en': 'Popular Places'},
    'other_restaurants': {'vi': 'quán khác', 'en': 'more restaurants'},
    'collapse_list': {'vi': 'Thu gọn danh sách', 'en': 'Collapse list'},
    'view_more_other': {'vi': 'Xem thêm', 'en': 'See more'},

    // ----------------------------------------------------
    // MÀN HÌNH TÀI KHOẢN (AccountScreen)
    // ----------------------------------------------------
    'account_title': {'vi': 'Tài khoản', 'en': 'Account'},
    'account_title_member': {'vi': 'Tài khoản thực khách', 'en': 'Diner Account'},
    'diner_account_sub': {
      'vi': 'Cá nhân hoá dinh dưỡng & sức khoẻ',
      'en': 'Personalized Nutrition & Wellness',
    },
    'greeting_guest': {'vi': 'Chào bạn!', 'en': 'Hello!'},
    'guest_experience': {
      'vi': 'Bạn đang trải nghiệm với tư cách Khách',
      'en': 'You are browsing as a Guest',
    },
    'btn_login': {'vi': 'Đăng nhập', 'en': 'Log in'},
    'btn_register_free': {'vi': 'Tạo tài khoản miễn phí', 'en': 'Create free account'},
    'member_benefits': {'vi': 'Lợi ích khi đăng nhập thành viên', 'en': 'Member Benefits'},
    'benefit_1_title': {
      'vi': 'Lưu & đồng bộ món ăn yêu thích',
      'en': 'Save & sync favorite dishes',
    },
    'benefit_1_desc': {
      'vi': 'Thả tim các món ngon để xem lại nhanh chóng bất cứ khi nào bạn đói bụng.',
      'en': 'Like tasty dishes to quickly revisit whenever you are hungry.',
    },
    'benefit_2_title': {
      'vi': 'Gợi ý món ăn thông minh theo khẩu vị',
      'en': 'Smart food recommendations for your taste',
    },
    'benefit_2_desc': {
      'vi': 'Đề xuất bữa ăn chuẩn vóc dáng, thời tiết và sở thích ăn uống cá nhân của bạn.',
      'en': 'Personalized meals based on your wellness, weather, and preferences.',
    },
    'benefit_3_title': {
      'vi': 'Khám phá quán ngon & ưu đãi quanh bạn',
      'en': 'Discover good food & deals near you',
    },
    'benefit_3_desc': {
      'vi': 'Cập nhật món ăn mới và bảng giá chuẩn xác nhất từ các quán lân cận.',
      'en': 'Get the latest dishes and pricing from nearby restaurants.',
    },
    'guest_user': {'vi': 'Khách', 'en': 'Guest User'},
    'guest_sub': {
      'vi': 'Khám phá ẩm thực ngay không cần đăng ký!',
      'en': 'Explore culinary spots without registering!',
    },
    'feature_find_places': {'vi': 'Tìm quán gần bạn', 'en': 'Find places near you'},
    'feature_view_map_menu': {'vi': 'Xem bản đồ & thực đơn', 'en': 'View map & menus'},
    'feature_save_dishes': {'vi': 'Lưu món yêu thích', 'en': 'Save favorite dishes'},
    'btn_start_experience': {'vi': 'Bắt đầu trải nghiệm', 'en': 'Get Started'},
    'today_body_metrics': {'vi': 'Chỉ số thể trạng hôm nay', 'en': "Today's Body Metrics"},
    'recommend_intake': {'vi': 'Khuyến nghị nạp ', 'en': 'Recommended intake '},
    'item_location_permission': {'vi': 'Quyền truy cập vị trí', 'en': 'Location Permission'},
    'item_location_permission_sub': {
      'vi': 'Dùng GPS để định vị và gợi ý quán ăn gần nhất',
      'en': 'Use GPS to locate and suggest the nearest dining spots',
    },
    'item_privacy': {'vi': 'Điều khoản & Quyền riêng tư', 'en': 'Terms & Privacy'},
    'item_app_version': {'vi': 'Phiên bản ứng dụng', 'en': 'App Version'},
    'btn_logout': {'vi': 'Đăng xuất', 'en': 'Log out'},
    'btn_delete_account': {'vi': 'Xoá tài khoản', 'en': 'Delete Account'},
    'confirm_logout_title': {'vi': 'Xác nhận đăng xuất', 'en': 'Confirm Logout'},
    'confirm_logout_desc': {
      'vi': 'Bạn có chắc chắn muốn đăng xuất khỏi tài khoản không?',
      'en': 'Are you sure you want to log out of your account?',
    },
    'diner_badge': {'vi': 'Thực khách', 'en': 'Diner'},
    'survey_banner_title': {'vi': 'Chưa thiết lập sở thích ẩm thực', 'en': 'Dietary preferences not set'},
    'survey_banner_desc': {
      'vi': 'Khảo sát ngay để nhận gợi ý món ăn chuẩn vóc dáng & khẩu vị!',
      'en': 'Take the survey now for meal picks tailored to your body & taste!',
    },
    'btn_survey': {'vi': 'Khảo sát', 'en': 'Survey'},
    'health_profile_title': {'vi': 'Hồ sơ sức khỏe & sở thích', 'en': 'Health & Taste Profile'},
    'no_profile_info': {'vi': 'Chưa có thông tin hồ sơ sức khỏe & khẩu vị.', 'en': 'No health and dietary profile info yet.'},
    'btn_setup_now': {'vi': 'Thiết lập ngay', 'en': 'Set up now'},
    'label_height': {'vi': 'Chiều cao', 'en': 'Height'},
    'label_weight': {'vi': 'Cân nặng', 'en': 'Weight'},
    'label_bmi': {'vi': 'BMI', 'en': 'BMI'},
    'label_body_status': {'vi': 'Thể trạng', 'en': 'Status'},
    'label_goal': {'vi': 'Mục tiêu', 'en': 'Goal'},
    'label_diet': {'vi': 'Chế độ ăn', 'en': 'Diet'},
    'label_allergy': {'vi': 'Dị ứng', 'en': 'Allergies'},
    'label_budget': {'vi': 'Mức chi', 'en': 'Budget'},
    'goal_lose_weight': {'vi': 'Giảm cân', 'en': 'Weight loss'},
    'goal_gain_muscle': {'vi': 'Tăng cơ', 'en': 'Build muscle'},
    'goal_maintain': {'vi': 'Duy trì vóc dáng', 'en': 'Maintain body'},
    'goal_healthy': {'vi': 'Ăn lành mạnh', 'en': 'Eat healthy'},
    'goal_healthy_eating': {'vi': 'Ăn uống lành mạnh', 'en': 'Healthy eating'},
    'goal_keto': {'vi': 'Ăn Keto', 'en': 'Keto Diet'},
    'goal_vegetarian': {'vi': 'Ăn chay lành mạnh', 'en': 'Healthy Vegetarian'},
    'bmi_underweight': {'vi': 'Hơi gầy', 'en': 'Underweight'},
    'bmi_normal': {'vi': 'Chuẩn dáng', 'en': 'Normal weight'},
    'bmi_overweight': {'vi': 'Thừa cân', 'en': 'Overweight'},
    'bmi_obese': {'vi': 'Béo phì', 'en': 'Obese'},
    'bmi_normal_status': {'vi': 'Bình thường', 'en': 'Normal'},
    'bmi_skinny_range': {'vi': 'Gầy (< 18.5)', 'en': 'Underweight (< 18.5)'},
    'bmi_skinny': {'vi': 'Gầy', 'en': 'Underweight'},
    'not_surveyed': {'vi': 'Chưa khảo sát', 'en': 'Not surveyed'},
    'budget_saving': {'vi': 'Tiết kiệm (< 40k)', 'en': 'Budget (< 40k)'},
    'budget_moderate': {'vi': 'Tầm trung (40k - 100k)', 'en': 'Moderate (40k - 100k)'},
    'budget_premium': {'vi': 'Cao cấp (> 100k)', 'en': 'Premium (> 100k)'},
    'diet_eat_clean': {'vi': 'Ăn sạch (Eat Clean)', 'en': 'Eat Clean'},
    'diet_low_carb': {'vi': 'Low Carb', 'en': 'Low Carb'},
    'diet_keto': {'vi': 'Keto', 'en': 'Keto'},
    'diet_vegetarian': {'vi': 'Ăn chay', 'en': 'Vegetarian'},
    'diet_halal': {'vi': 'Halal', 'en': 'Halal'},
    'allergy_none': {'vi': 'Không có dị ứng', 'en': 'No allergies'},
    'allergy_seafood': {'vi': 'Hải sản', 'en': 'Seafood'},
    'allergy_peanuts': {'vi': 'Đậu phộng', 'en': 'Peanuts'},
    'allergy_eggs': {'vi': 'Trứng', 'en': 'Eggs'},
    'allergy_milk': {'vi': 'Sữa & Lactose', 'en': 'Milk & Lactose'},
    'allergy_gluten': {'vi': 'Gluten', 'en': 'Gluten'},
    'allergy_soybeans': {'vi': 'Đậu nành', 'en': 'Soybeans'},
    'allergy_shellfish': {'vi': 'Giáp xác', 'en': 'Shellfish'},

    // ----------------------------------------------------
    // MÀN HÌNH KHÁM PHÁ (ExploreScreen) & TRANG CHỦ (HomeScreen)
    // ----------------------------------------------------
    'greeting_morning': {'vi': 'Sáng nay ăn gì nhỉ? ✨', 'en': 'What to eat this morning? ✨'},
    'greeting_noon': {'vi': 'Trưa nay ăn gì nhỉ? ✨', 'en': 'What to eat for lunch? ✨'},
    'greeting_afternoon': {'vi': 'Chiều nay ăn gì nhỉ? ✨', 'en': 'What to eat this afternoon? ✨'},
    'greeting_evening': {'vi': 'Tối nay ăn gì nhỉ? ✨', 'en': 'What to eat for dinner? ✨'},
    'weather_night_cool': {'vi': 'Đêm mát mẻ', 'en': 'Cool night'},
    'weather_day_cool': {'vi': 'Thời tiết mát mẻ', 'en': 'Pleasant weather'},
    'weather_chilly': {'vi': 'Trời se lạnh', 'en': 'Chilly weather'},
    'weather_mild': {'vi': 'Trời dịu mát', 'en': 'Mild weather'},
    'weather_sunny': {'vi': 'Trời nắng nhẹ', 'en': 'Light sunshine'},
    'weather_hot': {'vi': 'Trời oi nóng', 'en': 'Hot & humid'},
    'search_explore_hint': {'vi': 'Thêm món gì? Tìm quán, món ăn...', 'en': 'Craving something? Search dishes, places...'},
    'search_hint': {'vi': 'Tìm món ăn, quán ăn...', 'en': 'Search food, restaurants...'},
    'search_place_dish': {'vi': 'Tìm quán ăn, món ăn...', 'en': 'Search places, dishes...'},
    'search_place_hint': {'vi': 'Tìm quán, món ăn...', 'en': 'Search places, dishes...'},
    'hungry_explore': {'vi': 'Đói rồi, khám phá thôi!', 'en': "Hungry? Let's explore!"},
    'rec_for_you': {'vi': 'Gợi ý dành riêng cho bạn hôm nay', 'en': 'Personalized picks for you today'},
    'rec_for_user': {'vi': 'Gợi ý cá nhân hoá cho', 'en': 'Personalized picks for'},
    'match_taste': {'vi': '🌿 Hợp gu của bạn', 'en': '🌿 Matches your taste'},
    'explore_now': {'vi': 'Khám phá ngay', 'en': 'Explore now'},
    'explore_restaurants': {'vi': 'Khám phá quán ngon', 'en': 'Discover good places'},
    'explore_places': {'vi': 'Khám phá quán ăn', 'en': 'Explore restaurants'},
    'see_all': {'vi': 'Xem tất cả', 'en': 'See all'},
    'see_more': {'vi': 'Xem thêm', 'en': 'See more'},
    'collapse': {'vi': 'Thu gọn', 'en': 'Show less'},
    'no_restaurant_found': {'vi': 'Không tìm thấy quán ăn phù hợp', 'en': 'No matching restaurants found'},
    'connection_error': {'vi': 'Lỗi kết nối', 'en': 'Connection error'},

    // Chips & Banners in ExploreScreen
    'filter_near_me': {'vi': 'Gần tôi', 'en': 'Near Me'},
    'filter_deals': {'vi': 'Ưu đãi', 'en': 'Deals'},
    'filter_top_rated': {'vi': 'Đánh giá cao', 'en': 'Top Rated'},
    'filter_open_now': {'vi': 'Đang mở cửa', 'en': 'Open Now'},
    'filter_by_area': {'vi': 'Theo khu vực', 'en': 'By Area'},
    'special_deal': {'vi': 'Ưu đãi đặc biệt', 'en': 'Special Offer'},
    'discount_up_to_30': {'vi': 'Giảm đến 30%', 'en': 'Up to 30% Off'},
    'claim_now': {'vi': 'Săn ngay', 'en': 'Claim Now'},
    'restaurants_count': {'vi': 'quán', 'en': 'places'},
    'open_time': {'vi': 'Mở cửa', 'en': 'Open'},
    'saved_restaurant_prefix': {'vi': 'Đã thích', 'en': 'Favorited'},

    // Categories
    'cat_all': {'vi': 'Tất cả', 'en': 'All'},
    'cat_vietnamese': {'vi': 'Món Việt', 'en': 'Vietnamese'},
    'cat_western': {'vi': 'Món Âu', 'en': 'Western'},
    'cat_korean': {'vi': 'Món Hàn', 'en': 'Korean'},
    'cat_drinks': {'vi': 'Đồ uống', 'en': 'Drinks'},
    'cat_noodles': {'vi': 'Phở, Bún & Món nước', 'en': 'Noodles & Soups'},
    'cat_noodles_short': {'vi': 'Phở & Bún', 'en': 'Noodles'},
    'cat_rice': {'vi': 'Cơm & Xôi', 'en': 'Rice & Sticky Rice'},
    'cat_banhmi': {'vi': 'Bánh mì', 'en': 'Vietnamese Banh Mi'},
    'cat_traditional': {'vi': 'Bánh truyền thống & Món cuốn', 'en': 'Traditional Cakes & Rolls'},
    'cat_bbq': {'vi': 'Lẩu & Nướng', 'en': 'Hotpot & BBQ'},
    'cat_seafood': {'vi': 'Ốc & Quán lai rai', 'en': 'Seafood & Street Bites'},
    'cat_seafood_short': {'vi': 'Ốc & Hải sản', 'en': 'Seafood'},
    'cat_snacks': {'vi': 'Đồ ăn vặt', 'en': 'Snacks'},
    'cat_desserts': {'vi': 'Chè & Tráng miệng', 'en': 'Desserts & Sweet Soups'},
    'cat_coffee': {'vi': 'Cà phê & Thức uống giải khát', 'en': 'Coffee & Drinks'},
    'cat_coffee_short': {'vi': 'Cà phê & Trà', 'en': 'Coffee & Tea'},
    'cat_vegetarian': {'vi': 'Ẩm thực Chay & Thực dưỡng', 'en': 'Vegetarian & Healthy'},
    'cat_vegetarian_short': {'vi': 'Ẩm thực Chay', 'en': 'Vegetarian'},
    'category_chip': {'vi': 'Danh mục', 'en': 'Categories'},
    'category_menu_title': {'vi': 'Danh mục món', 'en': 'Dish Categories'},
    'cat_rolls': {'vi': 'Bánh cuốn', 'en': 'Rolls & Cakes'},
    'cat_dessert_short': {'vi': 'Tráng miệng', 'en': 'Desserts'},
    'cat_veg_short': {'vi': 'Món chay', 'en': 'Vegetarian'},

    // ----------------------------------------------------
    // MÀN HÌNH YÊU THÍCH (FavouritesScreen)
    // ----------------------------------------------------
    'favourites_title': {'vi': 'Món ăn yêu thích', 'en': 'Favorite Dishes'},
    'favourites_guest_title': {'vi': 'Lưu giữ món ăn bạn yêu thích', 'en': 'Save Your Favorite Dishes'},
    'favourites_guest_desc': {
      'vi': 'Đăng nhập tài khoản Thực khách để thả tim lưu trữ các món ngon và nhận gợi ý ẩm thực chuẩn khẩu vị nhất!',
      'en': 'Sign in as a Diner to save your favorite dishes and get personalized meal recommendations!',
    },
    'my_favourites': {'vi': 'Yêu thích', 'en': 'My Favourites'},
    'dishes_count': {'vi': 'món', 'en': 'dishes'},
    'tab_dishes': {'vi': 'Món ăn', 'en': 'Dishes'},
    'tab_restaurants': {'vi': 'Quán ăn', 'en': 'Restaurants'},
    'empty_fav_restaurants': {'vi': 'Chưa có quán ăn yêu thích', 'en': 'No favorite restaurants yet'},
    'empty_fav_restaurants_desc': {
      'vi': 'Khám phá các quán ăn quanh bạn và nhấn lưu để dễ dàng tìm lại nhé!',
      'en': 'Explore restaurants around you and tap save to easily find them again!',
    },
    'explore_places_now': {'vi': 'Khám phá quán ngay', 'en': 'Discover Places Now'},
    'login_to_view_fav': {'vi': 'Đăng nhập để xem món yêu thích', 'en': 'Log in to view favorites'},
    'login_to_view_fav_desc': {
      'vi': 'Lưu giữ và đồng bộ các món ngon bạn tâm đắc nhất.',
      'en': 'Save and sync your favorite delicious dishes.',
    },
    'empty_favourites': {'vi': 'Chưa có món yêu thích nào', 'en': 'No favorite dishes yet'},
    'empty_favourites_desc': {
      'vi': 'Khám phá thực đơn đa dạng và bấm ❤️ trên món bạn thích nhé!',
      'en': 'Explore diverse menus and tap ❤️ on dishes you love!',
    },
    'explore_dishes_now': {'vi': 'Khám phá món ngon', 'en': 'Explore Dishes'},
    'search_history': {'vi': 'Lịch sử tìm kiếm', 'en': 'Search History'},
    'btn_login_now': {'vi': 'Đăng nhập ngay', 'en': 'Log in now'},
    'btn_explore_now': {'vi': 'Khám phá món ngon ngay', 'en': 'Explore tasty food now'},
    'dish_removed_fav': {'vi': 'Đã xóa khỏi danh sách yêu thích.', 'en': 'Dish removed from favorites.'},
    'dish_added_fav': {'vi': 'Đã thêm vào danh sách yêu thích!', 'en': 'Added to favorites!'},
    'tooltip_remove_fav': {'vi': 'Bỏ thích', 'en': 'Unlike'},
    'tooltip_refresh': {'vi': 'Tải lại', 'en': 'Reload'},

    // ----------------------------------------------------
    // MÀN HÌNH BẢN ĐỒ (MapScreen)
    // ----------------------------------------------------
    'map_title': {'vi': 'Bản đồ & quán ăn Gia Lâm', 'en': 'Map & Dining in Gia Lâm'},
    'map_search_hint': {'vi': 'Tìm tên quán hoặc địa điểm...', 'en': 'Search restaurant or place...'},
    'search_location_hint': {'vi': 'Tìm địa điểm...', 'en': 'Search location...'},
    'radius_filter': {'vi': 'Chọn bán kính tìm quán', 'en': 'Select Search Radius'},
    'walking_route': {'vi': 'Chỉ đường đi bộ', 'en': 'Walking Route'},
    'btn_apply': {'vi': 'Áp dụng', 'en': 'Apply'},
    'btn_search': {'vi': 'Tìm', 'en': 'Search'},
    'out_of_bounds': {'vi': 'Vị trí nằm ngoài vùng phủ sóng Gia Lâm!', 'en': 'Location outside Gia Lam area!'},
    'location_not_found': {
      'vi': 'Chưa lấy được toạ độ GPS. Vui lòng cấp quyền vị trí!',
      'en': 'Could not get GPS location. Please allow location permissions!',
    },
    'reverse_route': {'vi': 'Đã đảo ngược chiều đi', 'en': 'Reversed route direction'},
    'route_options': {'vi': 'Tùy chọn tuyến đường đi bộ', 'en': 'Walking route options'},
    'share_route': {'vi': 'Chia sẻ tuyến đường đến', 'en': 'Share route to'},
    'start_walking': {'vi': 'Bắt đầu chỉ đường đi bộ đến', 'en': 'Start walking directions to'},
    'saved_restaurant_fav': {'vi': 'Đã thêm quán vào danh sách yêu thích', 'en': 'Saved restaurant to favorites'},
    'phone_label': {'vi': 'Số điện thoại', 'en': 'Phone number'},
    'walking': {'vi': 'Đi bộ', 'en': 'Walking'},
    'mostly_flat': {'vi': 'Hầu như bằng phẳng', 'en': 'Mostly flat'},
    'your_location': {'vi': 'Vị trí của bạn', 'en': 'Your location'},
    'destination': {'vi': 'Điểm đến', 'en': 'Destination'},
    'directions': {'vi': 'Đường đi', 'en': 'Directions'},
    'call_restaurant': {'vi': 'Gọi quán', 'en': 'Call'},
    'view_details': {'vi': 'Xem chi tiết', 'en': 'View Details'},
    'menu': {'vi': 'Thực đơn', 'en': 'Menu'},
    'delicious_places': {'vi': 'Quán ngon', 'en': 'Good Food'},
    'start': {'vi': 'Bắt đầu', 'en': 'Start'},
    'details': {'vi': 'Chi tiết quán', 'en': 'Details'},
    'open_now_prefix': {'vi': 'Đang mở cửa • Đóng lúc ', 'en': 'Open now • Closes at '},
    'closed_prefix': {'vi': 'Đã đóng cửa • Mở lại lúc ', 'en': 'Closed • Opens at '},
    'swipe_up_nearby': {'vi': 'Vuốt lên xem 176 quán lân cận', 'en': 'Swipe up to view 176 nearby places'},
    'contact_phone': {'vi': 'Số điện thoại liên hệ: ', 'en': 'Contact phone: '},
    'my_location': {'vi': 'Vị trí của tôi', 'en': 'My Location'},

    // ----------------------------------------------------
    // CHI TIẾT QUÁN & THỰC ĐƠN (RestaurantDetailScreen & RestaurantMenuWidget)
    // ----------------------------------------------------
    'photos': {'vi': 'Ảnh quán', 'en': 'Photos'},
    'no_menu_updated': {'vi': 'Quán chưa cập nhật thực đơn món ăn', 'en': 'Menu not updated yet'},
    'diner_reviews': {'vi': 'Đánh giá thực khách', 'en': 'Diner Reviews'},
    'review_prompt': {
      'vi': 'Hãy trải nghiệm món ngon và chia sẻ đánh giá thực tế của bạn về quán nhé!',
      'en': 'Experience the food and share your genuine review!',
    },
    'detail_info': {'vi': 'Thông tin chi tiết', 'en': 'Detailed Information'},
    'save_place': {'vi': 'Yêu thích', 'en': 'Favorite'},
    'saved_place': {'vi': 'Đã thích', 'en': 'Favorited'},
    'directions_to': {'vi': 'Chỉ đường', 'en': 'Directions'},
    'menu_tab': {'vi': 'Thực đơn', 'en': 'Menu'},
    'reviews_tab': {'vi': 'Đánh giá', 'en': 'Reviews'},
    'info_tab': {'vi': 'Thông tin', 'en': 'Info'},
    'menu_search_hint': {'vi': 'Tìm món ăn trong thực đơn...', 'en': 'Search dishes in menu...'},
    'login_required': {'vi': 'Yêu cầu đăng nhập', 'en': 'Login Required'},
    'login_required_desc': {
      'vi': 'Bạn cần đăng nhập tài khoản Thực khách để lưu món ăn này vào danh sách yêu thích.',
      'en': 'You need to sign in to save this dish to your favorites!',
    },
    'maybe_later': {'vi': 'Để sau', 'en': 'Maybe later'},
    'clear_search': {'vi': 'Xóa tìm kiếm', 'en': 'Clear search'},
    'no_dishes_found': {'vi': 'Không tìm thấy món ăn nào', 'en': 'No dishes found'},
    'all_menu': {'vi': 'Tất cả', 'en': 'All'},
    'temporarily_closed_item': {'vi': 'Tạm ngừng phục vụ', 'en': 'Temporarily Unavailable'},
    'dish_description': {'vi': 'Mô tả món ăn', 'en': 'Dish Description'},
    'allergy_warning': {'vi': 'Cảnh báo dị ứng thực phẩm', 'en': 'Food Allergy Warning'},
    'main_ingredients': {'vi': 'Nguyên liệu chính', 'en': 'Main Ingredients'},
    'save_to_fav': {'vi': 'Thêm vào danh sách yêu thích', 'en': 'Save to favorite dishes'},
    'saved_in_fav': {'vi': 'Đã có trong danh sách yêu thích', 'en': 'Saved in favorite dishes'},
    'reserve_table': {'vi': 'Đặt bàn', 'en': 'Reserve Table'},
    'spicy_level_label': {'vi': 'Độ cay: Cấp ', 'en': 'Spiciness: Level '},
    'meal_type_label': {'vi': 'Bữa: ', 'en': 'Meal: '},
    'menu_of': {'vi': 'Thực đơn: ', 'en': 'Menu: '},

    // ----------------------------------------------------
    // MÀN HÌNH KHẢO SÁT & CHÀO MỪNG (Welcome & Survey)
    // ----------------------------------------------------
    'welcome_find': {'vi': 'Tìm\n', 'en': 'Find\n'},
    'welcome_places': {'vi': 'Quán ăn', 'en': 'Good Food'},
    'welcome_tagline': {'vi': 'Dễ dàng hơn,\nNgon hơn mỗi ngày! ♡', 'en': 'Easier,\nTastier every day! ♡'},
    'btn_get_started': {'vi': 'Bắt đầu ngay', 'en': 'Get Started'},
    'btn_continue': {'vi': 'Tiếp tục', 'en': 'Continue'},
    'survey_title': {'vi': 'Khám phá vị ngon\nphù hợp với bạn!', 'en': 'Discover tasty food\ntailored for you!'},
    'survey_subtitle': {'vi': 'Cùng chúng tôi tìm hiểu một chút nhé ✨', 'en': 'Let us learn a bit about you ✨'},
    'survey_gender': {'vi': 'Giới tính\n ', 'en': 'Gender\n '},
    'gender_male': {'vi': 'Nam', 'en': 'Male'},
    'gender_female': {'vi': 'Nữ', 'en': 'Female'},
    'gender_other': {'vi': 'Khác', 'en': 'Other'},

    // ----------------------------------------------------
    // FORM ĐĂNG NHẬP / ĐĂNG KÝ (AuthFormModal)
    // ----------------------------------------------------
    'modal_login_title': {'vi': 'Đăng nhập khách hàng', 'en': 'Customer Sign In'},
    'modal_register_title': {'vi': 'Tạo tài khoản khách hàng', 'en': 'Create Customer Account'},
    'tab_btn_login': {'vi': 'Đăng nhập', 'en': 'Log in'},
    'tab_btn_register': {'vi': 'Đăng ký', 'en': 'Sign up'},
    'btn_submit_register': {'vi': 'Đăng ký ngay', 'en': 'Sign up now'},
    'btn_submit_login': {'vi': 'Đăng nhập', 'en': 'Log in'},
    'label_email': {'vi': 'Email *', 'en': 'Email *'},
    'label_password': {'vi': 'Mật khẩu *', 'en': 'Password *'},
    'label_confirm_password': {'vi': 'Xác nhận lại mật khẩu *', 'en': 'Confirm password *'},
    'label_fullname': {'vi': 'Họ và tên', 'en': 'Full name'},
    'label_phone': {'vi': 'Số điện thoại', 'en': 'Phone number'},
    'err_email_empty': {'vi': 'Vui lòng nhập Email', 'en': 'Please enter your email'},
    'err_email_invalid': {'vi': 'Địa chỉ email không đúng định dạng', 'en': 'Invalid email address format'},
    'err_pwd_empty': {'vi': 'Vui lòng nhập mật khẩu', 'en': 'Please enter your password'},
    'err_pwd_min': {'vi': 'Mật khẩu phải có tối thiểu 6 ký tự', 'en': 'Password must be at least 6 characters'},
    'err_confirm_pwd_empty': {'vi': 'Vui lòng xác nhận lại mật khẩu', 'en': 'Please confirm your password'},
    'err_confirm_pwd_mismatch': {'vi': 'Mật khẩu xác nhận không trùng khớp', 'en': 'Passwords do not match'},
    'err_phone_invalid': {'vi': 'Số điện thoại không hợp lệ (10 số, đầu 03, 05, 07, 08, 09)', 'en': 'Invalid phone number (10 digits)'},
    'err_login_credentials': {
      'vi': 'Tài khoản hoặc mật khẩu không chính xác. Vui lòng kiểm tra lại!',
      'en': 'Incorrect email or password. Please try again!',
    },

    // ----------------------------------------------------
    // THAO TÁC CHUNG
    // ----------------------------------------------------
    'close': {'vi': 'Đóng', 'en': 'Close'},
    'confirm': {'vi': 'Xác nhận', 'en': 'Confirm'},
    'cancel': {'vi': 'Hủy', 'en': 'Cancel'},
    'retry': {'vi': 'Thử lại', 'en': 'Try again'},
    'welcome_back': {'vi': 'Chào mừng', 'en': 'Welcome'},
    'logged_out': {'vi': 'Đã đăng xuất tài khoản.', 'en': 'Logged out successfully.'},
    'location_service_title': {
      'vi': 'Dịch vụ vị trí & GPS',
      'en': 'Location & GPS Service',
    },
    'location_service_desc': {
      'vi': 'Ứng dụng ${AppConstants.brandName} sử dụng vị trí GPS của bạn để tìm kiếm các quán ăn gần nhất trong địa bàn Gia Lâm, tính toán cự ly đi bộ chính xác và chỉ đường nhanh chóng.',
      'en': '${AppConstants.brandName} uses your GPS location to discover nearby restaurants in Gia Lam, calculate walking distances, and provide fast navigation.',
    },
    'privacy_title': {
      'vi': 'Điều khoản & quyền riêng tư',
      'en': 'Terms & Privacy Policy',
    },
    'privacy_desc': {
      'vi': '${AppConstants.brandName} cam kết bảo mật 100% dữ liệu sức khỏe, chỉ số BMI và lịch sử ẩm thực của bạn. Dữ liệu chỉ được dùng để cá nhân hóa dinh dưỡng thông minh và không chia sẻ cho bên thứ ba.',
      'en': '${AppConstants.brandName} is committed to 100% privacy of your health metrics, BMI data, and dining history. Data is strictly used for personalized nutrition.',
    },
    'forgot_pwd_title': {
      'vi': 'Quên mật khẩu',
      'en': 'Forgot Password',
    },
    'forgot_pwd_desc': {
      'vi': 'Vui lòng liên hệ ban quản trị hệ thống ${AppConstants.brandName} hoặc gửi email hỗ trợ đến hotro@ptc1.vn để được hỗ trợ cấp lại mật khẩu an toàn.',
      'en': 'Please contact the ${AppConstants.brandName} administration team or email hotro@ptc1.vn for assistance with account password recovery.',
    },
  };

  /// Tra cứu chuỗi theo mã ngôn ngữ và key. Nếu không có mã thì fallback sang Tiếng Việt ('vi').
  static String get(String langCode, String key) {
    final entry = _strings[key];
    if (entry == null) return key;
    return entry[langCode] ?? entry['vi'] ?? key;
  }
}
