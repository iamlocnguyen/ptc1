<script setup lang="ts">
import { ref, computed, onMounted, watch, nextTick } from 'vue';
import type {
  RoleLoginResponse,
  Weather,
  WeatherLabelSummary,
  Restaurant,
  Category,
  Dish,
  SystemStats,
  AdminUser,
} from '../types';
import { api } from '../services/api';
import AppLayout from './common/AppLayout.vue';
import DashboardOverviewTab from './admin/DashboardOverviewTab.vue';
import RestaurantsTab from './admin/RestaurantsTab.vue';
import MenusTab from './admin/MenusTab.vue';
import UsersTab from './admin/UsersTab.vue';
import WeatherRulesTab from './admin/WeatherRulesTab.vue';
import IngredientsTab from './admin/IngredientsTab.vue';
import RestaurantReportsTab from './admin/RestaurantReportsTab.vue';
import NotificationsTab from './admin/NotificationsTab.vue';
import { useToast } from '../composables/useToast';

const props = defineProps<{
  admin: RoleLoginResponse;
}>();

const emit = defineEmits<{
  (e: 'logout'): void;
}>();

// --- NAVIGATION STATE ---
type TabKey = 'dashboard' | 'restaurants' | 'menus' | 'ingredients' | 'accounts' | 'weather_rules' | 'reports' | 'notifications';
const currentTab = ref<TabKey>('dashboard');
const ingredientCount = ref<number | undefined>(undefined);
const reportCount = ref<number>(0);
const flaggedReportCount = ref<number>(0);
const notificationCount = ref<number | undefined>(undefined);

async function loadReportStats() {
  try {
    const res = await api.getRestaurantReportsStats();
    reportCount.value = res.pending_reports_count;
    flaggedReportCount.value = res.flagged_restaurants_count;
  } catch (_) {}
}

function handleIngredientCountChanged(count: number) {
  ingredientCount.value = count;
}

const { showToast } = useToast();

function handleRefreshDashboard() {
  loadStats();
  loadRestaurants();
  loadAccounts();
  loadMasterCategories();
  loadReportStats();
  showToast('Đã làm mới dữ liệu tổng quan');
}

function handleDishCreated(dish: Dish) {
  menuDishes.value.unshift(dish);
  loadStats();
}

function handleDishUpdated(dish: Dish) {
  const idx = menuDishes.value.findIndex((d) => d.id === dish.id);
  if (idx !== -1) {
    menuDishes.value[idx] = dish;
  }
  loadStats();
}

function handleDishDeleted(dishId: number) {
  menuDishes.value = menuDishes.value.filter((d) => d.id !== dishId);
  loadStats();
}

function handleCategoryUpdated(cat: Category) {
  const updateInList = (list: Category[]) => {
    const idx = list.findIndex((c) => c.id === cat.id);
    if (idx !== -1) {
      list[idx] = { ...list[idx], ...cat };
    }
  };
  updateInList(masterCategories.value);
  updateInList(menuCategories.value);
  updateInList(globalCategories.value);
}

function handleCategoryDeleted(catId: number) {
  menuCategories.value = menuCategories.value.filter((c) => c.id !== catId);
  masterCategories.value = masterCategories.value.filter((c) => c.id !== catId);
  globalCategories.value = globalCategories.value.filter((c) => c.id !== catId);
  weatherCategoryIds.value.delete(catId);
  weatherCategoryIds.value = new Set(weatherCategoryIds.value);
  loadMenuData();
  loadStats();
}

function scrollToTop() {
  window.scrollTo({ top: 0, left: 0, behavior: 'instant' });
  document.documentElement.scrollTop = 0;
  document.body.scrollTop = 0;
}

watch(currentTab, async () => {
  scrollToTop();
  await nextTick();
  scrollToTop();
});

function handleTabChange(tab: TabKey) {
  scrollToTop();
  currentTab.value = tab;
  if (tab === 'menus') loadMenuData();
  else if (tab === 'accounts') loadAccounts();
  else if (tab === 'weather_rules') loadWeatherRulesData();
  else if (tab === 'restaurants') loadRestaurants();
}

function handleRestaurantCreated(r: Restaurant) {
  restaurants.value.unshift(r);
  selectedMenuRestaurantId.value = r.id;
  loadStats();
}

function handleRestaurantUpdated(r: Restaurant) {
  const idx = restaurants.value.findIndex((item) => item.id === r.id);
  if (idx !== -1) {
    restaurants.value[idx] = r;
  }
  loadStats();
}

