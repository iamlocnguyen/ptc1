import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/l10n/app_language.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/home_screen.dart';
import 'package:mobile/screens/search_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/services/location_service.dart';
import 'package:mobile/widgets/search_history_block.dart';

class MockSearchApiService extends ApiService {
  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    return [
      Restaurant(
        id: 1,
        name: 'Phở Thìn Lò Đúc',
        address: '13 Lò Đúc, Hai Bà Trưng, Hà Nội',
        description: 'Phở bò tái lăn nổi tiếng lâu đời',
        latitude: 21.0285,
        longitude: 105.8542,
        rating: 4.8,
        openTime: '06:00',
        closeTime: '22:00',
        distanceKm: 1.2,
      ),
      Restaurant(
        id: 2,
        name: 'Bún Chả Đắc Kim',
        address: '1 Hàng Mành, Hoàn Kiếm, Hà Nội',
        description: 'Bún chả truyền thống Hà Nội',
        latitude: 21.0300,
        longitude: 105.8500,
        rating: 4.6,
        openTime: '08:30',
        closeTime: '21:00',
        distanceKm: 2.5,
      ),
    ];
  }

  @override
  Future<CurrentWeather> getCurrentWeather({double? lat, double? lon}) async {
    return CurrentWeather(
      temperature: 20.0,
      condition: 'rain',
      description: 'Mưa nhẹ se lạnh',
      humidity: 80,
      latitude: 21.0285,
      longitude: 105.8542,
      locationName: 'Hà Nội',
    );
  }
}

