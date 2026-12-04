/**
 * Test Suite: ADM-001..ADM-008 Web Admin UI/Logic Bugfixes & Regression Guards
 * Run with: node --experimental-strip-types test/adminUiFixes.test.ts
 */

import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { dedupeAllergenOptions, formatCoord } from '../src/utils/text.ts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const WEB_SRC = path.resolve(__dirname, '../src');

function readSrc(relPath: string): string {
  return fs.readFileSync(path.join(WEB_SRC, relPath), 'utf8');
}

console.log('--- RUNNING ADMIN UI FIXES TEST SUITE (ADM-001..ADM-008) ---');

// ---------------------------------------------------------------------------
// 1. ADM-003: formatCoord (Happy + S1 + S2)
// ---------------------------------------------------------------------------
assert.equal(formatCoord(21.0055), '21.00550');
assert.equal(formatCoord(105.932518), '105.93252');
assert.equal(formatCoord('21.0055'), '21.00550');
assert.equal(formatCoord(-12.345678), '-12.34568');
assert.equal(formatCoord(0), '0.00000');
assert.equal(formatCoord(-0), '0.00000');
assert.equal(formatCoord('0'), '0.00000');

// S1: missing / empty / wrong-type
const s1Coords: unknown[] = ['', '   ', '\t\n', null, undefined, true, false, {}, [], 'abc'];
for (const bad of s1Coords) {
  assert.equal(formatCoord(bad), '—', `Expected '—' for S1 coord input: ${String(bad)}`);
}

// S2: invalid numeric / boundary symbols
const s2Coords: unknown[] = ['-', Number.NaN, Number.POSITIVE_INFINITY, Number.NEGATIVE_INFINITY, 'NaN', 'Infinity'];
for (const bad of s2Coords) {
  assert.equal(formatCoord(bad), '—', `Expected '—' for S2 coord input: ${String(bad)}`);
}
console.log('✓ ADM-003: formatCoord handles finite numbers, 0, S1 empty/wrong-type, and S2 NaN/Infinity/"-"');

// ---------------------------------------------------------------------------
// 2. ADM-008: dedupeAllergenOptions (Happy + S1 + alias filtering + preserve)
// ---------------------------------------------------------------------------
const sampleRules = [
  {
    name: 'Mì chính',
    aliases: ['Bột ngọt (mì chính)', 'Bột ngọt'],
    children: [],
  },
  {
    name: 'Hải sản',
    aliases: ['Đồ biển'],
    children: ['Tôm', 'Cua'],
  },
  {
    name: 'Sữa',
    aliases: ['Sữa bò'],
    children: [],
  },
];

const optsNoAlias = dedupeAllergenOptions(sampleRules, [
  'Mì chính',
  'Bột ngọt (mì chính)',
  'Bột ngọt',
  'Hải sản',
  'Tôm',
  'Cua',
  'Sữa',
  'Sữa bò',
  'Đậu phộng',
  '  đậu phộng  ',
  '',
  null,
]);
assert.deepEqual(optsNoAlias, ['Mì chính', 'Hải sản', 'Tôm', 'Cua', 'Sữa', 'Đậu phộng']);

// Preserves existing saved alias value when editing a legacy record
const optsWithSaved = dedupeAllergenOptions(sampleRules, ['Bột ngọt', 'Sữa bò'], 'Sữa bò');
assert.ok(optsWithSaved.includes('Sữa bò'), 'Should preserve existing saved allergen value');
assert.equal(optsWithSaved.includes('Bột ngọt'), false, 'Should still filter unpreserved alias');
console.log('✓ ADM-008: dedupeAllergenOptions filters aliases while keeping canonicals & saved value');

// ---------------------------------------------------------------------------
// 3. ADM-001 & ADM-002: UsersTab.vue & users-tab.css
// ---------------------------------------------------------------------------
const usersVue = readSrc('components/admin/UsersTab.vue');
const usersCss = readSrc('assets/users-tab.css');

assert.ok(
  usersVue.includes('<div v-else :key="selectedUser.id" class="user-detail-content">'),
  'ADM-001: UsersTab must wrap Transition v-else branch in single keyed .user-detail-content div',
);
assert.equal(
  usersVue.includes('<template v-else>\r\n          <!-- Header chi tiết -->') ||
    usersVue.includes('<template v-else>\n          <!-- Header chi tiết -->'),
  false,
  'ADM-001: UsersTab must not leave multi-root <template v-else> inside Transition',
);
assert.ok(
  usersVue.includes('resetUserEditState') &&
    usersVue.includes('favDishesReqSeq') &&
    usersVue.includes('favRestaurantsReqSeq') &&
    usersVue.includes('selectedUser.value?.id !== userId'),
  'ADM-002: UsersTab must reset edit state on user switch and guard stale async fetches',
);
assert.ok(
  usersCss.includes('.user-detail-content') &&
    usersCss.includes('flex: 1;') &&
    usersCss.includes('min-height: 0;'),
  'ADM-001: users-tab.css must style .user-detail-content as flex column',
);
console.log('✓ ADM-001 & ADM-002: UsersTab Transition root, CSS flex chain, and race guards verified');