function handleRestaurantDeleted(id: number) {
  restaurants.value = restaurants.value.filter((r) => r.id !== id);
  if (selectedMenuRestaurantId.value === id) {
    selectedMenuRestaurantId.value = restaurants.value.length > 0 ? restaurants.value[0].id : null;
    loadMenuData();
  }
  loadStats();
}

// --- DATA STATES ---
const stats = ref<SystemStats | null>(null);
const statsLoading = ref(false);

const restaurants = ref<Restaurant[]>([]);
const restaurantsLoading = ref(false);
// Menus State
const selectedMenuRestaurantId = ref<number | null>(null);
const menuCategories = ref<Category[]>([]);
const masterCategories = ref<Category[]>([]);
const menuDishes = ref<Dish[]>([]);

const availableDishCategories = computed(() => {
  const map = new Map<number, Category>();
  for (const c of masterCategories.value) {
    map.set(c.id, c);
  }
  for (const c of menuCategories.value) {
    map.set(c.id, c);
  }
  return Array.from(map.values()).sort((a, b) => a.display_order - b.display_order || a.name.localeCompare(b.name));
});

async function loadMasterCategories() {
  try {
    masterCategories.value = await api.getAllCategories(false);
  } catch (err: any) {
    console.error('Khong the nap danh muc he thong', err);
  }
}
const menuLoading = ref(false);

// Create Dish Modal State

// Edit Dish Modal State

// Create Category Modal State

// Weather Rules State
const weathers = ref<Weather[]>([]);
const weatherLabels = ref<WeatherLabelSummary[]>([]);
const weatherTotalCount = ref(0);
const globalCategories = ref<Category[]>([]);
const weatherRulesLoading = ref(false);
const selectedWeather = ref<Weather | null>(null);
const weatherCategoryIds = ref<Set<number>>(new Set());
const weatherLinkingMap = ref<Record<number, boolean>>({});

async function loadWeatherRulesData() {
  weatherRulesLoading.value = true;
  try {
    const [labels, paged, catList] = await Promise.all([
      api.getWeatherLabels(),
      api.getWeathersPaged({ limit: 20, offset: 0 }),
      api.getAllCategories(false),
    ]);
    weatherLabels.value = labels;
    weathers.value = paged.items;
    weatherTotalCount.value = paged.total;
    globalCategories.value = catList;
    if (!selectedWeather.value && paged.items.length > 0) {
      selectWeather(paged.items[0]);
    } else if (selectedWeather.value) {
      const current = paged.items.find((w: Weather) => w.id === selectedWeather.value!.id) || paged.items[0];
      if (current) selectWeather(current);
    }
  } catch (err: any) {
    showError(err?.message || 'Không thể nạp dữ liệu thời tiết và danh mục');
  } finally {
    weatherRulesLoading.value = false;
  }
}

async function selectWeather(w: Weather) {
  selectedWeather.value = w;
  const labelInfo = weatherLabels.value.find((l) => l.label === w.label);
  weatherCategoryIds.value = new Set(labelInfo?.recommended_category_ids || []);
}

async function handleToggleWeatherCategory(cat: Category) {
  if (!selectedWeather.value) return;
  const wId = selectedWeather.value.id;
  const isLinked = weatherCategoryIds.value.has(cat.id);
  weatherLinkingMap.value[cat.id] = true;
  try {
    if (isLinked) {
      await api.unlinkWeatherCategory(wId, cat.id);
      weatherCategoryIds.value.delete(cat.id);
      weatherCategoryIds.value = new Set(weatherCategoryIds.value);
      showNotice(`Đã gỡ danh mục "${cat.name}" khỏi thời tiết "${selectedWeather.value.name}"`);
    } else {
      await api.linkWeatherCategory(wId, cat.id);
      weatherCategoryIds.value.add(cat.id);
      weatherCategoryIds.value = new Set(weatherCategoryIds.value);
      showNotice(`Đã liên kết danh mục "${cat.name}" vào thời tiết "${selectedWeather.value.name}"`);
    }
  } catch (err: any) {
    showError(err?.message || 'Không thể cập nhật liên kết thời tiết');
  } finally {
    weatherLinkingMap.value[cat.id] = false;
  }
}



// Accounts State
const users = ref<AdminUser[]>([]);
const accountsLoading = ref(false);


// Notification Alert
const noticeMsg = ref<string | null>(null);
const errorMsg = ref<string | null>(null);

function showNotice(msg: string) {
  noticeMsg.value = msg;
  setTimeout(() => {
    if (noticeMsg.value === msg) noticeMsg.value = null;
  }, 4000);
}

function showError(msg: string) {
  errorMsg.value = msg;
  setTimeout(() => {
    if (errorMsg.value === msg) errorMsg.value = null;
  }, 5000);
}

// --- API ACTIONS ---

