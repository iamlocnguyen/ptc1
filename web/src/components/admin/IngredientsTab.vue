<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue';
import type { Ingredient, IngredientDetail, IngredientGroup, AllergenRule } from '../../types';
import { getErrorMessage } from '../../types/errors';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { useDirtyFields } from '../../composables/useDirtyFields';
import { normalizeText, toNullableText, dedupeAllergenOptions } from '../../utils/text';
import PageHeader from '../common/PageHeader.vue';
import DataTable from '../common/DataTable.vue';
import StatusPill from '../common/StatusPill.vue';
import BaseModal from '../common/BaseModal.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import SwitchToggle from '../common/SwitchToggle.vue';
import AllergenRulesPanel from './AllergenRulesPanel.vue';
import CategoriesPanel from './CategoriesPanel.vue';
import {
  Plus,
  Search,
  Edit,
  Trash2,
  RefreshCw,
  Utensils,
  ExternalLink,
  AlertTriangle,
  Layers,
  X,
} from 'lucide-vue-next';

const emit = defineEmits<{
  (e: 'ingredientCountChanged', count: number): void;
}>();

const { showToast } = useToast();

const activeSubTab = ref<'ingredients' | 'categories' | 'allergens'>('ingredients');

// Dữ liệu nguyên liệu & nhóm
const ingredients = ref<Ingredient[]>([]);
const groups = ref<IngredientGroup[]>([]);
const allergenRules = ref<AllergenRule[]>([]);
const rawAllergenOptions = ref<string[]>([]);
const allergenOptions = ref<string[]>([]);
const loading = ref(false);
const loadingGroups = ref(false);
const error = ref<string | null>(null);

// Bộ lọc
const searchQuery = ref('');
const statusFilter = ref<'all' | 'on' | 'off'>('all');
const usageFilter = ref<'all' | 'used' | 'unused'>('all');
const selectedGroupId = ref<number | 'ungrouped' | null>(null);
const currentPage = ref(1);
const pageSize = 10;
const togglingId = ref<number | null>(null);

// Modal Thêm / Sửa nguyên liệu
const showModal = ref(false);
const isEditing = ref(false);
const editId = ref<number | null>(null);
const formName = ref('');
const formDescription = ref('');
const formGroupId = ref<number | null>(null);
const formAllergenGroup = ref('');
const isCustomAllergen = ref(false);
const availableAllergenSelectOptions = computed(() =>
  dedupeAllergenOptions(allergenRules.value, allergenOptions.value, formAllergenGroup.value),
);

function handleAllergenSelectChange(e: Event) {
  const val = (e.target as HTMLSelectElement).value;
  if (val === '__CUSTOM__') {
    isCustomAllergen.value = true;
    formAllergenGroup.value = '';
  } else {
    isCustomAllergen.value = false;
    formAllergenGroup.value = val;
  }
}
const formWeatherSeasonId = ref<number | null>(5);
const formIsActive = ref(true);
const formSaving = ref(false);
const formError = ref<string | null>(null);
const groupFormError = ref<string | null>(null);

const FALLBACK_SEASON_OPTIONS = [
  { id: 1, label: 'Mùa Xuân' },
  { id: 2, label: 'Mùa Hạ' },
  { id: 3, label: 'Mùa Thu' },
  { id: 4, label: 'Mùa Đông' },
  { id: 5, label: 'Quanh năm' },
];
const seasonOptions = ref<Array<{ id: number; label: string }>>(FALLBACK_SEASON_OPTIONS);

function getSeasonName(id?: number | null): string {
  return seasonOptions.value.find((s) => s.id === id)?.label || '';
}

// Modal Xem danh sách món ăn đang sử dụng
const showDishesModal = ref(false);
const viewingIngredient = ref<IngredientDetail | null>(null);
const loadingDishes = ref(false);

// Hộp thoại Xác nhận Xóa nguyên liệu
const showDeleteConfirm = ref(false);
const ingredientToDelete = ref<Ingredient | null>(null);
const forceDelete = ref(false);
const deleteLoading = ref(false);

// Thêm nhóm nhanh trên sidebar
const showAddGroupInline = ref(false);
const newGroupName = ref('');
const newGroupDesc = ref('');
const savingNewGroup = ref(false);

// Sửa nhanh nhóm trong modal quản lý nhóm
const editingGroupId = ref<number | null>(null);
const editGroupName = ref('');
const editGroupDesc = ref('');
const savingEditGroup = ref(false);

// Xác nhận xóa nhóm nguyên liệu
const showDeleteGroupConfirm = ref(false);
const groupToDelete = ref<IngredientGroup | null>(null);
const forceDeleteGroup = ref(false);
const deletingGroup = ref(false);

// Lọc dữ liệu nguyên liệu
const filteredIngredients = computed(() => {
  let list = ingredients.value;

  // Lọc theo nhóm nguyên liệu
  if (selectedGroupId.value === 'ungrouped') {
    list = list.filter((i) => !i.group_id);
  } else if (selectedGroupId.value !== null) {
    list = list.filter((i) => i.group_id === selectedGroupId.value);
  }

  // Lọc theo trạng thái
  if (statusFilter.value === 'on') {
    list = list.filter((i) => i.is_active);
  } else if (statusFilter.value === 'off') {
    list = list.filter((i) => !i.is_active);
  }

  // Lọc theo mức độ sử dụng trong món ăn
  if (usageFilter.value === 'used') {
    list = list.filter((i) => (i.dish_count || 0) > 0);
  } else if (usageFilter.value === 'unused') {
    list = list.filter((i) => (i.dish_count || 0) === 0);
  }

  // Lọc theo từ khóa tìm kiếm (tên, mô tả hoặc tên nhóm)
  const q = normalizeText(searchQuery.value.trim());
  if (q) {
    list = list.filter((i) => {
      const nameMatch = normalizeText(i.name).includes(q);
      const descMatch = i.description ? normalizeText(i.description).includes(q) : false;
      const groupMatch = i.group_name ? normalizeText(i.group_name).includes(q) : false;
      return nameMatch || descMatch || groupMatch;
    });
  }

  return list;
});

// Phân trang
const paginatedIngredients = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredIngredients.value.slice(start, start + pageSize);
});

// Thống kê nhanh
const totalCount = computed(() => ingredients.value.length);
const activeCount = computed(() => ingredients.value.filter((i) => i.is_active).length);
const usedCount = computed(() => ingredients.value.filter((i) => (i.dish_count || 0) > 0).length);
const ungroupedCount = computed(() => ingredients.value.filter((i) => !i.group_id).length);
const groupCount = computed(() => groups.value.length);

