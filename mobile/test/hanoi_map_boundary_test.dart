import 'package:flutter/material.dart';
import 'package:flutter_map/flutter_map.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:latlong2/latlong.dart';
import 'package:mobile/screens/map_screen.dart';
import 'package:mobile/models/models.dart';
import 'package:mobile/services/api_service.dart';
import 'package:shared_preferences/shared_preferences.dart';

class MockApiService extends ApiService {
  @override
  Future<List<Restaurant>> getRestaurants({int limit = 500, int skip = 0}) async {
    return [
      Restaurant(
        id: 1,
        name: 'Phở Hoàn Kiếm',
        latitude: 21.0285,
        longitude: 105.8542,
        address: 'Hồ Hoàn Kiếm, Hà Nội',
        rating: 4.8,
        isSponsor: true,
      ),
      Restaurant(
        id: 2,
        name: 'Bún Chả Trâu Quỳ',
        latitude: 21.0140,
        longitude: 105.9320,
        address: 'Trâu Quỳ, Gia Lâm, Hà Nội',
        rating: 4.5,
        isSponsor: false,
      ),
    ];
  }

  @override
  Future<List<Restaurant>> getPresetHubRestaurants({String? hub, int limit = 100}) async {
    return await getRestaurants();
  }

  @override
  Future<List<Restaurant>> getNearbyRestaurants({
    required double lat,
    required double lon,
    double radiusKm = 2.0,
    bool autoExpand = true,
  }) async {
    return await getRestaurants();
  }
}

