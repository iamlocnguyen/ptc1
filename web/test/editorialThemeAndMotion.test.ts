import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { normalizeChartCount } from '../src/utils/text.ts';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const webRoot = path.resolve(__dirname, '..');

function readWebFile(relativePath: string): string {
  return fs.readFileSync(path.join(webRoot, relativePath), 'utf8');
}

console.log('--- RUNNING EDITORIAL THEME & MOTION TEST SUITE (REQ-113) ---');

// 1. Happy path: normalizeChartCount with valid finite numbers
assert.equal(normalizeChartCount(12), 12);
assert.equal(normalizeChartCount('42'), 42);
assert.equal(normalizeChartCount(3.5), 3.5);
console.log('✓ Happy Path: normalizeChartCount converts valid finite numbers accurately');

// 2. Case S1: Missing / null / empty / wrong-type inputs return 0 cleanly
const s1Inputs: unknown[] = [null, undefined, '', '   ', '\t\n', true, false, {}, [], 'abc'];
for (const bad of s1Inputs) {
  assert.equal(normalizeChartCount(bad), 0, `Expected 0 for S1 input: ${String(bad)}`);
}
console.log('✓ Case S1: Missing, empty, boolean, and wrong-type chart values clamp to 0');

// 3. Case S2: Out-of-range, negative, zero, NaN, Infinity boundaries
assert.equal(normalizeChartCount(0), 0);
assert.equal(Object.is(normalizeChartCount(-0), 0), true);
assert.equal(normalizeChartCount(-1), 0);
assert.equal(normalizeChartCount(-999.9), 0);
assert.equal(normalizeChartCount(Number.NaN), 0);
assert.equal(normalizeChartCount(Number.POSITIVE_INFINITY), 0);
assert.equal(normalizeChartCount(Number.NEGATIVE_INFINITY), 0);
assert.equal(normalizeChartCount(Number.MAX_SAFE_INTEGER), Number.MAX_SAFE_INTEGER);
console.log('✓ Case S2: Negative, NaN, and Infinity chart inputs clamp safely to 0');

// 4. Web Editorial token alignment verification
const styleCss = readWebFile('src/style.css');
assert.ok(styleCss.includes('--bg: #fafaf8;'), 'style.css must define Editorial --bg #fafaf8');
assert.ok(styleCss.includes('--surface-muted: #f3f1ec;'), 'style.css must define Editorial --surface-muted');
assert.ok(styleCss.includes('--line: #efece6;'), 'style.css must define Editorial --line');
assert.ok(styleCss.includes('--line-strong: #ddd8ce;'), 'style.css must define Editorial --line-strong');

const usersCss = readWebFile('src/assets/users-tab.css');
assert.equal(usersCss.includes('#f8fafc'), false, 'users-tab.css must not use legacy Slate #f8fafc');
assert.equal(usersCss.includes('#fef2f2'), false, 'users-tab.css must use CSS variables for bad surface');
assert.ok(usersCss.includes('var(--bg)'), 'users-tab.css should reference var(--bg)');

const adminCss = readWebFile('src/assets/admin-dashboard.css');
for (const legacyHex of ['#2563eb', '#3b82f6', '#1d4ed8', '#eff6ff', '#f8fafc']) {
  assert.equal(
    adminCss.toLowerCase().includes(legacyHex),
    false,
    `admin-dashboard.css should not contain legacy accent/slate color ${legacyHex}`,
  );
}
assert.ok(adminCss.includes('#fafaf8'), 'admin-dashboard.css should include Editorial #fafaf8');
assert.ok(adminCss.includes('#111816'), 'admin-dashboard.css should include Editorial #111816');
console.log('✓ Web CSS files aligned to Editorial tokens with zero legacy blue/slate remnants');

// 5. Web Chart.js Editorial palette + safe empty-state guard
const overviewVue = readWebFile('src/components/admin/DashboardOverviewTab.vue');
assert.ok(overviewVue.includes('EDITORIAL_CHART_PALETTE'), 'DashboardOverviewTab must use Editorial palette');
assert.ok(overviewVue.includes('hasTopRouteData'), 'DashboardOverviewTab must guard empty doughnut chart state');
assert.ok(overviewVue.includes('<Transition name="fade" mode="out-in">'), 'DashboardOverviewTab must animate chart mode switch');
assert.equal(overviewVue.includes('#3b82f6'), false, 'DashboardOverviewTab must not use Tailwind blue #3b82f6');

// 6. Web Admin tab Transitions and Skeleton loading verification
const transitionChecks: Array<{ file: string; marker: string }> = [
  { file: 'src/components/admin/WeatherRulesTab.vue', marker: '<Transition name="tab-fade-slide" mode="out-in">' },
  { file: 'src/components/admin/WeatherRulesTab.vue', marker: '<Transition name="fade" mode="out-in">' },
  { file: 'src/components/admin/IngredientsTab.vue', marker: '<Transition name="tab-fade-slide" mode="out-in">' },
  { file: 'src/components/admin/IngredientsTab.vue', marker: '<Transition name="fade">' },
  { file: 'src/components/admin/MenusTab.vue', marker: '<Transition name="fade" mode="out-in">' },
  { file: 'src/components/admin/UsersTab.vue', marker: 'skeleton-box' },
  { file: 'src/components/admin/UsersTab.vue', marker: '<Transition name="fade" mode="out-in">' },
  { file: 'src/components/admin/RestaurantReportsTab.vue', marker: 'skeleton-box' },
  { file: 'src/components/admin/RestaurantReportsTab.vue', marker: '<Transition name="fade" mode="out-in">' },
  { file: 'src/components/admin/NotificationsTab.vue', marker: 'skeleton-box' },
  { file: 'src/components/admin/ReviewsTab.vue', marker: 'skeleton-box' },
];
for (const { file, marker } of transitionChecks) {
  const src = readWebFile(file);
  assert.ok(src.includes(marker), `${file} missing expected Editorial motion/skeleton marker: ${marker}`);
}

const reviewsVue = readWebFile('src/components/admin/ReviewsTab.vue');
assert.equal(reviewsVue.includes('#e2e8f0'), false, 'ReviewsTab.vue must not hardcode Slate #e2e8f0');
assert.equal(reviewsVue.includes('#64748b'), false, 'ReviewsTab.vue must not hardcode Slate #64748b');

// Guard against wrapping Leaflet container in out-in Transition (DEC-031 / map teardown protection)
const restaurantsVue = readWebFile('src/components/admin/RestaurantsTab.vue');
assert.equal(
  restaurantsVue.includes('<Transition name="fade" mode="out-in">\n        <div class="detail-column"'),
  false,
  'RestaurantsTab.vue must not unmount Leaflet .detail-column via out-in Transition',
);

console.log('✓ Web Admin Transitions, Skeleton Loaders, and Map lifecycle guards verified');
console.log('ALL EDITORIAL THEME & MOTION WEB TESTS PASSED (100%)');