// Reset trang khi thay đổi tìm kiếm hoặc bộ lọc
watch([searchQuery, statusFilter, usageFilter, selectedGroupId], () => {
  currentPage.value = 1;
});

// Tải lại cả nhóm và nguyên liệu
async function refreshAll() {
  await Promise.all([fetchGroups(), fetchIngredients(), fetchAllergenOptions(), fetchSeasons()]);
}

async function fetchSeasons() {
  try {
    const data = await api.getSeasons(true);
    if (Array.isArray(data) && data.length > 0) {
      seasonOptions.value = data.map((s) => ({ id: s.id, label: s.name }));
    }
  } catch {
    // Giữ danh sách mùa mặc định nếu API tạm thời lỗi
  }
}

async function fetchAllergenOptions() {
  try {
    const [optsRes, cfgRes] = await Promise.allSettled([
      api.getAllergenOptions(),
      api.getAlgorithmConfig(),
    ]);
    if (cfgRes.status === 'fulfilled' && Array.isArray(cfgRes.value?.allergen_rules)) {
      allergenRules.value = cfgRes.value.allergen_rules;
    }
    if (optsRes.status === 'fulfilled' && Array.isArray(optsRes.value)) {
      rawAllergenOptions.value = optsRes.value;
    }
    allergenOptions.value = dedupeAllergenOptions(allergenRules.value, rawAllergenOptions.value);
  } catch (_) {
    // fallback an toàn nếu chưa tải được danh sách gợi ý
  }
}

// Tải danh sách nhóm nguyên liệu
async function fetchGroups() {
  loadingGroups.value = true;
  try {
    const res = await api.getIngredientGroups();
    groups.value = res || [];
  } catch (_err: unknown) {
    // im lặng bỏ qua nếu lỗi
  } finally {
    loadingGroups.value = false;
  }
}

// Tải danh sách nguyên liệu từ API
async function fetchIngredients() {
  loading.value = true;
  error.value = null;
  try {
    const res = await api.getIngredients({ limit: 500 });
    ingredients.value = res.items || [];
    emit('ingredientCountChanged', res.total);
  } catch (err: unknown) {
    error.value = getErrorMessage(err, 'Không thể tải danh sách nguyên liệu');
    showToast(error.value);
  } finally {
    loading.value = false;
  }
}

function resetFilters() {
  searchQuery.value = '';
  statusFilter.value = 'all';
  usageFilter.value = 'all';
  selectedGroupId.value = null;
  currentPage.value = 1;
}

const modalSnapshot = ref('');

const {
  capture: captureIngDirty,
  dirtyMap: ingDirtyMap,
  changedLabels: ingChangedLabels,
} = useDirtyFields(
  () => ({
    name: { label: 'Tên nguyên liệu', value: formName.value },
    groupId: { label: 'Nhóm nguyên liệu', value: formGroupId.value },
    seasonId: { label: 'Mùa nguyên liệu', value: formWeatherSeasonId.value },
    allergenGroup: { label: 'Nhãn dị ứng', value: formAllergenGroup.value },
    description: { label: 'Mô tả', value: formDescription.value },
    isActive: { label: 'Trạng thái', value: formIsActive.value },
  }),
  () => showModal.value && isEditing.value,
);

function currentModalState(): string {
  return JSON.stringify([
    formName.value,
    formDescription.value,
    formGroupId.value,
    formAllergenGroup.value,
    formWeatherSeasonId.value,
    formIsActive.value,
  ]);
}

const isModalDirty = computed(() => showModal.value && currentModalState() !== modalSnapshot.value);

// Mở modal tạo mới nguyên liệu
function openCreateModal() {
  isEditing.value = false;
  editId.value = null;
  formError.value = null;
  formName.value = '';
  formDescription.value = '';
  // Nếu đang chọn một nhóm cụ thể thì mặc định gán vào nhóm đó
  formGroupId.value = typeof selectedGroupId.value === 'number' ? selectedGroupId.value : null;
  formAllergenGroup.value = '';
  isCustomAllergen.value = false;
  formWeatherSeasonId.value = 5;
  formIsActive.value = true;
  modalSnapshot.value = currentModalState();
  captureIngDirty();
  showModal.value = true;
}

// Mở modal chỉnh sửa nguyên liệu
function openEditModal(ing: Ingredient) {
  isEditing.value = true;
  editId.value = ing.id;
  formError.value = null;
  formName.value = ing.name;
  formDescription.value = ing.description || '';
  formGroupId.value = ing.group_id ?? null;
  formAllergenGroup.value = ing.allergen_group || '';
  isCustomAllergen.value = false;
  formWeatherSeasonId.value = ing.weather_season_id ?? 5;
  formIsActive.value = ing.is_active;
  modalSnapshot.value = currentModalState();
  captureIngDirty();
  showModal.value = true;
}

// Lưu nguyên liệu (Thêm mới hoặc Cập nhật)
async function saveIngredient() {
  formError.value = null;
  const cleanName = formName.value.trim();
  if (!cleanName) {
    const msg = 'Tên nguyên liệu không được để trống.';
    formError.value = msg;
    showToast(msg);
    return;
  }

  formSaving.value = true;
  try {
    const normalizedDescription = toNullableText(formDescription.value);
    const normalizedAllergen = toNullableText(formAllergenGroup.value);
    if (isEditing.value && editId.value != null) {
      const updated = await api.updateIngredient(editId.value, {
        name: cleanName,
        description: normalizedDescription,
        group_id: formGroupId.value,
        allergen_group: normalizedAllergen,
        weather_season_id: formWeatherSeasonId.value,
        is_active: formIsActive.value,
      });
      const idx = ingredients.value.findIndex((i) => i.id === editId.value);
      if (idx !== -1) {
        ingredients.value[idx] = { ...ingredients.value[idx], ...updated };
      }
      showToast(`Cập nhật nguyên liệu "${cleanName}" thành công!`);
    } else {
      const created = await api.createIngredient({
        name: cleanName,
        description: normalizedDescription ?? undefined,
        group_id: formGroupId.value,
        allergen_group: normalizedAllergen ?? undefined,
        weather_season_id: formWeatherSeasonId.value,
        is_active: formIsActive.value,
      });
      ingredients.value.unshift(created);
      emit('ingredientCountChanged', ingredients.value.length);
      showToast(`Thêm mới nguyên liệu "${cleanName}" thành công!`);
    }
    showModal.value = false;
    fetchGroups(); // cập nhật lại số lượng nguyên liệu trong nhóm
    fetchAllergenOptions(); // đồng bộ ngay nhóm dị ứng mới nếu có
  } catch (err: unknown) {
    const msg = getErrorMessage(err, 'Lỗi lưu nguyên liệu');
    formError.value = msg;
    showToast(msg);
  } finally {
    formSaving.value = false;
  }
}

