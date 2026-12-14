<script setup lang="ts">
import { ref, computed, watch, nextTick, onMounted } from 'vue';
import type { Restaurant, Category, Dish, MealType, Ingredient, IngredientGroup } from '../../types';
import { getErrorMessage } from '../../types/errors';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { useDirtyFields } from '../../composables/useDirtyFields';
import { normalizeText, splitCommaList, toNullableText, toNullableNumber } from '../../utils/text';
import PageHeader from '../common/PageHeader.vue';
import Chip from '../common/Chip.vue';
import BaseModal from '../common/BaseModal.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import IngredientInput from '../common/IngredientInput.vue';
import TagInput from '../common/TagInput.vue';
import ImageUploadInput from '../common/ImageUploadInput.vue';
import {
  Plus,
  Search,
  Image as ImageIcon,
  Edit,
  Trash2,
  RefreshCw,
  Clock,
  MapPin,
  UtensilsCrossed,
} from 'lucide-vue-next';

const props = defineProps<{
  restaurants: Restaurant[];
  selectedRestaurantId: number | null;
  categories: Category[];
  masterCategories: Category[];
  dishes: Dish[];
  loading: boolean;
}>();

const emit = defineEmits<{
  (e: 'selectRestaurant', restaurantId: number): void;
  (e: 'dishCreated', dish: Dish): void;
  (e: 'dishUpdated', dish: Dish): void;
  (e: 'dishDeleted', dishId: number): void;
  (e: 'refresh'): void;
}>();

const { showToast } = useToast();

const masterIngredients = ref<Ingredient[]>([]);
const ingredientGroups = ref<IngredientGroup[]>([]);
const contextTags = ref<string[]>([]);
const customTags = ref<string[]>([]);

async function loadMasterIngredients() {
  try {
    const res = await api.getIngredients({ is_active_only: true, limit: 500 });
    masterIngredients.value = res.items || [];
  } catch {
    // ignore
  }
}

async function loadIngredientGroups() {
  try {
    ingredientGroups.value = await api.getIngredientGroups({ is_active_only: true });
  } catch {
    // ignore
  }
}

async function loadDishTags() {
  try {
    const res = await api.getDishTags();
    contextTags.value = res.context_tags || [];
    customTags.value = res.custom_tags || [];
  } catch {
    // ignore
  }
}

onMounted(() => {
  loadMasterIngredients();
  loadIngredientGroups();
  loadDishTags();
});

// Master list search & status filter state (left pane)
const restSearchQuery = ref('');
const restStatusFilter = ref<'all' | 'on' | 'off'>('all');

const filteredRestaurants = computed(() => {
  const q = normalizeText(restSearchQuery.value);
  return props.restaurants.filter((r) => {
    if (restStatusFilter.value === 'on' && !r.is_active) return false;
    if (restStatusFilter.value === 'off' && r.is_active) return false;
    if (!q) return true;
    const textTarget = normalizeText(`${r.name} ${r.address || ''}`);
    return textTarget.includes(q);
  });
});

// Current selected restaurant
const currentRestaurant = computed(() => {
  return (
    props.restaurants.find((r) => r.id === props.selectedRestaurantId) || null
  );
});

// Category & Dish filtering (right pane)
const selectedCategoryId = ref<number | 'all'>('all');
const dishSearchQuery = ref('');

const masterListScrollEl = ref<HTMLElement | null>(null);

// Reset category tab to 'Tất cả' and dish filter to empty when switching restaurant, auto scroll into view
watch(
  () => props.selectedRestaurantId,
  (newId) => {
    selectedCategoryId.value = 'all';
    dishSearchQuery.value = '';
    if (newId) {
      nextTick(() => {
        const activeEl = masterListScrollEl.value?.querySelector('.li.on') as HTMLElement | null;
        if (activeEl) {
          activeEl.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
        }
      });
    }
  },
  { immediate: true }
);

// Failed images tracking for fallback placeholder
const failedImageMap = ref<Record<number, boolean>>({});
function handleImageError(dishId: number) {
  failedImageMap.value[dishId] = true;
}

const failedRestaurantImageMap = ref<Record<number, boolean>>({});
function handleRestaurantImageError(restaurantId: number) {
  failedRestaurantImageMap.value[restaurantId] = true;
}

// Unified available categories list (deduplicated by id)
const availableCategories = computed(() => {
  const map = new Map<number, Category>();
  for (const c of props.masterCategories) {
    map.set(c.id, c);
  }
  for (const c of props.categories) {
    map.set(c.id, c);
  }
  return Array.from(map.values()).sort(
    (a, b) => a.display_order - b.display_order || a.name.localeCompare(b.name)
  );
});

// Filtered dishes
const filteredDishes = computed(() => {
  return props.dishes.filter((d) => {
    // Filter by category
    if (selectedCategoryId.value !== 'all') {
      if (d.category_id !== selectedCategoryId.value) return false;
    }

    // Filter by dish search (name, description, ingredients)
    const q = normalizeText(dishSearchQuery.value);
    if (!q) return true;

    const ingText = (d.ingredients || []).join(' ');
    const tagText = (d.tags || []).join(' ');
    const catName = d.category_name || d.category || '';
    const dishTarget = normalizeText(
      `${d.name} ${d.description || ''} ${catName} ${ingText} ${tagText}`
    );
    return dishTarget.includes(q);
  });
});

const MEAL_TYPE_OPTIONS: { value: MealType; label: string }[] = [
  { value: 'all_day', label: 'Cả ngày' },
  { value: 'breakfast', label: 'Bữa sáng' },
  { value: 'lunch', label: 'Bữa trưa' },
  { value: 'dinner', label: 'Bữa tối' },
  { value: 'snack', label: 'Ăn vặt' },
];

