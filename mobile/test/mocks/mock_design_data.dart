import 'package:mobile/models/models.dart';

/// Dữ liệu mẫu chuẩn 100% theo đúng thiết kế 8 màn hình trong Mockup
class MockDesignData {
  // Screen 2: Danh mục (4 danh mục chính)
  static final List<Category> categories = [
    Category(id: 1, name: 'Món Việt', description: 'Ẩm thực truyền thống Việt Nam'),
    Category(id: 2, name: 'Món Âu', description: 'Steak, pasta và ẩm thực phương Tây'),
    Category(id: 3, name: 'Món Hàn', description: 'Kimchi, kimbap, tokbokki'),
    Category(id: 4, name: 'Đồ uống', description: 'Trà sữa, cà phê, sinh tố'),
  ];

  // Screen 2 & 7: Món Gợi ý hôm nay (Lẩu Thái)
  static final Dish heroDishLauThai = Dish(
    id: 101,
    restaurantId: 1,
    name: 'Lẩu Thái',
    price: 199000,
    calories: 450,
    spicyLevel: 3,
    imageUrl: 'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=600',
    description: 'Lẩu Thái hải sản chua cay thơm nồng, nước cốt dừa béo ngậy ăn kèm tôm mực tươi sống.',
    mealTypes: ['dinner', 'lunch'],
    dietaryTags: ['Lẩu', 'Hải sản', 'Cay'],
    allergens: ['Hải sản'],
  );

  // Screen 2: Quán nổi bật Hot
  static final List<Restaurant> hotRestaurants = [
    Restaurant(
      id: 1,
      name: 'Nhà hàng Sen Vàng',
      address: 'Số 12 Tràng Thi, Hoàn Kiếm, Hà Nội',
      latitude: 21.0285,
      longitude: 105.8542,
      rating: 4.7,
      openTime: '10:00',
      closeTime: '22:30',
      phone: '024 3828 8888',
      isSponsor: true,
      serviceLicenses: ['Không gian đẹp', 'Có chỗ đậu xe', 'Việt Nam'],
      recommendation: RestaurantRecommendation(
        score: 95,
        badges: ['Quán nổi bật', 'Không gian đẹp'],
        featuredDish: FeaturedDish(
          id: 101,
          name: 'Lẩu Thái',
          price: 199000,
          calories: 450,
          imageUrl: 'https://images.unsplash.com/photo-1517248135467-4c7edcad34c4?w=600',
        ),
      ),
    ),
    Restaurant(
      id: 2,
      name: 'Bún Bò Huế',
      address: 'Số 45 Quang Trung, Hoàn Kiếm, Hà Nội',
      latitude: 21.0225,
      longitude: 105.8492,
      rating: 4.6,
      openTime: '06:00',
      closeTime: '21:00',
      phone: '0912 345 678',
      isSponsor: true,
      serviceLicenses: ['Truyền thống', 'Vị Huế đậm đà'],
      recommendation: RestaurantRecommendation(
        score: 90,
        badges: ['Bún bò đậm đà'],
        featuredDish: FeaturedDish(
          id: 102,
          name: 'Bún Bò Huế',
          price: 65000,
          calories: 420,
          imageUrl: 'https://images.unsplash.com/photo-1582878826629-29b7ad1cdc43?w=600',
        ),
      ),
    ),
    Restaurant(
      id: 3,
      name: 'Nhà hàng Phố Xưa',
      address: '88 Phố Huế, Hai Bà Trưng, Hà Nội',
      latitude: 21.0185,
      longitude: 105.8512,
      rating: 4.7,
      openTime: '09:00',
      closeTime: '22:00',
      phone: '024 3976 5432',
      isSponsor: true,
      serviceLicenses: ['Việt Nam', 'Không gian đẹp', 'Có chỗ đậu xe'],
      recommendation: RestaurantRecommendation(
        score: 92,
        badges: ['Ẩm thực Hà Nội xưa'],
        featuredDish: FeaturedDish(
          id: 103,
          name: 'Cơm Niêu Phố Xưa',
          price: 120000,
          calories: 500,
          imageUrl: 'https://images.unsplash.com/photo-1555396273-367ea4eb4db5?w=600',
        ),
      ),
    ),
  ];