// Bật / Tắt trạng thái hoạt động nhanh
async function toggleActive(ing: Ingredient) {
  const nextStatus = !ing.is_active;
  togglingId.value = ing.id;
  try {
    const updated = await api.updateIngredient(ing.id, {
      is_active: nextStatus,
    });
    ing.is_active = updated.is_active;
    showToast(`Đã ${nextStatus ? 'kích hoạt' : 'tạm ẩn'} nguyên liệu "${ing.name}".`);
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Lỗi cập nhật trạng thái'));
  } finally {
    togglingId.value = null;
  }
}

// Mở modal xem danh sách món ăn đang dùng nguyên liệu
async function viewIngredientDishes(ing: Ingredient) {
  showDishesModal.value = true;
  loadingDishes.value = true;
  viewingIngredient.value = null;
  try {
    const detail = await api.getIngredientDetail(ing.id);
    viewingIngredient.value = detail;
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Lỗi tải danh sách món ăn'));
    showDishesModal.value = false;
  } finally {
    loadingDishes.value = false;
  }
}

// Mở dialog xác nhận xóa nguyên liệu
function promptDelete(ing: Ingredient) {
  ingredientToDelete.value = ing;
  forceDelete.value = false;
  showDeleteConfirm.value = true;
}

// Thực hiện xóa nguyên liệu
async function confirmDelete() {
  if (!ingredientToDelete.value) return;
  const ing = ingredientToDelete.value;
  deleteLoading.value = true;
  try {
    await api.deleteIngredient(ing.id, forceDelete.value);
    ingredients.value = ingredients.value.filter((i) => i.id !== ing.id);
    emit('ingredientCountChanged', ingredients.value.length);
    showToast(`Đã xóa nguyên liệu "${ing.name}" thành công!`);
    showDeleteConfirm.value = false;
    fetchGroups();
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Lỗi xóa nguyên liệu'));
  } finally {
    deleteLoading.value = false;
  }
}

// ==========================================
// CÁC HÀM QUẢN LÝ NHÓM NGUYÊN LIỆU (GROUPS)
// ==========================================
function toggleAddGroupInline() {
  showAddGroupInline.value = !showAddGroupInline.value;
  groupFormError.value = null;
  if (showAddGroupInline.value) {
    newGroupName.value = '';
    newGroupDesc.value = '';
    editingGroupId.value = null;
  }
}

// Tạo nhóm nguyên liệu mới
async function createGroup() {
  groupFormError.value = null;
  const cleanName = newGroupName.value.trim();
  if (!cleanName) {
    const msg = 'Tên nhóm nguyên liệu không được để trống.';
    groupFormError.value = msg;
    showToast(msg);
    return;
  }

  savingNewGroup.value = true;
  try {
    const created = await api.createIngredientGroup({
      name: cleanName,
      description: toNullableText(newGroupDesc.value) ?? undefined,
    });
    groups.value.push(created);
    newGroupName.value = '';
    newGroupDesc.value = '';
    showAddGroupInline.value = false;
    showToast(`Tạo nhóm "${cleanName}" thành công!`);
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Lỗi tạo nhóm nguyên liệu'));
  } finally {
    savingNewGroup.value = false;
  }
}

// Bắt đầu sửa nhóm
function startEditGroup(grp: IngredientGroup) {
  editingGroupId.value = grp.id;
  editGroupName.value = grp.name;
  editGroupDesc.value = grp.description || '';
}

// Lưu sửa nhóm
async function saveEditGroup(grp: IngredientGroup) {
  const cleanName = editGroupName.value.trim();
  if (!cleanName) {
    showToast('Tên nhóm không được để trống.');
    return;
  }

  savingEditGroup.value = true;
  try {
    const updated = await api.updateIngredientGroup(grp.id, {
      name: cleanName,
      description: toNullableText(editGroupDesc.value),
    });
    const idx = groups.value.findIndex((g) => g.id === grp.id);
    if (idx !== -1) {
      groups.value[idx] = { ...groups.value[idx], ...updated };
    }
    // Cập nhật group_name trong danh sách nguyên liệu
    ingredients.value.forEach((ing) => {
      if (ing.group_id === grp.id) {
        ing.group_name = updated.name;
      }
    });
    editingGroupId.value = null;
    showToast(`Cập nhật nhóm "${cleanName}" thành công!`);
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Lỗi cập nhật nhóm'));
  } finally {
    savingEditGroup.value = false;
  }
}

// Hủy sửa nhóm
function cancelEditGroup() {
  editingGroupId.value = null;
}

// Prompt xóa nhóm
function promptDeleteGroup(grp: IngredientGroup) {
  groupToDelete.value = grp;
  forceDeleteGroup.value = false;
  showDeleteGroupConfirm.value = true;
}

// Xác nhận xóa nhóm
async function confirmDeleteGroup() {
  if (!groupToDelete.value) return;
  const grp = groupToDelete.value;
  deletingGroup.value = true;
  try {
    await api.deleteIngredientGroup(grp.id, forceDeleteGroup.value);
    groups.value = groups.value.filter((g) => g.id !== grp.id);
    if (selectedGroupId.value === grp.id) {
      selectedGroupId.value = null;
    }
    // Gỡ group_id của nguyên liệu về null
    ingredients.value.forEach((ing) => {
      if (ing.group_id === grp.id) {
        ing.group_id = null;
        ing.group_name = null;
      }
    });
    showToast(`Đã xóa nhóm "${grp.name}" thành công!`);
    showDeleteGroupConfirm.value = false;
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Lỗi xóa nhóm nguyên liệu'));
  } finally {
    deletingGroup.value = false;
  }
}

onMounted(() => {
  fetchGroups();
  fetchIngredients();
  fetchAllergenOptions();
  fetchSeasons();
});
</script>