function toggleMealTypeSelection(list: MealType[], value: MealType): MealType[] {
  if (value === 'all_day') return ['all_day'];
  const withoutAllDay = list.filter((m) => m !== 'all_day');
  const next = withoutAllDay.includes(value)
    ? withoutAllDay.filter((m) => m !== value)
    : [...withoutAllDay, value];
  return next.length > 0 ? next : ['all_day'];
}

function getMealTypeLabel(code?: string | null): string {
  if (!code) return 'Cả ngày';
  const c = code.toLowerCase();
  if (c.includes('break') || c.includes('sáng')) return 'Bữa sáng';
  if (c.includes('lunch') || c.includes('trưa')) return 'Bữa trưa';
  if (c.includes('din') || c.includes('tối')) return 'Bữa tối';
  if (c.includes('snack') || c.includes('vặt')) return 'Ăn vặt';
  return 'Cả ngày';
}

function getMealTypesSummary(d: Dish): string {
  const list = d.meal_types && d.meal_types.length > 0 ? d.meal_types : [d.meal_type || 'all_day'];
  return list.map((m) => getMealTypeLabel(m)).join(', ');
}

function getSpicyLabel(level?: number | null): string {
  if (!level || level <= 0) return 'Không cay';
  if (level === 1) return 'Cay nhẹ';
  if (level === 2) return 'Cay vừa';
  return `Cay cấp ${level}`;
}

// ====================================================
// MODAL: THÊM MÓN ĂN
// ====================================================
const showCreateDishModal = ref(false);
const newDishName = ref('');
const newDishPrice = ref(35000);
const newDishDesc = ref('');
const newDishCategoryId = ref<number | null>(null);
const newDishMealTypes = ref<MealType[]>(['all_day']);
const newDishIngredients = ref('');
const newDishTags = ref('');
const newDishCalories = ref<number | null>(null);
const newDishSpicyLevel = ref(0);
const newDishImageUrl = ref('');
const newDishIsAvailable = ref(true);
const newDishBestSeller = ref(false);
const newDishSaving = ref(false);
const createDishError = ref<string | null>(null);

const bestSellerCount = computed(() =>
  props.dishes.filter((d) => Boolean(d.best_seller)).length
);

const createDishSnapshot = ref('');

function currentCreateDishState(): string {
  return JSON.stringify([
    newDishName.value,
    newDishPrice.value,
    newDishDesc.value,
    newDishCategoryId.value,
    newDishMealTypes.value,
    newDishIngredients.value,
    newDishTags.value,
    newDishCalories.value,
    newDishSpicyLevel.value,
    newDishImageUrl.value,
    newDishIsAvailable.value,
    newDishBestSeller.value,
  ]);
}

const isCreateDishDirty = computed(
  () => showCreateDishModal.value && currentCreateDishState() !== createDishSnapshot.value
);

function openCreateDish() {
  if (!props.selectedRestaurantId) {
    showToast('Vui lòng chọn một quán ăn trước');
    return;
  }
  newDishName.value = '';
  newDishPrice.value = 35000;
  newDishDesc.value = '';
  newDishCategoryId.value =
    selectedCategoryId.value !== 'all'
      ? selectedCategoryId.value
      : availableCategories.value.length > 0
      ? availableCategories.value[0].id
      : null;
  newDishMealTypes.value = ['all_day'];
  newDishIngredients.value = '';
  newDishTags.value = '';
  newDishCalories.value = null;
  newDishSpicyLevel.value = 0;
  newDishImageUrl.value = '';
  newDishIsAvailable.value = true;
  newDishBestSeller.value = false;
  createDishError.value = null;
  createDishSnapshot.value = currentCreateDishState();
  loadMasterIngredients();
  loadIngredientGroups();
  showCreateDishModal.value = true;
}

async function handleCreateDishSubmit() {
  if (!props.selectedRestaurantId) return;
  createDishError.value = null;
  if (!newDishName.value.trim()) {
    const msg = 'Tên món ăn không được để trống';
    createDishError.value = msg;
    showToast(msg);
    return;
  }
  const priceRaw = String(newDishPrice.value ?? '').trim();
  const priceNum = Number(priceRaw);
  if (!priceRaw || !Number.isFinite(priceNum) || priceNum < 0) {
    const msg = 'Đơn giá không hợp lệ (phải là số >= 0)';
    createDishError.value = msg;
    showToast(msg);
    return;
  }

  const calNum = newDishCalories.value != null && String(newDishCalories.value).trim() !== ''
    ? Number(newDishCalories.value)
    : undefined;
  if (calNum !== undefined && (!Number.isFinite(calNum) || calNum < 0 || calNum > 20000)) {
    const msg = 'Lượng calo phải là số từ 0 đến 20,000 kcal';
    createDishError.value = msg;
    showToast(msg);
    return;
  }

  newDishSaving.value = true;
  try {
    const ingList = splitCommaList(newDishIngredients.value);
    const tagsList = splitCommaList(newDishTags.value);
    const calories = calNum !== undefined && Number.isFinite(calNum) && calNum >= 0 ? calNum : undefined;

    const created = await api.createDish(props.selectedRestaurantId, {
      name: newDishName.value.trim(),
      price: priceNum,
      description: newDishDesc.value.trim() || undefined,
      category_id: newDishCategoryId.value ? Number(newDishCategoryId.value) : undefined,
      meal_types: [...newDishMealTypes.value],
      ingredients: ingList,
      tags: tagsList,
      calories,
      spicy_level: Number(newDishSpicyLevel.value),
      image_url: newDishImageUrl.value.trim() || undefined,
      is_available: newDishIsAvailable.value,
      best_seller: newDishBestSeller.value,
    });

    emit('dishCreated', created);
    loadDishTags();
    showToast(`Đã thêm món "${created.name}" thành công!`);
    showCreateDishModal.value = false;
  } catch (err: unknown) {
    const msg = getErrorMessage(err, 'Không thể tạo món ăn');
    createDishError.value = msg;
    showToast(msg);
  } finally {
    newDishSaving.value = false;
  }
}

