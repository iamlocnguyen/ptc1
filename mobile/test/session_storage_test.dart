import 'dart:convert';
import 'package:flutter_test/flutter_test.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:mobile/models/models.dart';

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  test('Kiểm thử RoleLoginResponse toJson và fromJson cho Secure Storage', () {
    final user = RoleLoginResponse(
      role: 'user',
      id: 10,
      email: 'test@example.com',
      fullName: 'Nguyễn Văn Test',
      phone: '0987654321',
      sessionId: 'session_abc_123',
    );

    final jsonMap = user.toJson();
    expect(jsonMap['role'], 'user');
    expect(jsonMap['id'], 10);
    expect(jsonMap['email'], 'test@example.com');
    expect(jsonMap['session_id'], 'session_abc_123');

    final jsonString = jsonEncode(jsonMap);
    final restoredUser = RoleLoginResponse.fromJson(jsonDecode(jsonString));

    expect(restoredUser.id, 10);
    expect(restoredUser.email, 'test@example.com');
    expect(restoredUser.fullName, 'Nguyễn Văn Test');
    expect(restoredUser.sessionId, 'session_abc_123');
    expect(restoredUser.accessToken, 'session_abc_123');
  });

  test('Kiểm thử ghi và đọc session qua FlutterSecureStorage', () async {
    FlutterSecureStorage.setMockInitialValues({});
    const storage = FlutterSecureStorage();

    final user = RoleLoginResponse(
      role: 'user',
      id: 5,
      email: 'khachhang@example.com',
      sessionId: 'sess_9999',
    );

    await storage.write(key: 'ptc1_mobile_auth_session', value: jsonEncode(user.toJson()));

    final saved = await storage.read(key: 'ptc1_mobile_auth_session');
    expect(saved, isNotNull);

    final restored = RoleLoginResponse.fromJson(jsonDecode(saved!));
    expect(restored.id, 5);
    expect(restored.email, 'khachhang@example.com');
    expect(restored.sessionId, 'sess_9999');

    // Kiểm thử logout (xóa session)
    await storage.delete(key: 'ptc1_mobile_auth_session');
    final afterLogout = await storage.read(key: 'ptc1_mobile_auth_session');
    expect(afterLogout, isNull);
  });
}