<template>
  <div class="ingredients-tab">
    <PageHeader
      title="Nguyên liệu &amp; Quy tắc Dị ứng"
      subtitle="Quản lý nguyên liệu, mùa và quy tắc dị ứng"
    >
      <template #actions>
        <button
          v-if="activeSubTab === 'ingredients'"
          type="button"
          class="btn btn-secondary"
          :disabled="loading || loadingGroups"
          @click="refreshAll"
        >
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading || loadingGroups }" />
          <span>Làm mới</span>
        </button>
        <button
          v-if="activeSubTab === 'ingredients'"
          type="button"
          class="btn btn-primary"
          @click="openCreateModal"
        >
          <Plus class="btn-icon" />
          <span>Thêm nguyên liệu</span>
        </button>
      </template>

      <template #tabs>
        <div class="seg" style="width: fit-content;" role="tablist" aria-label="Phân mục danh mục, nguyên liệu và dị ứng">
          <button
            type="button"
            :class="{ on: activeSubTab === 'ingredients' }"
            @click="activeSubTab = 'ingredients'"
          >
            Nguyên liệu &amp; Nhóm ({{ totalCount }})
          </button>
          <button
            type="button"
            :class="{ on: activeSubTab === 'categories' }"
            @click="activeSubTab = 'categories'"
          >
            Danh mục món ăn
          </button>
          <button
            type="button"
            :class="{ on: activeSubTab === 'allergens' }"
            @click="activeSubTab = 'allergens'"
          >
            Quy tắc Dị ứng
          </button>
        </div>
      </template>
    </PageHeader>

    <div class="card" style="padding: 10px 14px; font-size: 13px; color: var(--mut); line-height: 1.45;">
      <template v-if="activeSubTab === 'ingredients'">
        <b style="color: var(--ink);">Nguyên liệu &amp; Nhóm:</b> Quản lý danh mục nguyên liệu để gắn vào từng món ăn và liên kết cảnh báo dị ứng. Chọn một nhóm bên trái để lọc nhanh.
      </template>
      <template v-else-if="activeSubTab === 'categories'">
        <b style="color: var(--ink);">Danh mục món ăn:</b> Thêm, chỉnh sửa, tạm ẩn và sắp xếp thứ tự hiển thị các nhóm món ăn toàn cục trên hệ thống.
      </template>
      <template v-else>
        <b style="color: var(--ink);">Quy tắc Dị ứng:</b> Gom nhóm các thành phần dễ gây dị ứng (VD: Hải sản → Tôm, Cua) và từ khóa nhận diện để hệ thống tự cảnh báo cho người dùng trên app.
      </template>
    </div>

    <Transition name="tab-fade-slide" mode="out-in">
      <CategoriesPanel
        v-if="activeSubTab === 'categories'"
        key="categories"
      />

      <AllergenRulesPanel
        v-else-if="activeSubTab === 'allergens'"
        key="allergens"
        @updated="fetchAllergenOptions"
      />

      <div v-else key="ingredients_panel" class="ingredients-subpanel">
    <!-- Tóm tắt nhanh 1 dòng -->
    <div class="summary-strip">
      <span><b>{{ totalCount }}</b> nguyên liệu</span>
      <span class="dot">·</span>
      <span><b>{{ groupCount }}</b> nhóm</span>
      <span class="dot">·</span>
      <span class="text-ok"><b>{{ activeCount }}</b> đang dùng</span>
      <span class="dot">·</span>
      <span><b>{{ usedCount }}</b> có trong món ăn</span>
    </div>

    <!-- Bố cục 2 cột: Master-detail đồng bộ với MenusTab -->
    <div class="split">
      <!-- Cột trái: Danh sách Nhóm nguyên liệu -->
      <aside class="card master-pane" aria-label="Danh sách nhóm nguyên liệu">
        <div class="sidebar-header">
          <div class="sidebar-title">
            <Layers class="sidebar-title-icon" />
            <span>Nhóm ({{ groupCount }})</span>
          </div>
          <button
            type="button"
            class="sidebar-add-btn"
            :title="showAddGroupInline ? 'Đóng' : 'Thêm nhóm mới'"
            @click="toggleAddGroupInline"
          >
            <X v-if="showAddGroupInline" class="btn-icon" />
            <Plus v-else class="btn-icon" />
          </button>
        </div>

        <!-- Form thêm nhóm nhanh -->
        <Transition name="fade">
        <form
          v-if="showAddGroupInline"
          class="sidebar-add-form"
          novalidate
          @submit.prevent="createGroup"
        >
          <div v-if="groupFormError" class="alert alert-error" role="alert" style="margin-bottom: 2px; padding: 6px 8px; font-size: 12px;">
            {{ groupFormError }}
          </div>
          <input
            v-model="newGroupName"
            type="text"
            class="form-input form-input-sm"
            placeholder="Tên nhóm mới..."
            required
            autofocus
          />
          <input
            v-model="newGroupDesc"
            type="text"
            class="form-input form-input-sm"
            placeholder="Mô tả ngắn (tùy chọn)..."
          />
          <div class="sidebar-add-actions">
            <button
              type="button"
              class="btn btn-secondary btn-xs"
              @click="showAddGroupInline = false"
            >
              Hủy
            </button>
            <button
              type="submit"
              class="btn btn-primary btn-xs"
              :disabled="savingNewGroup"
            >
              {{ savingNewGroup ? 'Đang lưu...' : 'Tạo nhóm' }}
            </button>
          </div>
        </form>
        </Transition>

        <!-- Danh sách nhóm dọc -->
        <nav class="master-list-scroll" role="tablist" aria-label="Lọc theo nhóm nguyên liệu">
          <button
            type="button"
            class="li"
            :class="{ on: selectedGroupId === null }"
            @click="selectedGroupId = null"
          >
            <span class="sidebar-item-name">Tất cả nguyên liệu</span>
            <span class="sidebar-count">{{ totalCount }}</span>
          </button>

          <div
            v-for="grp in groups"
            :key="grp.id"
            class="sidebar-group-wrap"
          >
            <!-- Chế độ sửa nhanh tên nhóm -->
            <div v-if="editingGroupId === grp.id" class="sidebar-edit-box">
              <input
                v-model="editGroupName"
                type="text"
                class="form-input form-input-sm"
                placeholder="Tên nhóm..."
                required
                @keyup.enter="saveEditGroup(grp)"
                @keyup.esc="cancelEditGroup"
              />
              <input
                v-model="editGroupDesc"
                type="text"
                class="form-input form-input-sm"
                placeholder="Mô tả..."
                @keyup.enter="saveEditGroup(grp)"
                @keyup.esc="cancelEditGroup"
              />
              <div class="sidebar-edit-actions">
                <button
                  type="button"
                  class="btn btn-secondary btn-xs"
                  title="Hủy"
                  @click="cancelEditGroup"
                >
                  Hủy
                </button>
                <button
                  type="button"
                  class="btn btn-primary btn-xs"
                  title="Lưu"
                  :disabled="savingEditGroup"
                  @click="saveEditGroup(grp)"
                >
                  Lưu
                </button>
              </div>
            </div>

            <!-- Hiển thị bình thường -->
            <div
              v-else
              class="li"
              :class="{ on: selectedGroupId === grp.id }"
              role="tab"
              :aria-selected="selectedGroupId === grp.id"
              tabindex="0"
              :title="grp.description || grp.name"
              @click="selectedGroupId = grp.id"
              @keydown.enter.space.prevent="selectedGroupId = grp.id"
            >
              <span class="sidebar-item-name">{{ grp.name }}</span>
              <div class="sidebar-item-right">
                <div class="sidebar-item-actions" @click.stop>
                  <button
                    type="button"
                    class="sb-act-btn"
                    title="Sửa nhóm"
                    @click="startEditGroup(grp)"
                  >
                    <Edit class="sb-act-icon" />
                  </button>
                  <button
                    type="button"
                    class="sb-act-btn sb-act-danger"
                    title="Xóa nhóm"
                    @click="promptDeleteGroup(grp)"
                  >
                    <Trash2 class="sb-act-icon" />
                  </button>
                </div>
                <span class="sidebar-count">{{ grp.ingredient_count || 0 }}</span>
              </div>
            </div>
          </div>

          <button
            v-if="ungroupedCount > 0"
            type="button"
            class="li sidebar-item-muted"
            :class="{ on: selectedGroupId === 'ungrouped' }"
            @click="selectedGroupId = 'ungrouped'"
          >
            <span class="sidebar-item-name">Chưa phân nhóm</span>
            <span class="sidebar-count">{{ ungroupedCount }}</span>
          </button>
        </nav>
      </aside>

      <!-- Cột phải: Bảng dữ liệu chính -->
      <div class="ingredients-main">
        <DataTable
          v-model:current-page="currentPage"
          :total-items="filteredIngredients.length"
          :page-size="pageSize"
          item-name="nguyên liệu"
          :loading="loading"
          :error="error"
          :empty="filteredIngredients.length === 0"
          empty-message="Không tìm thấy nguyên liệu nào phù hợp với bộ lọc."
          empty-action="Đặt lại bộ lọc"
          @empty-action-click="resetFilters"
          @retry="fetchIngredients"
        >
          <!-- Toolbar slot -->
          <template #toolbar>
            <label class="srch" aria-label="Tìm kiếm nguyên liệu">
              <Search class="srch-icon" />
              <input
                v-model="searchQuery"
                type="text"
                placeholder="Tìm theo tên nguyên liệu, mô tả (thit bo, hai san, nam)..."
              />
            </label>

            <div class="seg" role="group" aria-label="Lọc theo trạng thái">
              <button
                type="button"
                :class="{ on: statusFilter === 'all' }"
                @click="statusFilter = 'all'"
              >
                Tất cả
              </button>
              <button
                type="button"
                :class="{ on: statusFilter === 'on' }"
                @click="statusFilter = 'on'"
              >
                Đang dùng
              </button>
              <button
                type="button"
                :class="{ on: statusFilter === 'off' }"
                @click="statusFilter = 'off'"
              >
                Tạm ẩn
              </button>
            </div>

            <select
              v-model="usageFilter"
              class="filter-select"
              aria-label="Lọc theo món ăn sử dụng"
            >
              <option value="all">Mọi mức dùng</option>
              <option value="used">Có trong món</option>
              <option value="unused">Chưa gán món (0 món)</option>
            </select>
          </template>

          <!-- Table headers -->
          <thead>
            <tr>
              <th style="width: 150px;">Tên nguyên liệu</th>
              <th style="width: 155px;">Nhóm</th>
              <th>Mô tả / Ghi chú</th>
              <th style="width: 104px; text-align: center;">Món ăn</th>
              <th style="width: 82px; text-align: center;">Hiển thị</th>
              <th style="width: 100px; text-align: right;">Thao tác</th>
            </tr>
          </thead>

          <!-- Table body -->
          <tbody>
            <tr v-for="ing in paginatedIngredients" :key="ing.id">
              <!-- Tên nguyên liệu -->
              <td>
                <b
                  class="ing-title"
                  :title="ing.created_at ? `Ngày tạo: ${new Date(ing.created_at).toLocaleDateString('vi-VN')}` : undefined"
                >
                  {{ ing.name }}
                </b>
              </td>

              <!-- Nhóm nguyên liệu & Nhóm dị ứng -->
              <td>
                <div style="display: flex; flex-direction: column; gap: 4px; align-items: flex-start;">
                  <span v-if="ing.group_name" class="group-tag">
                    <span class="group-dot"></span>
                    <span>{{ ing.group_name }}</span>
                  </span>
                  <span v-else class="text-mut">—</span>
                  <span
                    v-if="ing.allergen_group"
                    style="font-size: 11px; color: #b91c1c; background: #fef2f2; border: 1px solid #fecaca; border-radius: 999px; padding: 1px 7px;"
                  >
                    Dị ứng: {{ ing.allergen_group }}
                  </span>
                  <span
                    v-if="ing.weather_season_id"
                    style="font-size: 11px; color: #0f766e; background: #f0fdfa; border: 1px solid #99f6e4; border-radius: 999px; padding: 1px 7px;"
                  >
                    {{ getSeasonName(ing.weather_season_id) }}
                  </span>
                </div>
              </td>

              <!-- Mô tả -->
              <td>
                <span
                  v-if="ing.description"
                  class="ing-desc"
                  :title="ing.description"
                >
                  {{ ing.description }}
                </span>
                <span v-else class="text-mut">—</span>
              </td>

              <!-- Món ăn sử dụng -->
              <td style="text-align: center;">
                <button
                  v-if="(ing.dish_count || 0) > 0"
                  type="button"
                  class="badge-link"
                  title="Bấm để xem danh sách món ăn"
                  @click="viewIngredientDishes(ing)"
                >
                  <Utensils class="badge-icon" />
                  <span>{{ ing.dish_count }} món</span>
                  <ExternalLink class="badge-ext-icon" />
                </button>
                <span v-else class="badge-zero">0 món</span>
              </td>

              <!-- Trạng thái -->
              <td style="text-align: center;">
                <SwitchToggle
                  :model-value="ing.is_active"
                  :loading="togglingId === ing.id"
                  :aria-label="`Bật hoặc tắt ${ing.name}`"
                  @change="toggleActive(ing)"
                />
              </td>

              <!-- Thao tác -->
              <td style="text-align: right;">
                <div class="row-actions">
                  <button
                    type="button"
                    class="tb-btn"
                    title="Chỉnh sửa nguyên liệu"
                    @click="openEditModal(ing)"
                  >
                    <Edit class="tb-icon" />
                  </button>
                  <button
                    type="button"
                    class="tb-btn tb-danger"
                    title="Xóa nguyên liệu"
                    @click="promptDelete(ing)"
                  >
                    <Trash2 class="tb-icon" />
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </DataTable>
      </div>
    </div>
    </div>
    </Transition>

    <!-- MODAL: THÊM / SỬA NGUYÊN LIỆU -->
    <BaseModal
      v-model="showModal"
      :title="isEditing ? 'Chỉnh sửa nguyên liệu' : 'Thêm nguyên liệu mới'"
      :prevent-close="formSaving"
      :dirty="isModalDirty"
    >
      <form id="ingredientForm" class="modal-form" novalidate @submit.prevent="saveIngredient">
        <div v-if="formError" class="alert alert-error" role="alert" style="margin-bottom: 0;">
          {{ formError }}
        </div>
        <div class="form-group">
          <label class="form-label">Tên nguyên liệu <span class="req">*</span></label>
          <input
            v-model="formName"
            type="text"
            class="form-input"
            :class="{ 'is-dirty-input': ingDirtyMap.name }"
            placeholder="Ví dụ: Tôm sú, Cua đồng, Sữa đặc, Bò Wagyu..."
            required
            autofocus
          />
        </div>

        <div class="form-group">
          <label class="form-label">Nhóm nguyên liệu</label>
          <select v-model="formGroupId" class="form-input" :class="{ 'is-dirty-input': ingDirtyMap.groupId }">
            <option :value="null">-- Chưa phân nhóm --</option>
            <option v-for="g in groups" :key="g.id" :value="g.id">
              {{ g.name }}
            </option>
          </select>
        </div>

        <div class="form-group">
          <label class="form-label">Mùa nguyên liệu</label>
          <select v-model="formWeatherSeasonId" class="form-input" :class="{ 'is-dirty-input': ingDirtyMap.seasonId }">
            <option :value="null">-- Chưa gán mùa --</option>
            <option v-for="s in seasonOptions" :key="s.id" :value="s.id">
              {{ s.label }}
            </option>
          </select>
        </div>

        <div class="form-group">
          <label class="form-label">Nhãn dị ứng</label>
          <select
            :value="isCustomAllergen ? '__CUSTOM__' : formAllergenGroup"
            class="form-input"
            :class="{ 'is-dirty-input': ingDirtyMap.allergenGroup }"
            @change="handleAllergenSelectChange"
          >
            <option value="">-- Không có / Tự động đoán --</option>
            <option v-for="opt in availableAllergenSelectOptions" :key="opt" :value="opt">
              {{ opt }}
            </option>
            <option value="__CUSTOM__">+ Nhập nhãn dị ứng mới...</option>
          </select>
          <input
            v-if="isCustomAllergen"
            v-model="formAllergenGroup"
            type="text"
            class="form-input"
            :class="{ 'is-dirty-input': ingDirtyMap.allergenGroup }"
            style="margin-top: 6px;"
            placeholder="Nhập tên nhãn dị ứng mới (vd: Mù tạt, Cần tây...)"
            autofocus
          />
        </div>

        <div class="form-group">
          <label class="form-label">Mô tả hoặc ghi chú</label>
          <textarea
            v-model="formDescription"
            class="form-input"
            :class="{ 'is-dirty-input': ingDirtyMap.description }"
            rows="3"
            placeholder="Nguồn gốc, cách sơ chế, lưu ý (nếu có)..."
          ></textarea>
        </div>

        <div class="form-group">
          <label class="form-label">Trạng thái hoạt động</label>
          <label class="toggle-wrap">
            <SwitchToggle v-model="formIsActive" />
            <span class="toggle-label-text">
              {{ formIsActive ? 'Kích hoạt (cho phép chọn khi tạo món ăn)' : 'Tạm ẩn' }}
            </span>
          </label>
        </div>

        <div v-if="ingChangedLabels.length > 0" class="dirty-summary-bar">
          <b>Chưa lưu ({{ ingChangedLabels.length }}):</b> {{ ingChangedLabels.join(', ') }}
        </div>
      </form>

      <template #footer="{ close }">
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="formSaving"
          @click="close"
        >
          Hủy
        </button>
        <button
          type="submit"
          form="ingredientForm"
          class="btn btn-primary"
          :disabled="formSaving"
        >
          <RefreshCw v-if="formSaving" class="btn-icon spinning" />
          <span>{{ isEditing ? 'Lưu thay đổi' : 'Tạo nguyên liệu' }}</span>
        </button>
      </template>
    </BaseModal>

    <!-- CONFIRM DIALOG: XÓA NHÓM NGUYÊN LIỆU -->
    <ConfirmDialog
      v-model="showDeleteGroupConfirm"
      title="Xác nhận xóa nhóm nguyên liệu"
      :message="`Bạn có chắc chắn muốn xóa nhóm '${groupToDelete?.name || ''}'?`"
      confirm-text="Xóa nhóm"
      cancel-text="Hủy"
      :danger="true"
      :loading="deletingGroup"
      @confirm="confirmDeleteGroup"
      @cancel="showDeleteGroupConfirm = false"
    >
      <div
        v-if="(groupToDelete?.ingredient_count || 0) > 0"
        class="delete-warning-box"
      >
        <div class="warning-header">
          <AlertTriangle class="warn-icon" />
          <b>Chú ý:</b>
        </div>
        <p class="warn-text">
          Nhóm này đang có <b>{{ groupToDelete?.ingredient_count }}</b> nguyên liệu.
          Nếu xóa nhóm, các nguyên liệu này sẽ chuyển về trạng thái <i>Chưa phân nhóm</i>.
        </p>
        <label class="force-delete-checkbox">
          <input
            v-model="forceDeleteGroup"
            type="checkbox"
          />
          <span>Xác nhận xóa nhóm và gỡ phân loại các nguyên liệu</span>
        </label>
      </div>
    </ConfirmDialog>

    <!-- MODAL: XEM DANH SÁCH MÓN ĂN DÙNG NGUYÊN LIỆU -->
    <BaseModal
      v-model="showDishesModal"
      :title="`Các món ăn chứa: ${viewingIngredient?.name || ''}`"
      @close="showDishesModal = false"
    >
      <div v-if="loadingDishes" class="loading-state">
        <RefreshCw class="btn-icon spinning" />
        <span>Đang tải danh sách món ăn...</span>
      </div>

      <div v-else-if="viewingIngredient">
        <div class="modal-desc-banner">
          Nguyên liệu <b>{{ viewingIngredient.name }}</b>
          <span v-if="viewingIngredient.group_name">
            (thuộc nhóm: <b>{{ viewingIngredient.group_name }}</b>)
          </span>
          đang có mặt trong <b>{{ viewingIngredient.dishes.length }}</b> món ăn của hệ thống:
        </div>

        <div v-if="viewingIngredient.dishes.length === 0" class="empty-dishes">
          Chưa có món ăn nào liên kết với nguyên liệu này.
        </div>

        <div v-else class="linked-dishes-list">
          <div
            v-for="dish in viewingIngredient.dishes"
            :key="dish.id"
            class="linked-dish-item"
          >
            <div class="dish-item-info">
              <span class="dish-name">{{ dish.name }}</span>
            </div>
            <StatusPill :status="dish.is_active ? 'active' : 'inactive'">
              {{ dish.is_active ? 'Đang phục vụ' : 'Hết món' }}
            </StatusPill>
          </div>
        </div>
      </div>

      <template #footer>
        <button
          type="button"
          class="btn btn-secondary"
          @click="showDishesModal = false"
        >
          Đóng
        </button>
      </template>
    </BaseModal>

    <!-- CONFIRM DIALOG: XÓA NGUYÊN LIỆU -->
    <ConfirmDialog
      v-model="showDeleteConfirm"
      title="Xác nhận xóa nguyên liệu"
      :message="`Bạn có chắc chắn muốn xóa nguyên liệu '${ingredientToDelete?.name || ''}' khỏi hệ thống?`"
      confirm-text="Xóa nguyên liệu"
      cancel-text="Hủy"
      :danger="true"
      :loading="deleteLoading"
      @confirm="confirmDelete"
      @cancel="showDeleteConfirm = false"
    >
      <div
        v-if="(ingredientToDelete?.dish_count || 0) > 0"
        class="delete-warning-box"
      >
        <div class="warning-header">
          <AlertTriangle class="warn-icon" />
          <b>Cảnh báo an toàn dữ liệu:</b>
        </div>
        <p class="warn-text">
          Nguyên liệu này hiện đang được liên kết trong <b>{{ ingredientToDelete?.dish_count }}</b> món ăn.
          Nếu bạn xóa, nguyên liệu sẽ bị gỡ bỏ khỏi toàn bộ các món ăn này.
        </p>
        <label class="force-delete-checkbox">
          <input
            v-model="forceDelete"
            type="checkbox"
          />
          <span>Tôi hiểu rủi ro và xác nhận bắt buộc xóa (Force delete)</span>
        </label>
      </div>
    </ConfirmDialog>
  </div>