// ====================================================
// MODAL: SỬA MÓN ĂN
// ====================================================
const showEditDishModal = ref(false);
const editingDish = ref<Dish | null>(null);
const editDishName = ref('');
const editDishPrice = ref(0);
const editDishDesc = ref('');
const editDishCategoryId = ref<number | null>(null);
const editDishMealTypes = ref<MealType[]>(['all_day']);
const editDishIngredients = ref('');
const editDishTags = ref('');
const editDishCalories = ref<number | null>(null);
const editDishSpicyLevel = ref(0);
const editDishImageUrl = ref('');
const editDishIsAvailable = ref(true);
const editDishBestSeller = ref(false);
const editDishSaving = ref(false);
const editDishError = ref<string | null>(null);

const editDishSnapshot = ref('');

const {
  capture: captureEditDishDirty,
  dirtyMap: editDishDirtyMap,
  changedLabels: editDishChangedLabels,
} = useDirtyFields(
  () => ({
    name: { label: 'Tên món', value: editDishName.value },
    price: { label: 'Đơn giá', value: Number(editDishPrice.value) },
    categoryId: { label: 'Nhóm món', value: editDishCategoryId.value },
    mealTypes: { label: 'Bữa ăn', value: editDishMealTypes.value },
    calories: { label: 'Calo', value: editDishCalories.value },
    spicyLevel: { label: 'Độ cay', value: editDishSpicyLevel.value },
    isAvailable: { label: 'Tình trạng', value: editDishIsAvailable.value },
    bestSeller: { label: 'Bán chạy', value: editDishBestSeller.value },
    imageUrl: { label: 'Ảnh món', value: editDishImageUrl.value },
    ingredients: { label: 'Nguyên liệu', value: editDishIngredients.value },
    tags: { label: 'Thẻ đặc tính', value: editDishTags.value },
    desc: { label: 'Mô tả món', value: editDishDesc.value },
  }),
  () => showEditDishModal.value,
);

function currentEditDishState(): string {
  return JSON.stringify([
    editDishName.value,
    editDishPrice.value,
    editDishDesc.value,
    editDishCategoryId.value,
    editDishMealTypes.value,
    editDishIngredients.value,
    editDishTags.value,
    editDishCalories.value,
    editDishSpicyLevel.value,
    editDishImageUrl.value,
    editDishIsAvailable.value,
    editDishBestSeller.value,
  ]);
}

const isEditDishDirty = computed(
  () => showEditDishModal.value && currentEditDishState() !== editDishSnapshot.value
);

function openEditDish(d: Dish) {
  editingDish.value = d;
  editDishName.value = d.name;
  editDishPrice.value = d.price;
  editDishDesc.value = d.description || '';
  editDishCategoryId.value = d.category_id != null ? Number(d.category_id) : null;
  editDishMealTypes.value =
    d.meal_types && d.meal_types.length > 0
      ? [...(d.meal_types as MealType[])]
      : [((d.meal_type || 'all_day') as MealType)];
  editDishIngredients.value = (d.ingredients || []).join(', ');
  editDishTags.value = (d.tags || []).join(', ');
  editDishCalories.value = d.calories ?? null;
  editDishSpicyLevel.value = d.spicy_level ?? 0;
  editDishImageUrl.value = d.image_url || '';
  editDishIsAvailable.value = d.is_available ?? true;
  editDishBestSeller.value = Boolean(d.best_seller);
  editDishError.value = null;
  editDishSnapshot.value = currentEditDishState();
  captureEditDishDirty();
  loadMasterIngredients();
  loadIngredientGroups();
  showEditDishModal.value = true;
}

async function handleEditDishSubmit() {
  if (!editingDish.value) return;
  editDishError.value = null;
  if (!editDishName.value.trim()) {
    const msg = 'Tên món ăn không được để trống';
    editDishError.value = msg;
    showToast(msg);
    return;
  }
  const priceRaw = String(editDishPrice.value ?? '').trim();
  const priceNum = Number(priceRaw);
  if (!priceRaw || !Number.isFinite(priceNum) || priceNum < 0) {
    const msg = 'Đơn giá không hợp lệ (phải là số >= 0)';
    editDishError.value = msg;
    showToast(msg);
    return;
  }

  const calRawStr = editDishCalories.value != null ? String(editDishCalories.value).trim() : '';
  const calories = toNullableNumber(editDishCalories.value);
  if (calRawStr !== '' && (calories === null || calories < 0 || calories > 20000)) {
    const msg = 'Lượng calo phải là số từ 0 đến 20,000 kcal';
    editDishError.value = msg;
    showToast(msg);
    return;
  }

  editDishSaving.value = true;
  try {
    const ingList = splitCommaList(editDishIngredients.value);
    const tagsList = splitCommaList(editDishTags.value);

    const updated = await api.updateDish(editingDish.value.id, {
      name: editDishName.value.trim(),
      price: priceNum,
      description: toNullableText(editDishDesc.value),
      category_id: editDishCategoryId.value ? Number(editDishCategoryId.value) : null,
      meal_types: [...editDishMealTypes.value],
      ingredients: ingList,
      tags: tagsList,
      calories,
      spicy_level: Number(editDishSpicyLevel.value),
      image_url: toNullableText(editDishImageUrl.value),
      is_available: editDishIsAvailable.value,
      best_seller: editDishBestSeller.value,
    });

    emit('dishUpdated', updated);
    loadDishTags();
    showToast(`Đã lưu thay đổi cho món "${updated.name}"!`);
    showEditDishModal.value = false;
  } catch (err: unknown) {
    const msg = getErrorMessage(err, 'Không thể cập nhật món ăn');
    editDishError.value = msg;
    showToast(msg);
  } finally {
    editDishSaving.value = false;
  }
}

