import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/account_screen.dart';
import 'package:mobile/screens/explore_screen.dart';
import 'package:mobile/screens/favourites_screen.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/widgets/app_header.dart';

class MockAllTabsBellApiService extends ApiService {
  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    return [
      Restaurant(
        id: 1,
        name: 'Quán Ăn Demo',
        address: 'Hà Nội',
        latitude: 21.0046,
        longitude: 105.9387,
        isSponsor: true,
      ),
    ];
  }

  @override
  Future<List<Category>> getAllCategories({bool forceRefresh = false, bool isActiveOnly = true}) async {
    return [
      Category(id: 1, name: 'Món Việt'),
    ];
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 28.0,
      condition: 'Clear',
      description: 'Quang đãng',
      humidity: 60,
      latitude: 21.0046,
      longitude: 105.9387,
      locationName: 'Gia Lâm',
    );
  }

  @override
  Future<List<FavouriteDish>> getUserFavourites(int userId) async {
    return [];
  }
}

void main() {
  testWidgets('Chỉ HomeScreen có nút chuông thông báo, các tab khác (Explore, Map, Fav, Account) không có', (WidgetTester tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final api = MockAllTabsBellApiService();

    // TAB 0: Trang chủ (HomeScreen) - Đã được thêm chuông thông báo theo REQ-034
    await tester.pumpWidget(MaterialApp(home: HomeScreen(api: api, currentUser: null, onRequireLogin: () {})));
    await tester.pumpAndSettle();
    expect(find.byType(AppNotificationBell), findsOneWidget, reason: 'HomeScreen có chuông thông báo');
    expect(find.byIcon(Icons.notifications_none_rounded), findsOneWidget);

    // TAB 1: Khám phá (ExploreScreen)
    await tester.pumpWidget(MaterialApp(home: ExploreScreen(api: api, currentUser: null, onRequireLogin: () {})));
    await tester.pumpAndSettle();
    expect(find.byType(AppNotificationBell), findsNothing, reason: 'ExploreScreen không được có chuông');
    expect(find.byIcon(Icons.notifications_none_rounded), findsNothing);

    // TAB 2: Bản đồ (MapScreen)
    await tester.pumpWidget(MaterialApp(home: MapScreen(api: api, currentUser: null, onRequireLogin: () {})));
    await tester.pumpAndSettle();
    expect(find.byType(AppNotificationBell), findsNothing, reason: 'MapScreen không được có chuông');
    expect(find.byIcon(Icons.notifications_none_rounded), findsNothing);

    // TAB 3: Đã lưu (FavouritesScreen)
    await tester.pumpWidget(
      MaterialApp(
        home: FavouritesScreen(
          api: api,
          currentUser: null,
          onRequireLogin: () {},
          onExplore: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byType(AppNotificationBell), findsNothing, reason: 'FavouritesScreen không được có chuông');
    expect(find.byIcon(Icons.notifications_none_rounded), findsNothing);

    // TAB 4: Cá nhân (AccountScreen)
    await tester.pumpWidget(
      MaterialApp(
        home: AccountScreen(
          api: api,
          currentUser: null,
          onLoginSuccess: (_) {},
          onLogout: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byType(AppNotificationBell), findsNothing, reason: 'AccountScreen không được có chuông');
    expect(find.byIcon(Icons.notifications_none_rounded), findsNothing);
  });
}