void main() {
  setUp(() {
    SharedPreferences.setMockInitialValues({});
  });

  group('Hà Nội Map Boundary & Geometry Tests (REQ-018)', () {
    test('Bounding box toàn Hà Nội và vùng đệm có toạ độ hợp lệ', () {
      expect(MapScreen.haNoiBounds.southWest.latitude, 20.53);
      expect(MapScreen.haNoiBounds.southWest.longitude, 105.28);
      expect(MapScreen.haNoiBounds.northEast.latitude, 21.39);
      expect(MapScreen.haNoiBounds.northEast.longitude, 106.02);

      expect(MapScreen.haNoiPaddedBounds.southWest.latitude, closeTo(20.41, 0.01));
      expect(MapScreen.haNoiPaddedBounds.northEast.latitude, closeTo(21.51, 0.01));
    });

    test('Đa giác ranh giới haNoiBoundaryPolygon có đủ đỉnh và toạ độ hợp lệ', () {
      expect(MapScreen.haNoiBoundaryPolygon.length, greaterThanOrEqualTo(40));
      for (final pt in MapScreen.haNoiBoundaryPolygon) {
        expect(pt.latitude, inInclusiveRange(20.50, 21.45));
        expect(pt.longitude, inInclusiveRange(105.25, 106.05));
      }
    });

    test('isPointInHaNoi: Happy Path - các địa điểm trên toàn Hà Nội trả về true', () {
      // 1. Hồ Hoàn Kiếm (Trung tâm Thủ đô)
      expect(MapScreen.isPointInHaNoi(const LatLng(21.0285, 105.8542)), isTrue);
      // 2. Gia Lâm (Phía Đông)
      expect(MapScreen.isPointInHaNoi(const LatLng(21.0140, 105.9320)), isTrue);
      // 3. Sóc Sơn (Phía Bắc)
      expect(MapScreen.isPointInHaNoi(const LatLng(21.2800, 105.8500)), isTrue);
      // 4. Ba Vì (Phía Tây)
      expect(MapScreen.isPointInHaNoi(const LatLng(21.0800, 105.3500)), isTrue);
      // 5. Sơn Tây
      expect(MapScreen.isPointInHaNoi(const LatLng(21.1350, 105.5050)), isTrue);
      // 6. Mỹ Đức / Hương Sơn (Phía Tây Nam)
      expect(MapScreen.isPointInHaNoi(const LatLng(20.6200, 105.7400)), isTrue);
      // 7. Phú Xuyên (Phía Nam)
      expect(MapScreen.isPointInHaNoi(const LatLng(20.7000, 105.9000)), isTrue);
      // 8. Đông Anh (Phía Bắc sông Hồng)
      expect(MapScreen.isPointInHaNoi(const LatLng(21.1400, 105.8500)), isTrue);
      // 9. Hà Đông
      expect(MapScreen.isPointInHaNoi(const LatLng(20.9700, 105.7700)), isTrue);
    });

    test('isPointInHaNoi: Case SAI (S1, S2) - các tỉnh lân cận ngoài Hà Nội trả về false', () {
      // 1. TP. Bắc Ninh (Bắc Ninh)
      expect(MapScreen.isPointInHaNoi(const LatLng(21.1861, 106.0763)), isFalse);
      // 2. TP. Hưng Yên (Hưng Yên)
      expect(MapScreen.isPointInHaNoi(const LatLng(20.6464, 106.0511)), isFalse);
      // 3. TP. Vĩnh Yên (Vĩnh Phúc)
      expect(MapScreen.isPointInHaNoi(const LatLng(21.3090, 105.6049)), isFalse);
      // 4. TP. Hòa Bình (Hòa Bình)
      expect(MapScreen.isPointInHaNoi(const LatLng(20.8136, 105.3383)), isFalse);
      // 5. Phủ Lý (Hà Nam)
      expect(MapScreen.isPointInHaNoi(const LatLng(20.5411, 105.9139)), isFalse);
      // 6. TP. Thái Nguyên
      expect(MapScreen.isPointInHaNoi(const LatLng(21.5942, 105.8482)), isFalse);
      // 7. TP. Bắc Giang
      expect(MapScreen.isPointInHaNoi(const LatLng(21.2731, 106.1946)), isFalse);
      // 8. Tọa độ gốc (0, 0)
      expect(MapScreen.isPointInHaNoi(const LatLng(0.0, 0.0)), isFalse);
      // 9. Tọa độ ngoài Trái Đất
      expect(MapScreen.isPointInHaNoi(const LatLng(95.0, 190.0)), isFalse);
    });

    test('Tương thích ngược: isPointInGiaLam trỏ đúng sang kiểm tra phạm vi dịch vụ', () {
      expect(MapScreen.isPointInGiaLam(const LatLng(21.0285, 105.8542)), isTrue);
      expect(MapScreen.isPointInGiaLam(const LatLng(21.1861, 106.0763)), isFalse);
    });
  });

  group('MapScreen Widget Layer Hierarchy Tests', () {
    testWidgets('MapScreen chứa FlutterMap với PolygonLayer mờ và PolylineLayer ranh giới Teal', (tester) async {
      await tester.pumpWidget(
        MaterialApp(
          home: MapScreen(
            api: MockApiService(),
            onRequireLogin: () {},
          ),
        ),
      );
      await tester.pump();

      // Kiểm tra FlutterMap tồn tại
      final mapFinder = find.byType(FlutterMap);
      expect(mapFinder, findsOneWidget);

      final flutterMap = tester.widget<FlutterMap>(mapFinder);
      expect(flutterMap.options.minZoom, 9.5);

      // Kiểm tra có PolygonLayer phủ mờ bán trong suốt ngoài Hà Nội
      final polygonLayerFinder = find.byType(PolygonLayer);
      expect(polygonLayerFinder, findsOneWidget);

      final polygonLayer = tester.widget<PolygonLayer>(polygonLayerFinder);
      expect(polygonLayer.polygons.isNotEmpty, isTrue);
      final maskPolygon = polygonLayer.polygons.first;
      expect(maskPolygon.holePointsList?.isNotEmpty, isTrue);
      expect(maskPolygon.holePointsList!.first.length, MapScreen.haNoiBoundaryPolygon.length);
      expect(maskPolygon.color, const Color(0x99F1F5F9));

      // Kiểm tra có PolylineLayer ranh giới màu Editorial #111816
      final polylineLayerFinder = find.byType(PolylineLayer);
      expect(polylineLayerFinder, findsOneWidget);

      final polylineLayer = tester.widget<PolylineLayer>(polylineLayerFinder);
      expect(polylineLayer.polylines.isNotEmpty, isTrue);
      final boundaryPolyline = polylineLayer.polylines.first;
      expect(boundaryPolyline.color, const Color(0xFF111816));
      expect(boundaryPolyline.strokeWidth, 2.5);
    });
  });
}