// ---------------------------------------------------------------------------
// 4. ADM-003 & ADM-004: RestaurantsTab.vue & ImageUploadInput.vue
// ---------------------------------------------------------------------------
const restaurantsVue = readSrc('components/admin/RestaurantsTab.vue');
const imageUploadVue = readSrc('components/common/ImageUploadInput.vue');

assert.equal(restaurantsVue.includes('formLat.toFixed('), false, 'ADM-003: Must not call formLat.toFixed directly');
assert.equal(restaurantsVue.includes('formLon.toFixed('), false, 'ADM-003: Must not call formLon.toFixed directly');
assert.ok(
  restaurantsVue.includes('formatCoord(formLat)') && restaurantsVue.includes('formatCoord(formLon)'),
  'ADM-003: RestaurantsTab must use formatCoord for coord badge',
);
assert.ok(
  restaurantsVue.includes('const lat = toNullableNumber(newLat);') &&
    restaurantsVue.includes('const latNum = toNullableNumber(formLat.value);'),
  'ADM-003: RestaurantsTab must guard empty/non-finite coords with toNullableNumber',
);

assert.ok(
  restaurantsVue.includes('const PAGE_SIZE = 20;') &&
    restaurantsVue.includes('pagedRestaurants') &&
    restaurantsVue.includes('function revealInList(') &&
    restaurantsVue.includes('loading="lazy"'),
  'ADM-004: RestaurantsTab must implement 20-item client pagination, revealInList, and lazy thumbnails',
);
assert.ok(
  restaurantsVue.includes(':deep(.hd)') &&
    restaurantsVue.includes('grid-template-rows: minmax(0, 1fr);') &&
    restaurantsVue.includes('isolation: isolate;'),
  'ADM-004: RestaurantsTab CSS must isolate Leaflet z-index and constrain grid/header',
);
assert.equal(
  restaurantsVue.includes('position: sticky;\n    top: 10px;\n    z-index: 20;') ||
    restaurantsVue.includes('position: sticky;\r\n    top: 10px;\r\n    z-index: 20;'),
  false,
  'ADM-004: .map-panel must not use sticky z-index: 20',
);

const styleStart = restaurantsVue.indexOf('<style scoped>');
const baseMasterIdx = restaurantsVue.indexOf('.master-column {', styleStart);
const baseDetailIdx = restaurantsVue.indexOf('.detail-column {', styleStart);
const baseMapIdx = restaurantsVue.indexOf('.map-panel {', styleStart);
const baseFormIdx = restaurantsVue.indexOf('.form-panel {', styleStart);
const media1200Idx = restaurantsVue.indexOf('@media (max-width: 1200px)', styleStart);
const media1024Idx = restaurantsVue.indexOf('@media (max-width: 1024px)', styleStart);
assert.ok(
  baseMasterIdx > -1 &&
    baseDetailIdx > -1 &&
    baseMapIdx > -1 &&
    baseFormIdx > -1 &&
    media1200Idx > Math.max(baseMasterIdx, baseDetailIdx, baseMapIdx, baseFormIdx) &&
    media1024Idx > Math.max(baseMasterIdx, baseDetailIdx, baseMapIdx, baseFormIdx),
  'ADM-004: RestaurantsTab @media (max-width: 1200px/1024px) must appear AFTER base panel rules',
);
assert.ok(
  imageUploadVue.includes("uploadMode === 'restaurant' ? 'Xem trước ảnh cửa hàng' : 'Xem trước ảnh món'"),
  'ADM-004: ImageUploadInput must render mode-appropriate alt text',
);

// Check DashboardOverviewTab & MenusTab .toFixed safety
const overviewVue = readSrc('components/admin/DashboardOverviewTab.vue');
const menusVue = readSrc('components/admin/MenusTab.vue');
assert.ok(
  overviewVue.includes('formattedAverageRating') && overviewVue.includes('Number.isFinite'),
  'ADM-003: DashboardOverviewTab must guard average_rating .toFixed with Number.isFinite',
);
assert.ok(
  menusVue.includes('Number.isFinite(Number(r.rating))'),
  'ADM-003: MenusTab must guard r.rating .toFixed with Number.isFinite',
);
console.log('✓ ADM-003 & ADM-004: RestaurantsTab coords, pagination, CSS cascade, z-index, and ImageUploadInput verified');