// ====================================================
// CONFIRM: XÓA MÓN ĂN
// ====================================================
const showDeleteDishConfirm = ref(false);
const deletingDish = ref<Dish | null>(null);
const deleteDishLoading = ref(false);

function confirmDeleteDish(d: Dish) {
  deletingDish.value = d;
  showDeleteDishConfirm.value = true;
}

async function handleDeleteDishSubmit() {
  if (!deletingDish.value) return;
  deleteDishLoading.value = true;
  const target = deletingDish.value;
  try {
    await api.deleteDish(target.id);
    emit('dishDeleted', target.id);
    showToast(`Đã xóa món "${target.name}" khỏi thực đơn.`);
    showDeleteDishConfirm.value = false;
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể xóa món ăn'));
  } finally {
    deleteDishLoading.value = false;
  }
}


</script>

<template>
  <div class="menus-tab">
    <PageHeader
      title="Thực đơn &amp; Món ăn"
      subtitle="Quản lý thực đơn theo từng quán ăn"
    >
      <template #actions>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="loading"
          @click="emit('refresh')"
        >
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading }" />
          <span>Làm mới</span>
        </button>
        <button
          type="button"
          class="btn btn-primary"
          :disabled="!selectedRestaurantId"
          aria-label="Thêm món ăn mới"
          @click="openCreateDish"
        >
          <Plus class="btn-icon" />
          <span>Thêm món</span>
        </button>
      </template>
    </PageHeader>

    <!-- Master-Detail 2 Column Split Layout -->
    <div class="split">
      <!-- Cột Trái (270px): Danh sách quán -->
      <div class="card master-pane">
        <label class="srch master-srch" aria-label="Tìm quán ăn">
          <Search class="srch-icon" />
          <input
            v-model="restSearchQuery"
            type="text"
            placeholder="Tìm quán (không dấu)..."
          />
        </label>

        <select
          v-model="restStatusFilter"
          class="master-status-filter"
          aria-label="Lọc trạng thái quán"
        >
          <option value="all">Tất cả trạng thái ({{ props.restaurants.length }})</option>
          <option value="on">Đang hoạt động</option>
          <option value="off">Tạm dừng</option>
        </select>

        <div ref="masterListScrollEl" class="master-list-scroll">
          <button
            v-for="r in filteredRestaurants"
            :key="r.id"
            type="button"
            class="li"
            :class="{ on: r.id === selectedRestaurantId }"
            @click="emit('selectRestaurant', r.id)"
          >
            <div class="master-avatar-wrap">
              <img
                v-if="r.image_url && !failedRestaurantImageMap[r.id]"
                :src="r.image_url"
                :alt="r.name"
                class="master-avatar"
                loading="lazy"
                @error="handleRestaurantImageError(r.id)"
              />
              <div v-else class="sq master-avatar-fallback">{{ r.name.charAt(0).toUpperCase() }}</div>
            </div>
            <div class="master-li-info">
              <b>{{ r.name }}</b>
              <small>{{ r.address || 'Chưa cập nhật địa chỉ' }}</small>
              <div class="item-footer">
                <span class="status-indicator" :class="r.is_active ? 'active' : 'inactive'">
                  {{ r.is_active ? 'Hoạt động' : 'Tạm dừng' }}
                </span>
                <span v-if="r.dish_count !== undefined" class="item-dishes">
                  · {{ r.dish_count }} món
                </span>
                <span v-if="r.rating != null && Number.isFinite(Number(r.rating))" class="item-rating">★ {{ Number(r.rating).toFixed(1) }}</span>
              </div>
            </div>
          </button>

          <div v-if="filteredRestaurants.length === 0" class="master-empty">
            Không tìm thấy quán phù hợp
          </div>
        </div>
      </div>

      <!-- Cột Phải: Thực đơn món của quán đang chọn -->
      <div class="card detail-pane">
        <Transition name="fade" mode="out-in">
        <div v-if="!currentRestaurant" key="menu-empty" class="empty-detail-guide">
          <UtensilsCrossed class="guide-icon" />
          <h4>Chưa chọn cơ sở quán ăn</h4>
          <p>Vui lòng chọn một quán ăn ở cột bên trái để quản lý danh sách món và thực đơn.</p>
        </div>

        <div v-else :key="currentRestaurant.id" class="detail-container">
          <!-- Header quán đang chọn -->
          <div class="pad detail-header">
            <div class="detail-titles">
              <h3>{{ currentRestaurant.name }}</h3>
              <p class="meta-item" style="margin: 6px 0 4px;">
                <MapPin class="inline-icon" />
                {{ currentRestaurant.address || 'Chưa cập nhật địa chỉ' }}
              </p>
              <div class="meta-row">
                <span v-if="currentRestaurant.open_time && currentRestaurant.close_time" class="meta-item">
                  <Clock class="inline-icon" />
                  <b>{{ currentRestaurant.open_time }} – {{ currentRestaurant.close_time }}</b>
                </span>
                <span class="meta-item">
                  <b>{{ dishes.length }}</b> món · <b>{{ categories.length }}</b> nhóm
                </span>
              </div>
            </div>
          </div>

          <!-- Thanh Tìm món -->
          <div class="menu-filter-bar">
            <label class="srch dish-srch" aria-label="Tìm món ăn">
              <Search class="srch-icon" />
              <input
                v-model="dishSearchQuery"
                type="text"
                placeholder="Tìm món theo tên, nguyên liệu, thể loại..."
              />
            </label>
          </div>

          <!-- Loading Skeleton -->
          <div v-if="loading" class="dishes-skeleton-grid">
            <div v-for="i in 6" :key="i" class="skeleton-dish-card">
              <div class="skeleton-img"></div>
              <div class="skeleton-body">
                <div class="skeleton-line title"></div>
                <div class="skeleton-line desc"></div>
                <div class="skeleton-line chips"></div>
              </div>
            </div>
          </div>

          <!-- Empty State: Quán chưa có món nào -->
          <div v-else-if="dishes.length === 0" class="empty-detail-guide">
            <UtensilsCrossed class="guide-icon" />
            <h4>Quán chưa có món nào</h4>
            <p>Bắt đầu xây dựng thực đơn bằng cách thêm món ăn hoặc tạo nhóm món mới.</p>
            <button type="button" class="btn btn-primary" @click="openCreateDish">
              <Plus class="btn-icon" /> Thêm món đầu tiên
            </button>
          </div>

          <!-- Empty State: Lọc không khớp món -->
          <div v-else-if="filteredDishes.length === 0" class="empty-detail-guide">
            <h4>Không có món ăn nào khớp bộ lọc</h4>
            <p>Thử đổi từ khóa tìm kiếm hoặc chọn nhóm món khác.</p>
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              @click="dishSearchQuery = ''; selectedCategoryId = 'all'"
            >
              Đặt lại bộ lọc
            </button>
          </div>

          <!-- Lưới card món ăn -->
          <div v-else class="dishes-grid">
            <div
              v-for="d in filteredDishes"
              :key="d.id"
              class="dish-card"
              :class="{ unavailable: !d.is_available }"
            >
              <!-- Khung ảnh phía trên -->
              <div class="dish-photo-frame">
                <img
                  v-if="d.image_url && !failedImageMap[d.id]"
                  :src="d.image_url"
                  :alt="d.name"
                  class="dish-photo-img"
                  loading="lazy"
                  @error="handleImageError(d.id)"
                />
                <ImageIcon v-else class="dish-photo-placeholder" />

                <!-- Chip bán chạy -->
                <span v-if="d.best_seller" class="bestseller-badge">
                  Bán chạy
                </span>

                <!-- Chip hết món -->
                <span v-if="!d.is_available" class="stock-badge">
                  Hết món
                </span>
              </div>

              <!-- Nội dung món -->
              <div class="dish-card-body">
                <h4 class="dish-title">{{ d.name }}</h4>
                <p class="dish-desc">
                  {{ d.description || 'Đặc sản chuẩn vị được chế biến tươi mỗi ngày tại cơ sở.' }}
                </p>

                <!-- 1 hàng chip: Nhóm bữa, kcal, độ cay -->
                <div class="dish-chips-row">
                  <Chip>
                    {{ getMealTypesSummary(d) }}
                  </Chip>
                  <Chip v-if="d.calories">
                    {{ d.calories }} kcal
                  </Chip>
                  <Chip :variant="d.spicy_level && d.spicy_level > 0 ? 'warn' : 'default'">
                    {{ getSpicyLabel(d.spicy_level) }}
                  </Chip>
                </div>

                <!-- Footer thẻ: Đơn giá & Thao tác -->
                <div class="dish-card-footer">
                  <span class="dish-price">
                    {{ d.price.toLocaleString('vi-VN') }} đ
                  </span>

                  <div class="dish-actions">
                    <button
                      type="button"
                      class="dish-action-btn"
                      aria-label="Sửa món ăn"
                      @click="openEditDish(d)"
                    >
                      <Edit class="dish-action-icon" />
                    </button>
                    <button
                      type="button"
                      class="dish-action-btn danger-btn"
                      aria-label="Xóa món ăn"
                      @click="confirmDeleteDish(d)"
                    >
                      <Trash2 class="dish-action-icon" />
                    </button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
        </Transition>
      </div>
    </div>

    <!-- BaseModal: Thêm món ăn mới -->
    <BaseModal
      v-model="showCreateDishModal"
      title="Thêm món ăn mới"
      subtitle="Bổ sung món vào thực đơn của quán"
      max-width="540px"
      :prevent-close="newDishSaving"
      :dirty="isCreateDishDirty"
    >
      <form id="createDishForm" novalidate @submit.prevent="handleCreateDishSubmit">
        <div v-if="createDishError" class="alert alert-error" role="alert">
          {{ createDishError }}
        </div>
        <div class="form-group">
          <label class="form-label">Tên món ăn *</label>
          <input
            v-model="newDishName"
            type="text"
            class="form-input"
            placeholder="Ví dụ: Bún chả nướng than hoa"
            required
          />
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Đơn giá (VNĐ) *</label>
            <input
              v-model.number="newDishPrice"
              type="number"
              min="0"
              step="1000"
              class="form-input"
              required
            />
          </div>
          <div class="form-group">
            <label class="form-label">Nhóm món</label>
            <select v-model="newDishCategoryId" class="form-input">
              <option :value="null">-- Chưa phân loại --</option>
              <option
                v-for="c in availableCategories"
                :key="c.id"
                :value="c.id"
              >
                {{ c.name }}
              </option>
            </select>
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Bữa ăn phục vụ</label>
            <div class="meal-pill-group">
              <button
                v-for="opt in MEAL_TYPE_OPTIONS"
                :key="opt.value"
                type="button"
                class="meal-pill"
                :class="{ active: newDishMealTypes.includes(opt.value) }"
                @click="newDishMealTypes = toggleMealTypeSelection(newDishMealTypes, opt.value)"
              >
                {{ opt.label }}
              </button>
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">Lượng Calo (kcal)</label>
            <input
              v-model.number="newDishCalories"
              type="number"
              min="0"
              class="form-input"
              placeholder="Ví dụ: 350"
            />
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Mức độ cay</label>
            <select v-model.number="newDishSpicyLevel" class="form-input">
              <option :value="0">Không cay</option>
              <option :value="1">Cay nhẹ</option>
              <option :value="2">Cay vừa</option>
              <option :value="3">Cay nhiều</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">Tình trạng phục vụ</label>
            <select v-model="newDishIsAvailable" class="form-input">
              <option :value="true">Còn hàng (Sẵn sàng)</option>
              <option :value="false">Hết món (Tạm hết)</option>
            </select>
          </div>
        </div>

        <div class="form-group">
          <label class="best-seller-check">
            <input v-model="newDishBestSeller" type="checkbox" />
            <span>Đánh dấu món <strong>Bán chạy (Best Seller)</strong> của quán</span>
          </label>
          <p v-if="newDishBestSeller && bestSellerCount >= 1" class="best-seller-hint">
            Quán hiện đã có {{ bestSellerCount }} món Best Seller (nên giữ khoảng 1 món nổi bật nhất).
          </p>
        </div>

        <div class="form-group">
          <ImageUploadInput
            v-model="newDishImageUrl"
            label="Đường dẫn ảnh món (Image URL)"
            placeholder="https://... hoặc tải ảnh từ thiết bị"
            :disabled="newDishSaving"
          />
        </div>

        <div class="form-group">
          <label class="form-label">Nguyên liệu &amp; Gia vị</label>
          <IngredientInput
            v-model="newDishIngredients"
            :dish-name="newDishName"
            :available-ingredients="masterIngredients"
            :ingredient-groups="ingredientGroups"
            placeholder="Tìm trong danh mục hoặc gõ tên mới rồi nhấn Enter..."
          />
        </div>

        <div class="form-group">
          <label class="form-label">Thẻ đặc tính (Tags)</label>
          <TagInput
            v-model="newDishTags"
            :context-tags="contextTags"
            :custom-tags="customTags"
            placeholder="Thêm thẻ đặc tính..."
          />
        </div>

        <div class="form-group">
          <label class="form-label">Mô tả món ăn</label>
          <textarea
            v-model="newDishDesc"
            class="form-input"
            rows="2"
            placeholder="Hương vị, định lượng, ghi chú..."
          ></textarea>
        </div>
      </form>

      <template #footer="{ close }">
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="newDishSaving"
          @click="close"
        >
          Hủy
        </button>
        <button
          type="submit"
          form="createDishForm"
          class="btn btn-primary"
          :disabled="newDishSaving"
        >
          {{ newDishSaving ? 'Đang tạo...' : 'Tạo món ăn' }}
        </button>
      </template>
    </BaseModal>

    <!-- BaseModal: Sửa món ăn -->
    <BaseModal
      v-model="showEditDishModal"
      :title="`Sửa món: ${editingDish?.name || ''}`"
      subtitle="Cập nhật thông tin chi tiết và nguyên liệu món ăn"
      max-width="540px"
      :prevent-close="editDishSaving"
      :dirty="isEditDishDirty"
    >
      <form id="editDishForm" novalidate @submit.prevent="handleEditDishSubmit">
        <div v-if="editDishError" class="alert alert-error" role="alert">
          {{ editDishError }}
        </div>
        <div class="form-group">
          <label class="form-label">Tên món ăn *</label>
          <input
            v-model="editDishName"
            type="text"
            class="form-input"
            :class="{ 'is-dirty-input': editDishDirtyMap.name }"
            required
          />
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Đơn giá (VNĐ) *</label>
            <input
              v-model.number="editDishPrice"
              type="number"
              min="0"
              step="1000"
              class="form-input"
              :class="{ 'is-dirty-input': editDishDirtyMap.price }"
              required
            />
          </div>
          <div class="form-group">
            <label class="form-label">Nhóm món</label>
            <select v-model="editDishCategoryId" class="form-input" :class="{ 'is-dirty-input': editDishDirtyMap.categoryId }">
              <option :value="null">-- Chưa phân loại --</option>
              <option
                v-for="c in availableCategories"
                :key="c.id"
                :value="c.id"
              >
                {{ c.name }}
              </option>
            </select>
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Bữa ăn phục vụ</label>
            <div class="meal-pill-group">
              <button
                v-for="opt in MEAL_TYPE_OPTIONS"
                :key="opt.value"
                type="button"
                class="meal-pill"
                :class="{ active: editDishMealTypes.includes(opt.value) }"
                @click="editDishMealTypes = toggleMealTypeSelection(editDishMealTypes, opt.value)"
              >
                {{ opt.label }}
              </button>
            </div>
          </div>
          <div class="form-group">
            <label class="form-label">Lượng Calo (kcal)</label>
            <input
              v-model.number="editDishCalories"
              type="number"
              min="0"
              class="form-input"
              :class="{ 'is-dirty-input': editDishDirtyMap.calories }"
            />
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Mức độ cay</label>
            <select v-model.number="editDishSpicyLevel" class="form-input" :class="{ 'is-dirty-input': editDishDirtyMap.spicyLevel }">
              <option :value="0">Không cay</option>
              <option :value="1">Cay nhẹ</option>
              <option :value="2">Cay vừa</option>
              <option :value="3">Cay nhiều</option>
            </select>
          </div>
          <div class="form-group">
            <label class="form-label">Tình trạng phục vụ</label>
            <select v-model="editDishIsAvailable" class="form-input" :class="{ 'is-dirty-input': editDishDirtyMap.isAvailable }">
              <option :value="true">Còn hàng (Sẵn sàng)</option>
              <option :value="false">Hết món (Tạm hết)</option>
            </select>
          </div>
        </div>

        <div class="form-group">
          <label class="best-seller-check">
            <input v-model="editDishBestSeller" type="checkbox" />
            <span>Đánh dấu món <strong>Bán chạy (Best Seller)</strong> của quán</span>
          </label>
          <p
            v-if="editDishBestSeller && bestSellerCount - (editingDish?.best_seller ? 1 : 0) >= 1"
            class="best-seller-hint"
          >
            Quán hiện đã có món Best Seller khác (nên giữ khoảng 1 món nổi bật nhất).
          </p>
        </div>

        <div class="form-group">
          <ImageUploadInput
            v-model="editDishImageUrl"
            label="Đường dẫn ảnh món (Image URL)"
            placeholder="https://... hoặc tải ảnh từ thiết bị"
            :disabled="editDishSaving"
          />
        </div>

        <!-- Tag nguyên liệu hiển thị đầy đủ trong modal sửa -->
        <div class="form-group">
          <label class="form-label">Nguyên liệu &amp; Gia vị</label>
          <IngredientInput
            v-model="editDishIngredients"
            :dish-name="editDishName"
            :available-ingredients="masterIngredients"
            :ingredient-groups="ingredientGroups"
            placeholder="Tìm trong danh mục hoặc gõ tên mới rồi nhấn Enter..."
          />
        </div>

        <div class="form-group">
          <label class="form-label">Thẻ đặc tính (Tags)</label>
          <TagInput
            v-model="editDishTags"
            :context-tags="contextTags"
            :custom-tags="customTags"
            placeholder="Thêm thẻ đặc tính..."
          />
        </div>

        <div class="form-group">
          <label class="form-label">Mô tả món ăn</label>
          <textarea
            v-model="editDishDesc"
            class="form-input"
            :class="{ 'is-dirty-input': editDishDirtyMap.desc }"
            rows="2"
          ></textarea>
        </div>

        <div v-if="editDishChangedLabels.length > 0" class="dirty-summary-bar">
          <b>Chưa lưu ({{ editDishChangedLabels.length }}):</b> {{ editDishChangedLabels.join(', ') }}
        </div>
      </form>

      <template #footer="{ close }">
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="editDishSaving"
          @click="close"
        >
          Hủy
        </button>
        <button
          type="submit"
          form="editDishForm"
          class="btn btn-primary"
          :disabled="editDishSaving"
        >
          {{ editDishSaving ? 'Đang lưu...' : 'Lưu thay đổi' }}
        </button>
      </template>
    </BaseModal>

    <!-- ConfirmDialog: Xóa món ăn -->
    <ConfirmDialog
      v-model="showDeleteDishConfirm"
      title="Xác nhận xóa món ăn"
      :message="`Bạn có chắc chắn muốn xóa món '${deletingDish?.name}' khỏi thực đơn của quán?`"
      confirm-text="Xóa món"
      cancel-text="Hủy"
      :danger="true"
      :loading="deleteDishLoading"
      @confirm="handleDeleteDishSubmit"
    />


  </div>
