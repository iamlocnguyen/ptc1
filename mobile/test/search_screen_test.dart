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
        reviewsCount: 120,
        isSponsor: true,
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

    // Kiểm tra Top 5 quán tài trợ (không còn gợi ý món ăn hardcode)
    expect(find.text('Top 5 quán tài trợ'), findsOneWidget);
    expect(find.text('Phở Thìn Lò Đúc'), findsOneWidget);
    expect(find.text('Cơm tấm sườn'), findsNothing);
    expect(find.text('Trà sữa'), findsNothing);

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

  testWidgets('SearchScreen chạm vào chip quán tài trợ kích hoạt tìm kiếm và hiển thị kết quả', (tester) async {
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
              isSponsor: true,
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

    // Chạm vào chip quán tài trợ "Phở Thìn Lò Đúc"
    await tester.tap(find.text('Phở Thìn Lò Đúc'));
    await tester.pumpAndSettle(const Duration(milliseconds: 300));

    // Hiển thị kết quả Phở Thìn và không có Bún Chả
    expect(find.text('Phở Thìn Lò Đúc'), findsWidgets);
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
    expect(find.text('Top 5 quán tài trợ'), findsOneWidget);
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
  });

  testWidgets('SearchScreen lọc đúng Top 5 quán tài trợ theo rating, reviewsCount và loại quán thường/ngưng hoạt động', (tester) async {
    final restaurants = [
      Restaurant(id: 10, name: 'Quán Thường 5 Sao', latitude: 21.0, longitude: 105.8, rating: 5.0, reviewsCount: 999, isSponsor: false),
      Restaurant(id: 11, name: 'Quán Donate Ngưng HĐ', latitude: 21.0, longitude: 105.8, rating: 5.0, reviewsCount: 500, isSponsor: true, isActive: false),
      Restaurant(id: 1, name: 'Donate Hạng 1', latitude: 21.0, longitude: 105.8, rating: 4.9, reviewsCount: 50, isSponsor: true),
      Restaurant(id: 2, name: 'Donate Hạng 2', latitude: 21.0, longitude: 105.8, rating: 4.8, reviewsCount: 300, isSponsor: true),
      Restaurant(id: 3, name: 'Donate Hạng 3', latitude: 21.0, longitude: 105.8, rating: 4.8, reviewsCount: 100, isSponsor: true),
      Restaurant(id: 4, name: 'Donate Hạng 4', latitude: 21.0, longitude: 105.8, rating: 4.7, reviewsCount: 20, isSponsor: true),
      Restaurant(id: 5, name: 'Donate Hạng 5', latitude: 21.0, longitude: 105.8, rating: 4.6, reviewsCount: 10, isSponsor: true),
      Restaurant(id: 6, name: 'Donate Bị Loại Hạng 6', latitude: 21.0, longitude: 105.8, rating: 4.2, reviewsCount: 5, isSponsor: true),
    ];

    await tester.pumpWidget(
      MaterialApp(
        home: SearchScreen(
          api: _FixedListApiService(restaurants),
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Donate Hạng 1'), findsOneWidget);
    expect(find.text('Donate Hạng 2'), findsOneWidget);
    expect(find.text('Donate Hạng 3'), findsOneWidget);
    expect(find.text('Donate Hạng 4'), findsOneWidget);
    expect(find.text('Donate Hạng 5'), findsOneWidget);

    expect(find.text('Quán Thường 5 Sao'), findsNothing);
    expect(find.text('Quán Donate Ngưng HĐ'), findsNothing);
    expect(find.text('Donate Bị Loại Hạng 6'), findsNothing);
  });

  testWidgets('SearchScreen xử lý 0 quán tài trợ và tên quán dài không bị tràn', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        home: SearchScreen(
          api: _FixedListApiService([
            Restaurant(id: 1, name: 'Quán Thường Không Donate', latitude: 21.0, longitude: 105.8, rating: 4.9, isSponsor: false),
          ]),
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Hiện chưa có quán tài trợ nổi bật'), findsOneWidget);
    expect(find.text('Quán Thường Không Donate'), findsNothing);

    // Trường hợp tên quán rất dài + rating null
    const longName = 'Nhà Hàng Đặc Sản Ẩm Thực Truyền Thống Gia Lâm Hà Nội Siêu Dài Để Kiểm Tra Tràn Khung';
    await tester.pumpWidget(
      MaterialApp(
        home: SearchScreen(
          key: const ValueKey('long_name_search'),
          api: _FixedListApiService([
            Restaurant(id: 2, name: longName, latitude: 21.0, longitude: 105.8, rating: null, isSponsor: true),
          ]),
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text(longName), findsOneWidget);
  });

  testWidgets('SearchScreen hiển thị lỗi và cho phép thử lại khi API tải danh sách quán thất bại', (tester) async {
    final flakyApi = _FlakySearchApiService();

    await tester.pumpWidget(
      MaterialApp(
        home: SearchScreen(
          api: flakyApi,
          onRequireLogin: () {},
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Không thể tải danh sách quán gợi ý'), findsOneWidget);
    expect(find.text('Thử lại'), findsOneWidget);

    // Cho API phục hồi và bấm Thử lại
    flakyApi.shouldFail = false;
    await tester.tap(find.text('Thử lại'));
    await tester.pumpAndSettle();

    expect(find.text('Quán Donate Phục Hồi'), findsOneWidget);
    expect(find.text('Không thể tải danh sách quán gợi ý'), findsNothing);
  });

  testWidgets('SearchScreen hiển thị khoảng cách thực tế, chuẩn hóa tên ALL-CAPS và chặn tọa độ lỗi S1/S2', (tester) async {
    final items = [
      Restaurant(
        id: 101,
        name: 'BÚN ĐẬU KIỀU GIA',
        address: 'Số 65 Trường Chinh Nông Nghiệp',
        latitude: 21.0095,
        longitude: 105.9345,
        rating: 4.8,
        openTime: '07:00',
        closeTime: '22:00',
      ),
      Restaurant(
        id: 102,
        name: 'Bún cá tọa độ rỗng',
        address: 'Trâu Quỳ',
        latitude: 0.0,
        longitude: 0.0,
        rating: 4.5,
        openTime: '07:00',
        closeTime: '22:00',
      ),
    ];

    // 1. Happy path: truyền userLat/userLon hợp lệ -> hiện khoảng cách thật (mét), tên ALL-CAPS được chuẩn hóa
    await tester.pumpWidget(
      MaterialApp(
        home: SearchScreen(
          key: const ValueKey('valid_coords_search'),
          api: _FixedListApiService(items),
          onRequireLogin: () {},
          userLat: 21.006256,
          userLon: 105.932365,
          initialQuery: 'Bún',
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Bún Đậu Kiều Gia'), findsOneWidget);
    expect(find.text('BÚN ĐẬU KIỀU GIA'), findsNothing);
    expect(find.textContaining('m'), findsWidgets);
    expect(find.textContaining('NaN'), findsNothing);

    // 2. Case SAI S1/S2: truyền userLat = NaN / ngoài biên [-90, 90] -> không sinh NaNm, fallback an toàn về Gần bạn
    await tester.pumpWidget(
      MaterialApp(
        home: SearchScreen(
          key: const ValueKey('invalid_nan_coords_search'),
          api: _FixedListApiService(items),
          onRequireLogin: () {},
          userLat: double.nan,
          userLon: 200.0,
          initialQuery: 'Bún',
        ),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.textContaining('NaN'), findsNothing);
    expect(find.textContaining('Infinity'), findsNothing);
    expect(find.text('Gần bạn'), findsNWidgets(2));
  });
}

class _FixedListApiService extends ApiService {
  final List<Restaurant> items;
  _FixedListApiService(this.items);

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async => items;
}

class _FlakySearchApiService extends ApiService {
  bool shouldFail = true;

  @override
  Future<List<Restaurant>> getRestaurants({int skip = 0, int limit = 200}) async {
    if (shouldFail) {
      throw Exception('Network error');
    }
    return [
      Restaurant(id: 99, name: 'Quán Donate Phục Hồi', latitude: 21.0, longitude: 105.8, rating: 4.9, isSponsor: true),
    ];
  }
}
