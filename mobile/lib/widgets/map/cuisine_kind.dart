import 'package:flutter/material.dart';

/// Phân loại nhóm ẩm thực chuẩn hóa dùng làm nguồn sự thật duy nhất
/// cho cả Marker bản đồ (`GoogleMapsPinWidget`) và Bảng chú giải (`MarkerLegendSheet`).
enum CuisineKind {
  vegetarian,
  cafe,
  bar,
  dessert,
  bakery,
  grill,
  traditional,
  noodle,
  rice,
  fastFood,
  general,
}

@immutable
class CuisineSpec {
  final CuisineKind kind;

  /// Nhãn chuẩn tiếng Việt (khớp khóa của `DisplayFormat.categoryLabel`).
  final String label;

  /// Màu nền pin theo bảng màu trầm Classic Monochrome Editorial.
  final Color color;

  /// Danh sách từ khóa đã bỏ dấu, chữ thường để khớp theo ranh giới từ.
  final List<String> keywords;

  const CuisineSpec({
    required this.kind,
    required this.label,
    required this.color,
    required this.keywords,
  });
}

const Map<CuisineKind, CuisineSpec> kCuisineSpecs = <CuisineKind, CuisineSpec>{
  CuisineKind.vegetarian: CuisineSpec(
    kind: CuisineKind.vegetarian,
    label: 'Ẩm thực Chay & Thực dưỡng',
    color: Color(0xFF1E8E3E),
    keywords: ['chay', 'thuc duong', 'vegan', 'vegetarian'],
  ),
  CuisineKind.cafe: CuisineSpec(
    kind: CuisineKind.cafe,
    label: 'Cà phê & Thức uống giải khát',
    color: Color(0xFFB06000),
    keywords: ['ca phe', 'cafe', 'coffee', 'tra sua', 'tra dao', 'tra', 'tea'],
  ),
  CuisineKind.bar: CuisineSpec(
    kind: CuisineKind.bar,
    label: 'Ốc & Quán lai rai',
    color: Color(0xFF1A73E8),
    keywords: ['oc', 'so', 'ngao', 'nhau', 'hau', 'hen', 'bia', 'bar', 'pub', 'beer', 'cocktail'],
  ),
  CuisineKind.dessert: CuisineSpec(
    kind: CuisineKind.dessert,
    label: 'Chè & Tráng miệng',
    color: Color(0xFFD01884),
    keywords: ['che', 'kem', 'caramen', 'tau hu', 'flan', 'dessert', 'yaourt', 'sua chua'],
  ),
  CuisineKind.bakery: CuisineSpec(
    kind: CuisineKind.bakery,
    label: 'Bánh mì',
    color: Color(0xFFE37400),
    keywords: ['banh mi', 'banh my', 'bakery', 'pate', 'croissant', 'banh ngot'],
  ),
  CuisineKind.grill: CuisineSpec(
    kind: CuisineKind.grill,
    label: 'Lẩu & Nướng',
    color: Color(0xFFD93025),
    keywords: ['lau', 'nuong', 'bbq', 'bo tang', 'grill', 'quay', 'barbecue'],
  ),
  CuisineKind.traditional: CuisineSpec(
    kind: CuisineKind.traditional,
    label: 'Bánh truyền thống & Món cuốn',
    color: Color(0xFFEA8600),
    keywords: ['banh cuon', 'banh xeo', 'goi cuon', 'bun cha', 'bun dau', 'banh beo', 'bot loc'],
  ),
  CuisineKind.noodle: CuisineSpec(
    kind: CuisineKind.noodle,
    label: 'Phở, Bún & Món nước',
    color: Color(0xFFF29900),
    keywords: ['pho', 'bun', 'mien', 'my', 'mi', 'hu tieu', 'banh canh', 'ramen', 'udon'],
  ),
  CuisineKind.rice: CuisineSpec(
    kind: CuisineKind.rice,
    label: 'Cơm & Xôi',
    color: Color(0xFFE8710A),
    keywords: ['com', 'xoi', 'nieu', 'suon nuong', 'rice', 'chao'],
  ),
  CuisineKind.fastFood: CuisineSpec(
    kind: CuisineKind.fastFood,
    label: 'Đồ ăn vặt',
    color: Color(0xFFC5221F),
    keywords: ['an vat', 'nem', 'khoai', 'banh trang', 'pizza', 'burger', 'ga ran', 'fast food', 'snack'],
  ),
  CuisineKind.general: CuisineSpec(
    kind: CuisineKind.general,
    label: 'Ẩm thực',
    color: Color(0xFFEA8600),
    keywords: [],
  ),
};