</template>

<style scoped>
.menus-tab {
  display: flex;
  flex-direction: column;
  gap: 14px;
  height: calc(100vh - 38px);
}

.menus-tab :deep(.hd) {
  margin-bottom: 0;
  flex-shrink: 0;
}

.btn-icon {
  width: 15px;
  height: 15px;
}

.srch-icon {
  width: 15px;
  height: 15px;
  color: var(--mut);
  flex: none;
}

/* Master-detail split */
.split {
  display: grid;
  grid-template-columns: 270px 1fr;
  gap: 14px;
  flex: 1;
  min-height: 0;
  align-items: stretch;
}

/* Master pane (left) */
.master-pane {
  display: flex;
  flex-direction: column;
  padding: 10px;
  gap: 8px;
  height: 100%;
  min-height: 0;
}

.master-srch {
  max-width: 100%;
  width: 100%;
  flex: none;
}

.master-list-scroll {
  display: flex;
  flex-direction: column;
  gap: 3px;
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding-right: 2px;
}

.li {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: none;
  text-align: left;
  transition: all 0.15s ease;
  cursor: pointer;
  width: 100%;
}

.li:hover {
  background: var(--bg);
}

.li.on {
  background: var(--pri-s);
  color: var(--pri);
  font-weight: 600;
  border-color: color-mix(in srgb, var(--pri) 25%, transparent);
}