// ---------------------------------------------------------------------------
// 5. ADM-005 & ADM-006: IngredientsTab.vue
// ---------------------------------------------------------------------------
const ingredientsVue = readSrc('components/admin/IngredientsTab.vue');
const apiSrc = readSrc('services/api.ts');
assert.ok(
  apiSrc.includes('/ingredients/allergens?canonical_only=true'),
  'ADM-008: api.ts getAllergenOptions must pass ?canonical_only=true',
);
assert.ok(
  ingredientsVue.includes('description: normalizedDescription') &&
    ingredientsVue.includes('allergen_group: normalizedAllergen') &&
    ingredientsVue.includes('toNullableText(formDescription.value)') &&
    ingredientsVue.includes('toNullableText(formAllergenGroup.value)'),
  'ADM-005: IngredientsTab must normalize optional fields via toNullableText',
);
assert.ok(
  ingredientsVue.includes('.ingredients-subpanel {') &&
    ingredientsVue.includes('table-layout: fixed;') &&
    ingredientsVue.includes('max-width: 100%;') &&
    ingredientsVue.includes('dedupeAllergenOptions('),
  'ADM-006 & ADM-008: IngredientsTab must fix subpanel flex, table-layout: fixed, .ing-desc max-width, and allergen dedupe',
);
console.log('✓ ADM-005 & ADM-006: IngredientsTab nullable fields & fixed table layout verified');

// ---------------------------------------------------------------------------
// 6. ADM-007: AppLayout.vue, DashboardOverviewTab.vue, users-tab.css
// ---------------------------------------------------------------------------
const appLayoutVue = readSrc('components/common/AppLayout.vue');
assert.ok(
  appLayoutVue.includes("'brand me'") &&
    appLayoutVue.includes("'nav nav'") &&
    appLayoutVue.includes('grid-template-columns: minmax(0, 1fr);'),
  'ADM-007: AppLayout mobile header must use 2-row grid keeping .me visible',
);
assert.equal(
  /\.brand-text small,\s*\.me,\s*\.nav-btn em/m.test(appLayoutVue),
  false,
  'ADM-007: AppLayout must not hide .me at <=860px',
);
assert.ok(
  overviewVue.includes('.recent-card table {') &&
    overviewVue.includes('min-width: 0;') &&
    overviewVue.includes('@media (max-width: 640px)'),
  'ADM-007: DashboardOverviewTab must override table min-width and stack rows at <=640px',
);
assert.ok(
  usersCss.includes('grid-template-columns: minmax(0, 1fr);') &&
    usersCss.includes('@media (max-width: 600px)') &&
    usersCss.includes('.detail-header {'),
  'ADM-007: users-tab.css must handle mobile split and compact detail header',
);
console.log('✓ ADM-007: Mobile responsive AppLayout, Overview table, and UsersTab verified');

// ---------------------------------------------------------------------------
// 7. ADM-008: Modals, novalidate + inline alerts, WeatherRulesTab snapshot, ContextRulesPanel copy
// ---------------------------------------------------------------------------
const weatherVue = readSrc('components/admin/WeatherRulesTab.vue');
const baseModalVue = readSrc('components/common/BaseModal.vue');
const tagsVue = readSrc('components/admin/TagsTab.vue');
const allergenPanelVue = readSrc('components/admin/AllergenRulesPanel.vue');
const contextPanelVue = readSrc('components/admin/ContextRulesPanel.vue');
const notificationsVue = readSrc('components/admin/NotificationsTab.vue');

assert.equal(menusVue.includes(':close-on-backdrop="false"'), false, 'ADM-008: MenusTab must allow backdrop close');
assert.equal(weatherVue.includes(':close-on-backdrop="false"'), false, 'ADM-008: WeatherRulesTab must allow backdrop close');
assert.ok(baseModalVue.includes("size?: 'sm' | 'md' | 'lg'"), 'ADM-008: BaseModal must support size prop');
assert.ok(
  weatherVue.includes('newCatLabelIds.value = []') && weatherVue.includes('createCatSnapshot'),
  'ADM-008: WeatherRulesTab openCreateCatModal must initialize empty labels with snapshot',
);
assert.equal(contextPanelVue.includes('>Huỷ<'), false, 'ADM-008: ContextRulesPanel must use Hủy instead of Huỷ');

const formFiles: Array<{ name: string; src: string }> = [
  { name: 'RestaurantsTab.vue', src: restaurantsVue },
  { name: 'MenusTab.vue', src: menusVue },
  { name: 'WeatherRulesTab.vue', src: weatherVue },
  { name: 'IngredientsTab.vue', src: ingredientsVue },
  { name: 'TagsTab.vue', src: tagsVue },
  { name: 'AllergenRulesPanel.vue', src: allergenPanelVue },
  { name: 'ContextRulesPanel.vue', src: contextPanelVue },
  { name: 'NotificationsTab.vue', src: notificationsVue },
];
for (const { name, src } of formFiles) {
  assert.ok(src.includes('novalidate'), `ADM-008: ${name} must use novalidate on forms`);
  assert.ok(
    src.includes('role="alert"') && src.includes('alert-error'),
    `ADM-008: ${name} must render inline role="alert" alert-error banner`,
  );
}
console.log('✓ ADM-008: Modal props, backdrop close, inline validation alerts, and copy verified');

console.log('ALL ADMIN UI FIXES TESTS PASSED (100%)');