</template>

<style scoped>
.ingredients-tab {
  display: flex;
  flex-direction: column;
  gap: 14px;
  height: calc(100vh - 38px);
}

.ingredients-tab :deep(.hd) {
  margin-bottom: 0;
  flex-shrink: 0;
}

.ingredients-subpanel {
  display: flex;
  flex-direction: column;
  gap: 14px;
  flex: 1;
  min-height: 0;
  min-width: 0;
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

.btn-icon-sq {
  width: 34px;
  height: 34px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 8px;
  border: 1px solid var(--line);
  background: var(--card);
  color: var(--mut);
  cursor: pointer;
  transition: var(--transition);
}

.btn-icon-sq:hover {
  border-color: var(--pri);
  color: var(--ink);
  background: var(--bg);
}

/* Tóm tắt nhanh 1 dòng */
.summary-strip {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  font-size: 13px;
  color: var(--mut);
  padding: 0 2px;
  flex-shrink: 0;
}

.summary-strip b {
  color: var(--ink);
  font-weight: 600;
}

.summary-strip .text-ok,
.summary-strip .text-ok b {
  color: var(--ok);
}

.summary-strip .dot {
  opacity: 0.45;
}

/* Bố cục 2 cột: Master-detail đồng bộ với MenusTab */
.split {
  display: grid;
  grid-template-columns: 260px minmax(0, 1fr);
  gap: 14px;
  flex: 1;
  min-height: 0;
  align-items: stretch;
}

.master-pane {
  display: flex;
  flex-direction: column;
  padding: 10px;
  gap: 8px;
  height: 100%;
  min-height: 0;
}

.sidebar-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 2px 4px;
}