.master-li-info {
  min-width: 0;
  flex: 1;
}

.master-avatar-wrap {
  width: 38px;
  height: 38px;
  border-radius: 8px;
  overflow: hidden;
  flex: none;
  border: 1px solid var(--line);
  background: var(--pri-s);
  display: flex;
  align-items: center;
  justify-content: center;
}

.master-avatar {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.master-avatar-fallback {
  width: 100%;
  height: 100%;
  border-radius: 0;
}

.master-li-info b {
  display: block;
  font-size: 13.5px;
  line-height: 1.3;
  color: var(--ink);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.master-li-info small {
  color: var(--mut);
  font-size: 11.5px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  display: block;
  margin-top: 2px;
}

.li.on .master-li-info small {
  color: var(--pri);
  opacity: 0.85;
}

.master-empty {
  padding: 24px 12px;
  text-align: center;
  color: var(--mut);
  font-size: 13px;
}

/* Detail pane (right) */
.detail-pane {
  min-width: 0;
  min-height: 0;
  height: 100%;
  display: flex;
  flex-direction: column;
  overflow-y: auto;
}

.empty-detail-guide {
  padding: 56px 20px;
  text-align: center;
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  color: var(--mut);
}

.guide-icon {
  width: 44px;
  height: 44px;
  color: var(--pri);
  opacity: 0.6;
  margin-bottom: 4px;
}

.empty-detail-guide h4 {
  margin: 0;
  color: var(--ink);
  font-size: 16px;
}

.empty-detail-guide p {
  margin: 0;
  font-size: 13.5px;
  max-width: 420px;
}

.detail-header {
  border-bottom: 1px solid var(--line);
  padding-bottom: 14px;
}

.detail-titles h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
  color: var(--ink);
}

.meta-row {
  display: flex;
  gap: 14px;
  flex-wrap: wrap;
  align-items: center;
  margin-top: 6px;
  font-size: 12.5px;
  color: var(--mut);
}

.meta-item {
  display: flex;
  align-items: center;
  gap: 4px;
}

.inline-icon {
  width: 13px;
  height: 13px;
  flex: none;
}

/* Filter bar */
.menu-filter-bar {
  display: flex;
  align-items: center;
  padding: 10px 16px;
  border-bottom: 1px solid var(--line);
  background: color-mix(in srgb, var(--bg) 60%, transparent);
}

.dish-srch {
  width: 100%;
  max-width: 380px;
}

/* Error state */
.error-detail-state {
  padding: 32px 16px;
  text-align: center;
  color: var(--bad);
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
}

/* Dishes grid */
.dishes-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 14px;
  padding: 16px;
}