function handleWeatherCreated(w: Weather) {
  weathers.value.push(w);
  selectedWeather.value = w;
  weatherCategoryIds.value = new Set();
  loadStats();
}

function handleWeatherUpdated(w: Weather) {
  const idx = weathers.value.findIndex(item => item.id === w.id);
  if (idx !== -1) {
    weathers.value[idx] = { ...weathers.value[idx], ...w };
  }
  if (selectedWeather.value?.id === w.id) {
    selectedWeather.value = { ...selectedWeather.value, ...w };
  }
  loadStats();
}

function handleWeatherDeleted(id: number) {
  weathers.value = weathers.value.filter(item => item.id !== id);
  if (selectedWeather.value?.id === id) {
    selectedWeather.value = weathers.value[0] || null;
    if (selectedWeather.value) {
      selectWeather(selectedWeather.value);
    } else {
      weatherCategoryIds.value = new Set();
    }
  }
  loadStats();
}

function handleGlobalCategoryCreated(cat: Category) {
  globalCategories.value.push(cat);
  masterCategories.value.push(cat);
  if (!menuCategories.value.some((c) => c.id === cat.id)) {
    menuCategories.value.push(cat);
  }
  loadStats();
}

async function loadStats() {
  statsLoading.value = true;
  try {
    const s = await api.getAdminStats();
    stats.value = s;
    if (s) {
      if (s.total_ingredients !== undefined) {
        ingredientCount.value = s.total_ingredients;
      }
      if (s.pending_reports_count !== undefined) {
        reportCount.value = s.pending_reports_count;
      }
      if (s.flagged_restaurants_count !== undefined) {
        flaggedReportCount.value = s.flagged_restaurants_count;
      }
      if (s.total_notifications !== undefined) {
        notificationCount.value = s.total_notifications;
      }
    }
  } catch (err: any) {
    showError(err.message || 'Không thể nạp chỉ số thống kê hệ thống');
  } finally {
    statsLoading.value = false;
  }
}

async function loadRestaurants() {
  restaurantsLoading.value = true;
  try {
    restaurants.value = await api.getAdminRestaurants(0);
    // Nếu chưa chọn quán cho tab menu thì mặc định quán đầu tiên
    if (!selectedMenuRestaurantId.value && restaurants.value.length > 0) {
      selectedMenuRestaurantId.value = restaurants.value[0].id;
    }
  } catch (err: any) {
    showError(err.message || 'Không thể nạp danh sách quán ăn');
  } finally {
    restaurantsLoading.value = false;
  }
}

let currentMenuRequestId = 0;
async function loadMenuData() {
  if (!selectedMenuRestaurantId.value) {
    menuCategories.value = [];
    menuDishes.value = [];
    return;
  }
  const reqId = ++currentMenuRequestId;
  menuLoading.value = true;
  try {
    const targetId = selectedMenuRestaurantId.value;
    const [cats, dishes] = await Promise.all([
      api.getRestaurantCategories(targetId),
      api.getRestaurantDishes(targetId),
    ]);
    if (reqId !== currentMenuRequestId) return;
    menuCategories.value = cats;
    menuDishes.value = dishes;
    if (masterCategories.value.length === 0) {
      loadMasterCategories();
    }
  } catch (err: any) {
    if (reqId !== currentMenuRequestId) return;
    showError(err.message || 'Không thể nạp dữ liệu thực đơn của quán');
  } finally {
    if (reqId === currentMenuRequestId) {
      menuLoading.value = false;
    }
  }
}

function selectRestaurantForMenu(restId: number) {
  selectedMenuRestaurantId.value = restId;
  currentTab.value = 'menus';
  loadMenuData();
}

// Accounts
async function loadAccounts() {
  accountsLoading.value = true;
  try {
    users.value = await api.getAdminUsers();
  } catch (err: any) {
    showError(err.message || 'Không thể nạp danh sách tài khoản');
  } finally {
    accountsLoading.value = false;
  }
}



onMounted(() => {
  // Nạp các dữ liệu cần thiết cho Tab Dashboard ban đầu và các chỉ số thống kê
  loadStats();
  loadRestaurants();
  loadMasterCategories();
  loadReportStats();
  loadAccounts();
});
</script>