  // Screen 3: Quán trên Bản đồ (Nhà hàng Phố Xưa)
  static final Restaurant mapSelectedRestaurant = Restaurant(
    id: 3,
    name: 'Nhà hàng Phố Xưa',
    address: '88 Phố Huế, Hai Bà Trưng, Hà Nội',
    latitude: 21.0185,
    longitude: 105.8512,
    rating: 4.7,
    openTime: '09:00',
    closeTime: '22:00',
    phone: '024 3976 5432',
    isSponsor: true,
    serviceLicenses: ['Việt Nam', 'Không gian đẹp', 'Có chỗ đậu xe'],
  );

  // Screen 5: Khám phá quán ăn (Danh sách quán)
  static final List<Restaurant> exploreRestaurants = [
    Restaurant(
      id: 11,
      name: 'Nhà hàng Hải Sản Biển Xanh',
      address: '15 Võ Thị Sáu, Hai Bà Trưng, Hà Nội',
      latitude: 21.0085,
      longitude: 105.8512,
      rating: 4.8,
      openTime: '08:00',
      closeTime: '22:00',
      phone: '0988 123 456',
      isSponsor: true,
      distanceKm: 1.1,
      serviceLicenses: ['Giảm 30%', 'Hải sản', 'Bãi đỗ xe ô tô'],
      recommendation: RestaurantRecommendation(
        score: 95,
        badges: ['Giảm 30%'],
        featuredDish: FeaturedDish(
          id: 111,
          name: 'Lẩu Hải Sản Biển Xanh',
          price: 250000,
          calories: 520,
          imageUrl: 'https://images.unsplash.com/photo-1534422298391-e4f8c172dddb?w=600',
        ),
      ),
    ),
    Restaurant(
      id: 12,
      name: 'Quán Bún Riêu Cô Lan',
      address: '22 Hàng Bạc, Hoàn Kiếm, Hà Nội',
      latitude: 21.0345,
      longitude: 105.8522,
      rating: 4.7,
      openTime: '06:00',
      closeTime: '21:00',
      phone: '0977 654 321',
      isSponsor: true,
      distanceKm: 1.3,
      serviceLicenses: ['Gia truyền 30 năm', 'Nước dùng thanh'],
      recommendation: RestaurantRecommendation(
        score: 90,
        badges: ['Bún riêu ngon'],
        featuredDish: FeaturedDish(
          id: 112,
          name: 'Bún Riêu Cua',
          price: 45000,
          calories: 380,
          imageUrl: 'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=600',
        ),
      ),
    ),
    Restaurant(
      id: 13,
      name: 'Pizza House',
      address: '102 Bà Triệu, Hai Bà Trưng, Hà Nội',
      latitude: 21.0155,
      longitude: 105.8495,
      rating: 4.6,
      openTime: '10:00',
      closeTime: '23:00',
      phone: '024 3943 1111',
      isSponsor: true,
      distanceKm: 1.5,
      serviceLicenses: ['Đế mỏng giòn', 'Phô mai nhập khẩu'],
      recommendation: RestaurantRecommendation(
        score: 88,
        badges: ['Pizza chuẩn Ý'],
        featuredDish: FeaturedDish(
          id: 113,
          name: 'Pizza Hải Sản',
          price: 180000,
          calories: 650,
          imageUrl: 'https://images.unsplash.com/photo-1513104890138-7c749659a591?w=600',
        ),
      ),
    ),
  ];

  // Screen 6: Chi tiết quán ăn (Nhà hàng Phố Nướng)
  static final Restaurant detailRestaurantPhoNuong = Restaurant(
    id: 20,
    name: 'Nhà hàng Phố Nướng',
    address: '123 Nguyễn Văn Cừ, Long Biên, Hà Nội',
    latitude: 21.0425,
    longitude: 105.8752,
    rating: 4.7,
    openTime: '16:00',
    closeTime: '23:00',
    phone: '0987 654 321',
    isSponsor: true,
    serviceLicenses: ['Nhà tài trợ', 'Vệ sinh ATTP', 'Có chỗ đậu xe'],
    recommendation: RestaurantRecommendation(
      score: 96,
      badges: ['Nướng than hoa'],
      featuredDish: FeaturedDish(
        id: 201,
        name: 'Ba chỉ nướng',
        price: 89000,
        calories: 320,
        imageUrl: 'https://images.unsplash.com/photo-1544025162-d76694265947?w=800',
      ),
    ),
  );