.dish-card {
  border: 1px solid var(--line);
  border-radius: 12px;
  overflow: hidden;
  background: var(--card);
  display: flex;
  flex-direction: column;
  transition: all 0.15s ease;
}

.dish-card:hover {
  border-color: var(--pri);
  box-shadow: var(--sh);
}

.dish-card.unavailable .dish-photo-frame,
.dish-card.unavailable .dish-title,
.dish-card.unavailable .dish-desc,
.dish-card.unavailable .dish-chips-row {
  opacity: 0.6;
}

.dish-photo-frame {
  height: 140px;
  background: var(--bg);
  display: grid;
  place-items: center;
  color: var(--mut);
  position: relative;
  overflow: hidden;
}

.dish-photo-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.dish-photo-placeholder {
  width: 36px;
  height: 36px;
  opacity: 0.4;
}

.bestseller-badge {
  position: absolute;
  top: 8px;
  left: 8px;
  background: #c88a2e;
  color: #fff;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 99px;
  font-weight: 700;
}

.best-seller-check {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: var(--ink);
  cursor: pointer;
}

.best-seller-hint {
  margin: 4px 0 0;
  font-size: 12px;
  color: #b45309;
}

.stock-badge {
  position: absolute;
  top: 8px;
  right: 8px;
  background: rgba(20, 32, 30, 0.85);
  color: #fff;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 99px;
  font-weight: 600;
}

