/// Chuẩn hóa Hero tag theo phạm vi danh sách và vị trí item để tránh va chạm
/// ("multiple heroes share the same tag") khi một quán xuất hiện ở nhiều nơi.
abstract final class HeroTags {
  static String restaurantImage(
    int restaurantId, {
    required String scope,
    int index = 0,
  }) =>
      'rest-img/$scope/$restaurantId/$index';
}

abstract final class HeroScopes {
  static const homeNearby = 'home-nearby';
  static const exploreFeatured = 'explore-featured';
  static const exploreBento = 'explore-bento';
  static const exploreQuick = 'explore-quick';
  static const exploreBudget = 'explore-budget';
  static const searchResult = 'search-result';
}