.sidebar-title {
  display: flex;
  align-items: center;
  gap: 7px;
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink);
}

.sidebar-title-icon {
  width: 15px;
  height: 15px;
  color: var(--mut);
}

.sidebar-add-btn {
  width: 28px;
  height: 28px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border-radius: 7px;
  border: 1px solid var(--line);
  background: var(--card);
  color: var(--mut);
  cursor: pointer;
  transition: var(--transition);
}

.sidebar-add-btn:hover {
  border-color: var(--pri);
  color: var(--ink);
  background: var(--pri-s);
}

.sidebar-add-form {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 8px;
  background: #f8fafc;
  border: 1px solid var(--line);
  border-radius: 8px;
}

.sidebar-add-actions {
  display: flex;
  justify-content: flex-end;
  gap: 6px;
  margin-top: 2px;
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
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: none;
  color: var(--ink);
  font-size: 13.5px;
  font-weight: 500;
  text-align: left;
  transition: var(--transition);
  cursor: pointer;
  width: 100%;
}

.li:hover {
  background: #f8fafc;
}

.li.on {
  background: var(--pri-s);
  color: var(--pri);
  font-weight: 600;
  border-color: color-mix(in srgb, var(--pri) 22%, transparent);
}

.sidebar-item-muted {
  color: var(--mut);
}