/// Thứ tự ưu tiên khi phân loại quán ăn (trùng với thứ tự cũ để không vỡ hành vi).
const List<CuisineKind> kCuisineMatchPriority = <CuisineKind>[
  CuisineKind.vegetarian,
  CuisineKind.bar,
  CuisineKind.dessert,
  CuisineKind.traditional,
  CuisineKind.bakery,
  CuisineKind.noodle,
  CuisineKind.rice,
  CuisineKind.grill,
  CuisineKind.cafe,
  CuisineKind.fastFood,
];

/// Thứ tự hiển thị trong Bảng chú giải (`MarkerLegendSheet`).
const List<CuisineKind> kCuisineLegendOrder = <CuisineKind>[
  CuisineKind.noodle,
  CuisineKind.rice,
  CuisineKind.grill,
  CuisineKind.traditional,
  CuisineKind.bar,
  CuisineKind.vegetarian,
  CuisineKind.dessert,
  CuisineKind.cafe,
  CuisineKind.bakery,
  CuisineKind.fastFood,
];

const String _viFrom =
    'àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ';
const String _viTo =
    'aaaaaaaaaaaaaaaaaeeeeeeeeeeeiiiiiooooooooooooooooouuuuuuuuuuuyyyyyd';

final Map<int, String> _viFoldMap = <int, String>{
  for (var i = 0; i < _viFrom.length; i++) _viFrom.codeUnitAt(i): _viTo[i],
};

/// Bỏ dấu tiếng Việt và chuẩn hóa chuỗi để khớp từ khóa an toàn.
/// Cắt tối đa 200 ký tự để tránh xử lý chuỗi quá dài bất thường (S2).
String foldVietnamese(String? input) {
  if (input == null || input.isEmpty) return '';
  final trimmed = input.length > 200 ? input.substring(0, 200) : input;
  final buffer = StringBuffer();
  for (final rune in trimmed.toLowerCase().runes) {
    buffer.write(_viFoldMap[rune] ?? String.fromCharCode(rune));
  }
  return buffer.toString().replaceAll(RegExp(r'[^a-z0-9 ]+'), ' ').replaceAll(RegExp(r'\s+'), ' ').trim();
}

final Map<CuisineKind, RegExp> _cuisineMatchers = <CuisineKind, RegExp>{
  for (final kind in kCuisineMatchPriority)
    kind: RegExp(
      r'(?:^| )(?:' +
          kCuisineSpecs[kind]!.keywords.map(foldVietnamese).map(RegExp.escape).join('|') +
          r')(?: |$)',
    ),
};

final Map<String, CuisineKind> _resolveCache = <String, CuisineKind>{};

/// Phân loại quán ăn thành [CuisineKind].
/// Ưu tiên khớp trên [name] trước, sau đó mới xét [description].
CuisineKind resolveCuisineKind(String? name, String? description) {
  final safeName = name ?? '';
  final safeDesc = description ?? '';
  final cacheKey = '$safeName\u0000$safeDesc';
  final cached = _resolveCache[cacheKey];
  if (cached != null) return cached;

  // Giới hạn kích thước cache để tránh phình bộ nhớ nếu có nhiều truy vấn động.
  if (_resolveCache.length > 1000) {
    _resolveCache.clear();
  }

  final foldedName = foldVietnamese(safeName);
  final foldedDesc = foldVietnamese(safeDesc);
  var result = CuisineKind.general;

  for (final source in <String>[foldedName, foldedDesc]) {
    if (source.isEmpty) continue;
    var matched = false;
    for (final kind in kCuisineMatchPriority) {
      if (_cuisineMatchers[kind]!.hasMatch(source)) {
        result = kind;
        matched = true;
        break;
      }
    }
    if (matched) break;
  }

  _resolveCache[cacheKey] = result;
  return result;
}