void main() {
  setUp(() {
    LocationService.debugProvider = () async => null;
    SearchHistoryManager.clear();
    SearchHistoryManager.add('Phở');
    SearchHistoryManager.add('Bún chả');
  });

  tearDown(() {
    LocationService.debugProvider = null;
  });

  testWidgets('SearchScreen khởi tạo hiển thị lịch sử và trending tags, không còn khung gợi ý thời tiết', (tester) async {
    final mockApi = MockSearchApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: SearchScreen(
          api: mockApi,
          onRequireLogin: () {},
          currentWeather: CurrentWeather(
            temperature: 20.0,
            condition: 'rain',
            description: 'Mưa se lạnh',
            humidity: 80,
            latitude: 21.0285,
            longitude: 105.8542,
            locationName: 'Hà Nội',
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Kiểm tra top bar có ô TextField
    expect(find.byType(TextField), findsOneWidget);

    // Kiểm tra Lịch sử tìm kiếm
    expect(find.text('Phở'), findsWidgets);
    expect(find.text('Bún chả'), findsWidgets);

    // Kiểm tra Xu hướng tìm kiếm 🔥
    expect(find.text('Xu hướng tìm kiếm hôm nay'), findsOneWidget);
    expect(find.text('Cơm tấm sườn'), findsOneWidget);
    expect(find.text('Trà sữa'), findsOneWidget);

    // Xác nhận đã bỏ khung gợi ý thời tiết
    expect(find.textContaining('se lạnh'), findsNothing);
  });

  testWidgets('SearchScreen tìm kiếm tức thì và lọc danh sách quán chính xác', (tester) async {
    final mockApi = MockSearchApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: SearchScreen(
          api: mockApi,
          onRequireLogin: () {},
          initialRestaurants: [
            Restaurant(
              id: 1,
              name: 'Phở Thìn Lò Đúc',
              address: '13 Lò Đúc',
              latitude: 21.0285,
              longitude: 105.8542,
              rating: 4.8,
            ),
            Restaurant(
              id: 2,
              name: 'Bún Chả Đắc Kim',
              address: '1 Hàng Mành',
              latitude: 21.0300,
              longitude: 105.8500,
              rating: 4.6,
            ),
          ],
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Nhập từ khoá "Phở"
    await tester.enterText(find.byType(TextField), 'Phở');
    await tester.pumpAndSettle(const Duration(milliseconds: 300));

    // Kết quả phải có Phở Thìn và không có Bún Chả
    expect(find.text('Phở Thìn Lò Đúc'), findsOneWidget);
    expect(find.text('Bún Chả Đắc Kim'), findsNothing);
    expect(find.textContaining('Tìm thấy 1 kết quả'), findsOneWidget);

    // Tìm kiếm cụm từ ghép "Phở bò" (tự động nhận diện token và món ăn)
    await tester.enterText(find.byType(TextField), 'Phở bò');
    await tester.pumpAndSettle(const Duration(milliseconds: 300));
    expect(find.text('Phở Thìn Lò Đúc'), findsOneWidget);

    // Chuyển sang tìm "Bún chả"
    await tester.enterText(find.byType(TextField), 'Bún chả');
    await tester.pumpAndSettle(const Duration(milliseconds: 300));
    expect(find.text('Bún Chả Đắc Kim'), findsOneWidget);
    expect(find.text('Phở Thìn Lò Đúc'), findsNothing);
  });

  testWidgets('SearchScreen chạm vào Trending Tag kích hoạt tìm kiếm và hiển thị kết quả', (tester) async {
    final mockApi = MockSearchApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: SearchScreen(
          api: mockApi,
          onRequireLogin: () {},
          initialRestaurants: [
            Restaurant(
              id: 1,
              name: 'Phở Thìn Lò Đúc',
              address: '13 Lò Đúc',
              latitude: 21.0285,
              longitude: 105.8542,
              rating: 4.8,
            ),
            Restaurant(
              id: 2,
              name: 'Bún Chả Đắc Kim',
              address: '1 Hàng Mành',
              latitude: 21.0300,
              longitude: 105.8500,
              rating: 4.6,
            ),
          ],
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Chạm vào chip Trending "Phở bò"
    await tester.tap(find.text('Phở bò'));
    await tester.pumpAndSettle(const Duration(milliseconds: 300));

    // Hiển thị kết quả Phở Thìn
    expect(find.text('Phở Thìn Lò Đúc'), findsOneWidget);
    expect(find.text('Bún Chả Đắc Kim'), findsNothing);
  });

  testWidgets('HomeScreen trigger search bar mở SearchScreen khi chạm vào', (tester) async {
    tester.view.physicalSize = const Size(800, 1600);
    tester.view.devicePixelRatio = 1.0;
    addTearDown(() {
      tester.view.resetPhysicalSize();
      tester.view.resetDevicePixelRatio();
    });

    final mockApi = MockSearchApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          api: mockApi,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    // Tìm nút tìm kiếm gọn trên top bar Home
    final searchTrigger = find.byKey(const ValueKey('home_search_button'));
    expect(searchTrigger, findsOneWidget);

    // Bấm vào thanh tìm kiếm
    await tester.tap(searchTrigger);
    await tester.pumpAndSettle();

    // Sau khi bấm, SearchScreen được mở với TextField autofocus
    expect(find.byType(SearchScreen), findsOneWidget);
    expect(find.text('Xu hướng tìm kiếm hôm nay'), findsOneWidget);
  });

  testWidgets('SearchScreen và HomeScreen chỉ hiển thị placeholder tìm quán ăn (VI/EN)', (tester) async {
    AppLanguage.instance.setLocale(const Locale('vi'));
    addTearDown(() => AppLanguage.instance.setLocale(const Locale('vi')));

    final mockApi = MockSearchApiService();

    // 1. Tiếng Việt trên SearchScreen
    await tester.pumpWidget(
      MaterialApp(
        home: SearchScreen(
          api: mockApi,
          onRequireLogin: () {},
          initialRestaurants: const [],
        ),
      ),
    );
    await tester.pumpAndSettle();

    final textFieldVi = tester.widget<TextField>(find.byType(TextField));
    final hintVi = textFieldVi.decoration?.hintText ?? '';
    expect(hintVi, 'Tìm quán ăn...');
    expect(hintVi.toLowerCase(), isNot(contains('món ăn')));

    // 2. Tiếng Việt trên HomeScreen banner
    await tester.pumpWidget(
      MaterialApp(
        home: HomeScreen(
          api: mockApi,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();
    final homeSearchButton = find.byKey(const ValueKey('home_search_button'));
    expect(
      find.descendant(
        of: homeSearchButton,
        matching: find.text('Tìm quán ăn...'),
      ),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: homeSearchButton,
        matching: find.textContaining('món ăn'),
      ),
      findsNothing,
    );

    // 3. Tiếng Anh trên SearchScreen
    AppLanguage.instance.setLocale(const Locale('en'));
    await tester.pumpWidget(
      MaterialApp(
        home: SearchScreen(
          api: mockApi,
          onRequireLogin: () {},
          initialRestaurants: const [],
        ),
      ),
    );
    await tester.pumpAndSettle();

    final textFieldEn = tester.widget<TextField>(find.byType(TextField));
    final hintEn = textFieldEn.decoration?.hintText ?? '';
    expect(hintEn, 'Search restaurants...');
    expect(hintEn.toLowerCase(), isNot(contains('dish')));
  });
}