.sidebar-item-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.sidebar-item-right {
  display: flex;
  align-items: center;
  gap: 4px;
  flex-shrink: 0;
}

.sidebar-count {
  font-size: 11.5px;
  font-weight: 600;
  padding: 1px 7px;
  border-radius: 99px;
  background: #f1f5f9;
  color: var(--mut);
  font-variant-numeric: tabular-nums;
}

.li.on .sidebar-count {
  background: rgba(17, 24, 22, 0.08);
  color: var(--pri);
}

.sidebar-item-actions {
  display: none;
  align-items: center;
  gap: 2px;
}

.li:hover .sidebar-item-actions,
.li:focus-within .sidebar-item-actions {
  display: inline-flex;
}

.sb-act-btn {
  width: 22px;
  height: 22px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  border: none;
  border-radius: 5px;
  background: transparent;
  color: var(--mut);
  cursor: pointer;
  padding: 0;
}

.sb-act-btn:hover {
  background: rgba(17, 24, 22, 0.08);
  color: var(--ink);
}

.sb-act-danger:hover {
  background: var(--bad-s);
  color: var(--bad);
}

.sb-act-icon {
  width: 13px;
  height: 13px;
}

.sidebar-edit-box {
  display: flex;
  flex-direction: column;
  gap: 6px;
  padding: 8px;
  background: #f8fafc;
  border: 1px solid var(--pri);
  border-radius: 8px;
  margin: 2px 0;
}