<template>
  <AppLayout
    :current-tab="currentTab"
    :admin="admin"
    :restaurant-count="stats?.total_restaurants ?? restaurants.length"
    :dish-count="stats?.total_dishes"
    :ingredient-count="ingredientCount"
    :user-count="stats?.total_users ?? users.length"
    :weather-count="weatherLabels.length || 15"
    :report-count="reportCount"
    :flagged-report-count="flaggedReportCount"
    :notification-count="notificationCount"
    @update:current-tab="handleTabChange($event as TabKey)"
    @logout="emit('logout')"
  >
    <Transition mode="out-in" name="tab-fade-slide">
      <!-- ============================================== -->
      <!-- TAB 1: TỔNG QUAN (DASHBOARD)                   -->
      <!-- ============================================== -->
      <DashboardOverviewTab
        v-if="currentTab === 'dashboard'"
        :stats="stats"
        :restaurants="restaurants"
        :categories="availableDishCategories"
        :users="users"
        :loading="statsLoading || restaurantsLoading"
        @refresh="handleRefreshDashboard"
        @select-restaurant-menu="selectRestaurantForMenu"
        @switch-tab="handleTabChange($event as TabKey)"
      />

      <!-- ============================================== -->
      <!-- TAB 2: QUẢN LÝ QUÁN ĂN (RESTAURANTS)           -->
      <!-- ============================================== -->
      <RestaurantsTab
        v-else-if="currentTab === 'restaurants'"
        :restaurants="restaurants"
        :loading="restaurantsLoading"
        @select-restaurant-menu="selectRestaurantForMenu"
        @restaurant-created="handleRestaurantCreated"
        @restaurant-updated="handleRestaurantUpdated"
        @restaurant-deleted="handleRestaurantDeleted"
        @refresh="loadRestaurants"
      />

      <!-- ============================================== -->
      <!-- TAB 3: QUẢN LÝ THỰC ĐƠN (MENUS)                -->
      <!-- ============================================== -->
      <MenusTab
        v-else-if="currentTab === 'menus'"
        :restaurants="restaurants"
        :selected-restaurant-id="selectedMenuRestaurantId"
        :categories="menuCategories"
        :master-categories="masterCategories"
        :dishes="menuDishes"
        :loading="menuLoading"
        @select-restaurant="selectRestaurantForMenu"
        @dish-created="handleDishCreated"
        @dish-updated="handleDishUpdated"
        @dish-deleted="handleDishDeleted"
        @retry="loadMenuData"
      />

      <!-- ============================================== -->
      <!-- TAB: QUẢN LÝ NGUYÊN LIỆU (INGREDIENTS)         -->
      <!-- ============================================== -->
      <IngredientsTab
        v-else-if="currentTab === 'ingredients'"
        @ingredient-count-changed="handleIngredientCountChanged"
      />

      <!-- ============================================== -->
      <!-- TAB 4: QUẢN LÝ NGƯỜI DÙNG (USERS)              -->
      <!-- ============================================== -->
      <UsersTab
        v-else-if="currentTab === 'accounts'"
        :users="users"
        :categories="masterCategories"
        :loading="accountsLoading"
        @refresh="loadAccounts"
        @retry="loadAccounts"
      />

      <!-- ============================================== -->
      <!-- TAB 5: QUẢN LÝ LUẬT THỜI TIẾT                  -->
      <!-- ============================================== -->
      <WeatherRulesTab
        v-else-if="currentTab === 'weather_rules'"
        :weathers="weathers"
        :weather-labels="weatherLabels"
        :weather-total-count="weatherTotalCount"
        :global-categories="globalCategories"
        :selected-weather="selectedWeather"
        :weather-category-ids="weatherCategoryIds"
        :weather-linking-map="weatherLinkingMap"
        :loading="weatherRulesLoading"
        @select-weather="selectWeather"
        @toggle-category="handleToggleWeatherCategory"
        @weather-created="handleWeatherCreated"
        @weather-updated="handleWeatherUpdated"
        @weather-deleted="handleWeatherDeleted"
        @category-created="handleGlobalCategoryCreated"
        @category-updated="handleCategoryUpdated"
        @category-deleted="handleCategoryDeleted"
        @refresh="loadWeatherRulesData"
        @retry="loadWeatherRulesData"
      />

      <!-- ============================================== -->
      <!-- TAB 6: KIỂM DUYỆT BÁO CÁO QUÁN ĐÓNG CỬA        -->
      <!-- ============================================== -->
      <RestaurantReportsTab
        v-else-if="currentTab === 'reports'"
        @stats-updated="() => { loadReportStats(); loadRestaurants(); }"
      />

      <!-- ============================================== -->
      <!-- TAB 7: QUẢN LÝ THÔNG BÁO TOÀN HỆ THỐNG         -->
      <!-- ============================================== -->
      <NotificationsTab
        v-else-if="currentTab === 'notifications'"
        @count-changed="(c: number) => notificationCount = c"
      />
    </Transition>

  </AppLayout>
</template>

<style scoped src="../assets/admin-dashboard.css">
</style>
