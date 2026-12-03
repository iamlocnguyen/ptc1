/**
 * Test Suite: Kiểm chứng các bản vá lỗi luồng Web Admin (REQ-105)
 * Chạy bằng: node --experimental-strip-types test/adminBugfixes.test.ts
 */

import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { toNullableNumber, toNullableText } from '../src/utils/text.ts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const WEB_SRC = path.resolve(__dirname, '../src');

function readSrc(relPath: string): string {
  return fs.readFileSync(path.join(WEB_SRC, relPath), 'utf8');
}

function runTests() {
  console.log('--- RUNNING ADMIN BUGFIXES TEST SUITE (REQ-105) ---');

  // 1. Helpers chuẩn hóa payload sửa món (S1/S2/biên 0)
  assert.strictEqual(toNullableText(''), null, 'Chuỗi rỗng phải thành null');
  assert.strictEqual(toNullableText('   \t '), null, 'Chuỗi toàn khoảng trắng phải thành null');
  assert.strictEqual(toNullableText(undefined), null, 'undefined phải thành null');
  assert.strictEqual(toNullableText(null), null, 'null phải giữ null');
  assert.strictEqual(toNullableText('  Nước dùng thanh  '), 'Nước dùng thanh', 'Chuỗi hợp lệ phải được trim');

  assert.strictEqual(toNullableNumber(''), null, 'Số rỗng phải thành null');
  assert.strictEqual(toNullableNumber('   '), null, 'Số khoảng trắng phải thành null');
  assert.strictEqual(toNullableNumber(null), null, 'null phải thành null');
  assert.strictEqual(toNullableNumber(undefined), null, 'undefined phải thành null');
  assert.strictEqual(toNullableNumber('abc'), null, 'Chuỗi không phải số phải thành null');
  assert.strictEqual(toNullableNumber(0), 0, 'Số 0 phải giữ nguyên 0');
  assert.strictEqual(toNullableNumber('0'), 0, 'Chuỗi "0" phải thành số 0');
  assert.strictEqual(toNullableNumber(450), 450, 'Số dương phải giữ nguyên');

  // 2. api.ts: getRestaurantDishes truyền available_only=false & deleteRestaurant gọi /admin/restaurants/
  const apiSrc = readSrc('services/api.ts');
  assert.ok(
    apiSrc.includes('query.append("available_only", String(params?.available_only ?? false))'),
    'getRestaurantDishes phải mặc định truyền available_only=false cho Web Admin',
  );
  assert.ok(
    apiSrc.includes('`/admin/restaurants/${restaurantId}`'),
    'deleteRestaurant phải gọi đúng endpoint /admin/restaurants/{id}',
  );
  assert.ok(
    !apiSrc.includes('request<void>(`/restaurants/${restaurantId}`'),
    'deleteRestaurant không được gọi route public /restaurants/{id}',
  );

  // 3. MenusTab.vue & AdminDashboard.vue: không còn emit('retry'), dùng refresh, gửi null khi xóa trường
  const menusSrc = readSrc('components/admin/MenusTab.vue');
  const dashboardSrc = readSrc('components/AdminDashboard.vue');
  assert.ok(!menusSrc.includes("emit('retry')"), 'MenusTab không được còn emit(\'retry\') chết');
  assert.ok(menusSrc.includes("emit('refresh')"), 'MenusTab phải emit(\'refresh\')');
  assert.ok(menusSrc.includes("(e: 'refresh'): void;"), 'MenusTab phải khai báo refresh trong defineEmits');
  assert.ok(dashboardSrc.includes('@refresh="loadMenuData"'), 'AdminDashboard phải nối @refresh="loadMenuData" cho MenusTab');
  assert.ok(
    menusSrc.includes('description: toNullableText(editDishDesc.value)') &&
      menusSrc.includes('image_url: toNullableText(editDishImageUrl.value)'),
    'MenusTab phải dùng toNullableText để xóa trắng description/image_url khi sửa',
  );

  // 4. IngredientsTab.vue: không reset isCustomAllergen = false trong nhánh __CUSTOM__
  const ingredientsSrc = readSrc('components/admin/IngredientsTab.vue');
  const customBranchMatch = ingredientsSrc.match(
    /if\s*\(val\s*===\s*'__CUSTOM__'\)\s*\{([\s\S]*?)\}\s*else/,
  );
  assert.ok(customBranchMatch, 'Phải tìm thấy nhánh if (val === \'__CUSTOM__\') trong IngredientsTab.vue');
  assert.ok(
    customBranchMatch![1].includes('isCustomAllergen.value = true;') &&
      !customBranchMatch![1].includes('isCustomAllergen.value = false;'),
    'Nhánh __CUSTOM__ không được reset isCustomAllergen.value = false',
  );

  // 5. UsersTab.vue: đánh dấu _partial & không bỏ qua API khi _partial === true
  const usersSrc = readSrc('components/admin/UsersTab.vue');
  assert.ok(usersSrc.includes('_partial: true'), 'initProfileCacheFromUsers phải gắn cờ _partial: true');
  assert.ok(usersSrc.includes('!cached?._partial'), 'fetchSingleProfile chỉ bỏ qua API khi hồ sơ đã nạp đủ (!cached._partial)');
  assert.ok(usersSrc.includes('reactive(new Map'), 'profileCache phải bọc reactive() để cập nhật UI ngay khi tải xong BMI');

  // 6. WeatherRulesTab.vue: không còn biến MaxTemp/MaxHumidity thừa, option mùa khớp backend, cân bằng .form-row
  const weatherSrc = readSrc('components/admin/WeatherRulesTab.vue');
  assert.ok(!weatherSrc.includes('editWeatherMaxTemp'), 'Không được còn biến chết editWeatherMaxTemp');
  assert.ok(!weatherSrc.includes('editWeatherMaxHumidity'), 'Không được còn biến chết editWeatherMaxHumidity');
  const formMatch = weatherSrc.match(/<form id="editWeatherForm"[\s\S]*?<\/form>/);
  assert.ok(formMatch, 'Phải tìm thấy form editWeatherForm');
  const formHtml = formMatch![0];
  assert.ok(!formHtml.includes('<option value="rainy">'), 'Select mùa không được dùng option rainy');
  assert.ok(!formHtml.includes('<option value="dry">'), 'Select mùa không được dùng option dry');
  assert.ok(!formHtml.includes('<option value="all">'), 'Select mùa không được dùng option all');
  assert.ok(formHtml.includes('<option value="all_year">'), 'Select mùa phải dùng all_year khớp backend');

  const openDivs = (formHtml.match(/<div\b/g) || []).length;
  const closeDivs = (formHtml.match(/<\/div>/g) || []).length;
  assert.strictEqual(openDivs, closeDivs, `Thẻ <div> trong editWeatherForm phải cân bằng (${openDivs} vs ${closeDivs})`);

  console.log('ALL ADMIN BUGFIXES TESTS PASSED (100%)');
}

runTests();