.sidebar-edit-actions {
  display: flex;
  justify-content: flex-end;
  gap: 6px;
}

.ingredients-main {
  min-width: 0;
  min-height: 0;
  height: 100%;
  overflow-y: auto;
}

.ingredients-main :deep(.wrap table) {
  table-layout: fixed;
  min-width: 0;
  width: 100%;
}

.filter-select {
  height: 34px;
  padding: 0 10px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #f8fafc;
  color: var(--ink);
  font-size: 13px;
  cursor: pointer;
  transition: var(--transition);
}

.filter-select:focus {
  outline: none;
  border-color: var(--pri);
  background: var(--card);
}

/* Tag nhóm nguyên liệu trong bảng (1 dòng, không xuống hàng) */
.group-tag {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 9px;
  background: var(--pri-s);
  border: 1px solid color-mix(in srgb, var(--pri) 14%, transparent);
  border-radius: 99px;
  font-size: 12px;
  font-weight: 500;
  color: var(--ink);
  white-space: nowrap;
}

.group-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: var(--pri);
  opacity: 0.65;
  flex-shrink: 0;
}

.ing-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--ink);
}

.ing-desc {
  font-size: 13px;
  color: var(--mut);
  display: block;
  max-width: 100%;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

@media (max-width: 860px) {
  .ingredients-tab {
    height: auto;
  }

  .split {
    grid-template-columns: 1fr;
  }

  .master-pane,
  .ingredients-main {
    height: auto;
    overflow: visible;
  }

  .master-list-scroll {
    max-height: 240px;
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(170px, 1fr));
    gap: 4px;
  }
}

/* Badge món ăn sử dụng */
.badge-link {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  background: var(--pri-s);
  border: 1px solid color-mix(in srgb, var(--pri) 18%, transparent);
  color: var(--pri);
  border-radius: 99px;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
  transition: var(--transition);
}

.badge-link:hover {
  border-color: var(--pri);
  background: color-mix(in srgb, var(--pri-s) 70%, var(--line));
}

.badge-icon {
  width: 13px;
  height: 13px;
}

.badge-ext-icon {
  width: 11px;
  height: 11px;
  opacity: 0.7;
}

.badge-zero {
  display: inline-block;
  padding: 4px 8px;
  background: #f1f5f9;
  color: #94a3b8;
  border-radius: 12px;
  font-size: 12px;
}

/* Nút toggle trạng thái */
.status-toggle-btn {
  background: none;
  border: none;
  padding: 0;
  cursor: pointer;
}

/* Nút thao tác hàng */
.row-actions {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 4px;
}

.tb-btn {
  width: 32px;
  height: 32px;
  display: flex;
  align-items: center;
  justify-content: center;
  border-radius: 6px;
  border: 1px solid transparent;
  background: transparent;
  color: var(--mut, #64748b);
  cursor: pointer;
  transition: all 0.15s;
}

.tb-btn:hover {
  background: #f1f5f9;
  color: var(--fg, #0f172a);
}

.tb-danger:hover {
  background: #fee2e2;
  color: #dc2626;
}

.tb-icon {
  width: 16px;
  height: 16px;
}

/* Modal Form */
.modal-form {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.req {
  color: #dc2626;
}

.toggle-wrap {
  display: flex;
  align-items: center;
  gap: 10px;
  cursor: pointer;
  user-select: none;
}

.toggle-label-text {
  font-size: 13.5px;
  color: var(--fg, #334155);
}

.modal-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 8px;
  padding-top: 14px;
  border-top: 1px solid var(--line, #e2e8f0);
}

/* Modal xem danh sách món ăn */
.modal-desc-banner {
  font-size: 13.5px;
  color: var(--fg, #334155);
  margin-bottom: 12px;
  padding: 8px 12px;
  background: #f8fafc;
  border-radius: 6px;
}

.linked-dishes-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 280px;
  overflow-y: auto;
  padding-right: 4px;
}

.linked-dish-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border: 1px solid var(--line, #e2e8f0);
  border-radius: 8px;
  background: var(--card, #ffffff);
}

.dish-item-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.dish-name {
  font-weight: 600;
  font-size: 14px;
  color: var(--fg, #0f172a);
}

.dish-sub {
  font-size: 12px;
  color: var(--mut, #64748b);
}

.empty-dishes {
  text-align: center;
  padding: 24px;
  color: var(--mut, #64748b);
  font-size: 13.5px;
}

/* Quản lý nhóm trong Modal */
.groups-manager {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.add-group-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px;
  background: #f8fafc;
  border: 1px solid var(--line, #e2e8f0);
  border-radius: 8px;
}

.add-group-row {
  display: flex;
  gap: 8px;
}

.form-input-sub {
  font-size: 12.5px;
}

.groups-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 320px;
  overflow-y: auto;
  padding-right: 4px;
}

.group-row-item {
  padding: 10px 12px;
  background: var(--card, #ffffff);
  border: 1px solid var(--line, #e2e8f0);
  border-radius: 8px;
}

.group-view-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.group-view-info {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.group-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.group-name-text {
  font-size: 14px;
  color: var(--fg, #0f172a);
}

.group-count-badge {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 10px;
  background: var(--pri-s);
  color: var(--pri);
  font-weight: 500;
}

.group-desc-text {
  font-size: 12px;
  color: var(--mut, #64748b);
}

.group-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.group-edit-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}

.form-input-sm {
  height: 34px;
  font-size: 13px;
  padding: 0 8px;
}

.group-edit-btns {
  display: flex;
  gap: 4px;
}

.btn-icon-ok {
  background: #f0fdf4;
  color: #16a34a;
  border-color: #bbf7d0;
}

.btn-icon-ok:hover {
  background: #dcfce7;
}

/* Cảnh báo xóa dữ liệu */
.delete-warning-box {
  margin-top: 12px;
  padding: 12px;
  background: #fffbeb;
  border: 1px solid #fde68a;
  border-radius: 8px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.warning-header {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #b45309;
  font-size: 13.5px;
}

.warn-icon {
  width: 18px;
  height: 18px;
  color: #d97706;
}

.warn-text {
  font-size: 13px;
  color: #92400e;
  margin: 0;
  line-height: 1.45;
}

.force-delete-checkbox {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
  cursor: pointer;
  font-size: 13px;
  font-weight: 600;
  color: #b45309;
}

/* Tiện ích */
.spinning {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

.text-mut {
  color: var(--mut, #64748b);
}

.text-italic {
  font-style: italic;
}

.text-sm {
  font-size: 12px;
}

.font-mono {
  font-family: monospace;
}
</style>
