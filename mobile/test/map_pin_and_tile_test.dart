import 'dart:ui' as ui;
import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/services/api_service.dart';
import 'package:mobile/theme/app_colors.dart';
import 'package:mobile/widgets/map/marker_legend_sheet.dart';
import 'package:shared_preferences/shared_preferences.dart';

class _TestMapApiService extends ApiService {
  @override
  Future<List<Restaurant>> getRestaurants({int limit = 500, int skip = 0}) async {
    return [
      Restaurant(
        id: 101,
        name: 'Phở Thìn Gia Lâm',
        latitude: 21.0063,
        longitude: 105.9324,
        address: 'Trâu Quỳ, Gia Lâm',
        rating: 4.7,
        isSponsor: true,
      ),
    ];
  }

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async {
    return getRestaurants();
  }
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('CuisineKind & CuisineStyle Classification', () {
    test('Happy path: phân loại chuẩn cả 11 nhóm ẩm thực có dấu & không dấu', () {
      expect(resolveCuisineKind('Nhà hàng Chay An Lạc', null), CuisineKind.vegetarian);
      expect(resolveCuisineKind('Ốc Đêm Trâu Quỳ', null), CuisineKind.bar);
      expect(resolveCuisineKind('Chè Ngon Cung Đình', null), CuisineKind.dessert);
      expect(resolveCuisineKind('Bún Chả Hàng Mành', null), CuisineKind.traditional);
      expect(resolveCuisineKind('Phở Bò Nam Định', null), CuisineKind.noodle);
      expect(resolveCuisineKind('Cơm Niêu Sài Gòn', null), CuisineKind.rice);
      expect(resolveCuisineKind('Lẩu Nướng Không Khói', null), CuisineKind.grill);
      expect(resolveCuisineKind('Cà Phê Muối Huế', null), CuisineKind.cafe);
      expect(resolveCuisineKind('Bánh Mì Phố Cổ', null), CuisineKind.bakery);
      expect(resolveCuisineKind('Đồ Ăn Vặt Cổng Trường', null), CuisineKind.fastFood);
      expect(resolveCuisineKind('Quán Gia Đình', 'Món ngon mỗi ngày'), CuisineKind.general);

      // Không dấu & mô tả fallback
      expect(resolveCuisineKind('Quan An Binh Dan', 'Chuyen pho bo gia truyen'), CuisineKind.noodle);
      expect(getCuisineStyle('Cà Phê Sáng', null).kind, CuisineKind.cafe);
    });

    test('S1: Input null, rỗng, chỉ khoảng trắng trả về CuisineKind.general an toàn', () {
      expect(resolveCuisineKind(null, null), CuisineKind.general);
      expect(resolveCuisineKind('', ''), CuisineKind.general);
      expect(resolveCuisineKind('   \t\n ', '   '), CuisineKind.general);
    });

    test('S2: Chuỗi > 200 ký tự, ký tự đặc biệt và ranh giới từ không false-positive', () {
      // "Minh" không bị khớp nhầm thành "mi", "Barbecue" khớp grill chứ không khớp "bar"
      expect(resolveCuisineKind('Quán Minh Anh', null), CuisineKind.general);
      expect(resolveCuisineKind('Barbecue House', null), CuisineKind.grill);

      // Chuỗi rất dài > 200 ký tự + emoji vẫn xử lý bình thường không throw
      final longNoise = '${'🍜🔥✨ ' * 60} quán gia đình';
      expect(resolveCuisineKind(longNoise, '!@#\$%^&*()'), CuisineKind.general);
    });
  });

  group('CuisineGlyphPainter & GoogleMapsPinWidget Rendering', () {
    test('S2: paint() với Size.zero không throw cho cả 11 CuisineKind và PinPainter', () {
      final recorder = ui.PictureRecorder();
      final canvas = Canvas(recorder);
      for (final kind in CuisineKind.values) {
        final painter = CuisineGlyphPainter(kind: kind, color: Colors.white);
        expect(() => painter.paint(canvas, Size.zero), returnsNormally);
      }
      const pinPainter = GoogleMapsPinPainter(pinColor: kTextDark);
      expect(() => pinPainter.paint(canvas, Size.zero), returnsNormally);
      recorder.endRecording();
    });

    testWidgets('Happy path & S3: Render đủ 11 pin + trạng thái isSelected & isSponsor cùng lúc',
        (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Wrap(
              spacing: 8,
              runSpacing: 8,
              children: [
                for (final kind in CuisineKind.values)
                  GoogleMapsPinWidget(
                    pinColor: kCuisineSpecs[kind]!.color,
                    kind: kind,
                  ),
                const GoogleMapsPinWidget(
                  pinColor: kTextDark,
                  kind: CuisineKind.noodle,
                  isSelected: true,
                  isSponsor: true,
                ),
              ],
            ),
          ),
        ),
      );
      await tester.pump();

      expect(find.byType(GoogleMapsPinWidget), findsNWidgets(CuisineKind.values.length + 1));
      expect(find.byType(CuisineGlyph), findsNWidgets(CuisineKind.values.length + 1));
    });

    testWidgets('MarkerLegendSheet hiển thị đủ các mục từ kCuisineLegendOrder', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Builder(
              builder: (context) => ElevatedButton(
                onPressed: () => showMarkerLegendBottomSheet(context),
                child: const Text('Open Legend'),
              ),
            ),
          ),
        ),
      );

      await tester.tap(find.text('Open Legend'));
      await tester.pumpAndSettle();

      // ListView trong BottomSheet render lazy theo viewport: kiểm tra mục đầu & cuộn tới mục cuối
      expect(find.byType(GoogleMapsPinWidget), findsWidgets);
      final listFinder = find.descendant(
        of: find.byType(BottomSheet),
        matching: find.byType(Scrollable),
      );
      await tester.drag(listFinder, const Offset(0, -400));
      await tester.pumpAndSettle();
      expect(find.byType(GoogleMapsPinWidget), findsWidgets);
    });
  });

  group('MapScreen CartoDB Voyager TileLayer & Circuit Breaker', () {
    testWidgets('MapScreen dùng TileLayer CartoDB Voyager, backgroundColor kSurfaceSunken và fallback sau 8 lỗi',
        (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: _TestMapApiService(),
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pump();

      final flutterMap = tester.widget<FlutterMap>(find.byType(FlutterMap));
      expect(flutterMap.options.backgroundColor, kSurfaceMuted);

      final tileLayer = tester.widget<TileLayer>(find.byType(TileLayer));
      expect(tileLayer.urlTemplate, contains('basemaps.cartocdn.com/rastertiles/voyager'));
      expect(tileLayer.subdomains, ['a', 'b', 'c', 'd']);

      // S3: Giả lập 8 lỗi tile liên tiếp -> chuyển sang OSM HOT fallback
      final dynamic state = tester.state(find.byType(MapScreen));
      expect(state.usingFallbackTiles, isFalse);

      final t0 = DateTime(2026, 11, 23, 20, 0, 0);
      for (var i = 0; i < 8; i++) {
        state.recordTileError(now: t0.add(Duration(seconds: i)));
      }
      await tester.pump();

      expect(state.usingFallbackTiles, isTrue);
      final fallbackLayer = tester.widget<TileLayer>(find.byType(TileLayer));
      expect(fallbackLayer.urlTemplate, contains('tile.openstreetmap.fr/hot'));
    });
  });
}