.dish-card-body {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex: 1;
}

.dish-title {
  margin: 0;
  font-size: 14px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.3;
}

.dish-desc {
  margin: 0;
  color: var(--mut);
  font-size: 12px;
  line-height: 1.4;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.dish-chips-row {
  display: flex;
  gap: 4px;
  flex-wrap: wrap;
  margin-top: 2px;
}

.dish-card-footer {
  margin-top: auto;
  padding-top: 8px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  border-top: 1px solid var(--line);
}

.dish-price {
  font-size: 15px;
  font-weight: 700;
  color: var(--pri);
  font-variant-numeric: tabular-nums;
}

.dish-actions {
  display: flex;
  gap: 5px;
}

.dish-action-btn {
  border: 1px solid var(--line);
  background: var(--card);
  border-radius: 6px;
  padding: 5px;
  color: var(--mut);
  display: grid;
  place-items: center;
  transition: all 0.15s ease;
}

.dish-action-btn:hover {
  background: var(--bg);
  color: var(--ink);
  border-color: var(--pri);
}

.dish-action-btn.danger-btn {
  color: var(--bad);
}

.dish-action-btn.danger-btn:hover {
  background: var(--bad-s);
  border-color: var(--bad);
}

.dish-action-icon {
  width: 14px;
  height: 14px;
}

/* Skeleton Loading */
.dishes-skeleton-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(250px, 1fr));
  gap: 14px;
  padding: 16px;
}

.skeleton-dish-card {
  border: 1px solid var(--line);
  border-radius: 12px;
  overflow: hidden;
  background: var(--card);
}

.skeleton-img {
  height: 140px;
  background: var(--bg);
  animation: pulse 1.2s infinite ease-in-out;
}

.skeleton-body {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.skeleton-line {
  background: var(--bg);
  border-radius: 4px;
  height: 12px;
  animation: pulse 1.2s infinite ease-in-out;
}

.skeleton-line.title {
  width: 70%;
  height: 16px;
}

.skeleton-line.desc {
  width: 90%;
}

.skeleton-line.chips {
  width: 50%;
}

@keyframes pulse {
  0%, 100% {
    opacity: 0.6;
  }
  50% {
    opacity: 0.3;
  }
}

@media (prefers-reduced-motion: reduce) {
  .skeleton-img,
  .skeleton-line {
    animation: none;
    opacity: 0.4;
  }
}

/* Form layout */
.form-row {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

@media (max-width: 860px) {
  .menus-tab {
    height: auto;
  }
  .split {
    grid-template-columns: 1fr;
  }
  .master-pane,
  .detail-pane {
    height: auto;
    overflow: visible;
  }
  .master-list-scroll {
    max-height: 240px;
  }
  .menu-filter-bar {
    flex-direction: column;
    align-items: stretch;
  }
  .dish-srch {
    max-width: 100%;
  }
}
.master-status-filter {
  width: 100%;
  flex: 0 0 auto;
  padding: 7px 10px;
  border-radius: 8px;
  border: 1px solid var(--border-color, #e2e8f0);
  background: var(--bg-surface, #fff);
  font-size: 12.5px;
  font-weight: 600;
  color: var(--text-primary, #0f172a);
  margin-bottom: 8px;
}

.item-footer {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-top: 4px;
  flex-wrap: wrap;
}

.status-indicator {
  font-size: 10px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 10px;
}

.status-indicator.active {
  background: #dcfce7;
  color: #166534;
}

.status-indicator.inactive {
  background: #fee2e2;
  color: #991b1b;
}

.item-dishes {
  font-size: 11px;
  color: var(--mut, #64748b);
}

.item-rating {
  font-size: 11px;
  font-weight: 600;
  color: #f59e0b;
}

.meal-pill-group {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.meal-pill {
  border: 1px solid #cbd5e1;
  background: #fff;
  color: #475569;
  border-radius: 999px;
  padding: 5px 11px;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s ease;
}

.meal-pill:hover {
  border-color: #94a3b8;
}

.meal-pill.active {
  background: #0f172a;
  color: #fff;
  border-color: #0f172a;
}
</style>