  static final List<Dish> phoNuongMenu = [
    Dish(
      id: 201,
      restaurantId: 20,
      name: 'Ba chỉ nướng',
      price: 89000,
      calories: 320,
      spicyLevel: 2,
      imageUrl: 'https://images.unsplash.com/photo-1544025162-d76694265947?w=400',
      description: 'Thịt ba chỉ sốt BBQ đậm đà nướng xèo xèo trên than hồng.',
      mealTypes: ['dinner'],
      dietaryTags: ['Món nướng', 'Heo'],
    ),
    Dish(
      id: 202,
      restaurantId: 20,
      name: 'Lẩu nướng thập cẩm',
      price: 199000,
      calories: 450,
      spicyLevel: 2,
      imageUrl: 'https://images.unsplash.com/photo-1555396273-367ea4eb4db5?w=400',
      description: 'Combo bò mỹ, sụn non, tôm, mực kèm rau nấm tươi ngon.',
      mealTypes: ['dinner'],
      dietaryTags: ['Combo', 'Lẩu nướng'],
    ),
    Dish(
      id: 203,
      restaurantId: 20,
      name: 'Salad rau xanh',
      price: 59000,
      calories: 120,
      spicyLevel: 0,
      imageUrl: 'https://images.unsplash.com/photo-1512621776951-a57141f2eefd?w=400',
      description: 'Rau xà lách thủy canh trộn giấm táo dầu oliu thanh mát chống ngấy.',
      mealTypes: ['dinner', 'lunch'],
      dietaryTags: ['Rau', 'Healthy'],
    ),
  ];

  // Screen 7: Yêu thích của tôi (Lưới 2x2 Món ăn)
  static final List<Dish> favouriteDishes = [
    Dish(
      id: 301,
      restaurantId: 1,
      name: 'Lẩu Thái',
      price: 199000,
      calories: 450,
      rating: 4.8,
      imageUrl: 'https://images.unsplash.com/photo-1569718212165-3a8278d5f624?w=500',
      description: 'Lẩu Thái chua cay nóng hổi',
    ),
    Dish(
      id: 302,
      restaurantId: 2,
      name: 'Bánh Mì Phố Cổ',
      price: 35000,
      calories: 380,
      rating: 4.7,
      imageUrl: 'https://images.unsplash.com/photo-1626804475297-41608ea09aeb?w=500',
      description: 'Bánh mì pate giòn rụm phố cổ',
    ),
    Dish(
      id: 303,
      restaurantId: 3,
      name: 'Trà Sữa Matcha',
      price: 45000,
      calories: 210,
      rating: 4.6,
      imageUrl: 'https://images.unsplash.com/photo-1536256263959-770b48d82b0a?w=500',
      description: 'Matcha Nhật Bản thơm béo trân châu',
    ),
    Dish(
      id: 304,
      restaurantId: 4,
      name: 'Bún Đậu Mắm Tôm',
      price: 65000,
      calories: 420,
      rating: 4.7,
      imageUrl: 'https://images.unsplash.com/photo-1582878826629-29b7ad1cdc43?w=500',
      description: 'Mẹt bún đậu chả cốm nem rán giòn tan',
    ),
  ];

  // Screen 7: Lịch sử tìm kiếm
  static final List<String> searchHistory = ['lẩu', 'bún bò', 'pizza', 'trà sữa'];

  // Screen 8: Khách vãng lai
  static const String guestTitle = 'Khách vãng lai';
  static const String guestSubtitle = 'Khám phá ẩm thực ngay không cần đăng ký!';
  static const List<String> guestBenefits = [
    'Tìm quán gần bạn',
    'Xem bản đồ & thực đơn',
    'Lưu tạm món yêu thích',
  ];
}
