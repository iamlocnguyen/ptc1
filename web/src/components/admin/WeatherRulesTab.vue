<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue';
import type { Weather, WeatherLabelSummary, Category } from '../../types';
import { getErrorMessage } from '../../types/errors';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { useDirtyFields } from '../../composables/useDirtyFields';
import { normalizeText } from '../../utils/text';
import PageHeader from '../common/PageHeader.vue';
import Chip from '../common/Chip.vue';
import BaseModal from '../common/BaseModal.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import SwitchToggle from '../common/SwitchToggle.vue';
import RowActionMenu from '../common/RowActionMenu.vue';
import ContextRulesPanel from './ContextRulesPanel.vue';
import AlgorithmConfigPanel from './AlgorithmConfigPanel.vue';
import {
  Plus,
  Search,
  Edit,
  Trash2,
  RefreshCw,
  CloudSun,
  Thermometer,
  Layers,
  Clock,
} from 'lucide-vue-next';

const props = withDefaults(
  defineProps<{
    weathers: Weather[];
    weatherLabels?: WeatherLabelSummary[];
    weatherTotalCount?: number;
    globalCategories: Category[];
    selectedWeather: Weather | null;
    weatherCategoryIds: Set<number>;
    loading: boolean;
  }>(),
  {
    weatherLabels: () => [],
    weatherTotalCount: 0,
  }
);

const emit = defineEmits<{
  (e: 'selectWeather', weather: Weather): void;
  (e: 'weatherUpdated', weather: Weather): void;
  (e: 'weatherDeleted', weatherId: number): void;
  (e: 'categoryCreated', category: Category): void;
  (e: 'categoryUpdated', category: Category): void;
  (e: 'categoryDeleted', categoryId: number): void;
  (e: 'refresh'): void;
}>();

const { showToast } = useToast();

function getSeasonLabel(season?: string | null): string {
  if (!season) return 'Quanh năm';
  const key = season.trim().toLowerCase();
  const map: Record<string, string> = {
    spring: 'Mùa xuân',
    summer: 'Mùa hè',
    autumn: 'Mùa thu',
    winter: 'Mùa đông',
    rainy: 'Mùa mưa',
    dry: 'Mùa khô',
    all: 'Quanh năm',
    all_year: 'Quanh năm',
  };
  return map[key] || season;
}

function formatHour12h(hour?: number | null): string {
  if (hour == null || isNaN(hour)) return '';
  const suffix = hour < 12 ? 'AM' : 'PM';
  const h12 = hour % 12 || 12;
  return `${h12}:00 ${suffix}`;
}

// View mode: 'labels' (15 nhãn tổng hợp - mặc định) | 'samples' (tra cứu mẫu) | 'context_rules' | 'algorithm_config'
const viewMode = ref<'labels' | 'samples' | 'context_rules' | 'algorithm_config'>('labels');
const selectedLabel = ref<WeatherLabelSummary | null>(null);
const labelSearchQuery = ref('');

watch(
  () => props.weatherLabels,
  (labels) => {
    if (labels.length > 0 && !selectedLabel.value) {
      selectedLabel.value = labels[0];
    } else if (selectedLabel.value) {
      const updated = labels.find((l) => l.label === selectedLabel.value!.label);
      if (updated) selectedLabel.value = updated;
    }
  },
  { immediate: true }
);

const filteredLabels = computed(() => {
  const q = normalizeText(labelSearchQuery.value);
  if (!q) return props.weatherLabels;
  return props.weatherLabels.filter((l) =>
    normalizeText(`${l.label} ${l.code} ${l.name_vi} ${l.criteria}`).includes(q)
  );
});

// Master list search & filter state (server-side pagination for 'samples' mode)
const weatherSearchQuery = ref('');
const weatherSeasonFilter = ref('all');
const weatherLabelFilter = ref<string>('all');
const weatherHourFilter = ref<string>('all');
const masterListScrollEl = ref<HTMLElement | null>(null);

const weatherCurrentPage = ref(1);
const weatherPageSize = ref(20);
const serverSamples = ref<Weather[]>(props.weathers);
const serverTotal = ref<number>(props.weatherTotalCount || props.weathers.length);
const samplesLoading = ref(false);

watch(
  () => [props.weathers, props.weatherTotalCount] as const,
  ([items, total]) => {
    if (
      weatherCurrentPage.value === 1 &&
      !weatherSearchQuery.value &&
      weatherSeasonFilter.value === 'all' &&
      weatherLabelFilter.value === 'all' &&
      weatherHourFilter.value === 'all'
    ) {
      serverSamples.value = items;
      serverTotal.value = total || items.length;
    }
  }
);

async function fetchPagedSamples() {
  samplesLoading.value = true;
  try {
    const res = await api.getWeathersPaged({
      season: weatherSeasonFilter.value !== 'all' ? weatherSeasonFilter.value : undefined,
      label: weatherLabelFilter.value !== 'all' ? Number(weatherLabelFilter.value) : undefined,
      hour: weatherHourFilter.value !== 'all' ? Number(weatherHourFilter.value) : undefined,
      search: weatherSearchQuery.value.trim() || undefined,
      limit: weatherPageSize.value,
      offset: (weatherCurrentPage.value - 1) * weatherPageSize.value,
    });
    serverSamples.value = res.items;
    serverTotal.value = res.total;
    if (
      res.items.length > 0 &&
      (!props.selectedWeather || !res.items.some((item) => item.id === props.selectedWeather?.id))
    ) {
      emit('selectWeather', res.items[0]);
    }
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể tải dữ liệu thời tiết phân trang'));
  } finally {
    samplesLoading.value = false;
  }
}

function openSamplesForLabel(labelId: number) {
  weatherLabelFilter.value = String(labelId);
  weatherSeasonFilter.value = 'all';
  weatherHourFilter.value = 'all';
  weatherSearchQuery.value = '';
  weatherCurrentPage.value = 1;
  viewMode.value = 'samples';
  fetchPagedSamples();
}

const pagedWeathers = computed(() => serverSamples.value);
const weatherTotalPages = computed(() =>
  Math.max(1, Math.ceil(serverTotal.value / weatherPageSize.value))
);

const weatherFromItem = computed(() =>
  serverTotal.value === 0 ? 0 : (weatherCurrentPage.value - 1) * weatherPageSize.value + 1
);

const weatherToItem = computed(() =>
  Math.min(weatherCurrentPage.value * weatherPageSize.value, serverTotal.value)
);

function setWeatherPage(p: number) {
  if (p >= 1 && p <= weatherTotalPages.value) {
    weatherCurrentPage.value = p;
    fetchPagedSamples();
    if (masterListScrollEl.value) {
      masterListScrollEl.value.scrollTop = 0;
    }
  }
}

let searchDebounceTimer: ReturnType<typeof setTimeout> | null = null;
watch([weatherSeasonFilter, weatherLabelFilter, weatherHourFilter, weatherPageSize], () => {
  weatherCurrentPage.value = 1;
  if (viewMode.value === 'samples') {
    fetchPagedSamples();
  }
});

watch(weatherSearchQuery, () => {
  weatherCurrentPage.value = 1;
  if (viewMode.value !== 'samples') return;
  if (searchDebounceTimer) clearTimeout(searchDebounceTimer);
  searchDebounceTimer = setTimeout(() => {
    fetchPagedSamples();
  }, 300);
});

// Category search & filter (right pane)
const categorySearchQuery = ref('');
const labelLinkingMap = ref<Record<number, boolean>>({});

const activeCategoryIdSet = computed<Set<number>>(() => {
  if (viewMode.value === 'labels') {
    return new Set(selectedLabel.value?.recommended_category_ids || []);
  }
  const labelInfo = props.selectedWeather
    ? props.weatherLabels.find((l) => l.label === props.selectedWeather?.label)
    : undefined;
  return labelInfo ? new Set(labelInfo.recommended_category_ids || []) : props.weatherCategoryIds;
});

const activeLinkedCount = computed(() => {
  const idSet = activeCategoryIdSet.value;
  return props.globalCategories.filter((c) => idSet.has(c.id)).length;
});

async function handleToggleLabelCategory(cat: Category) {
  if (!selectedLabel.value) return;
  const lbl = selectedLabel.value;
  const isLinked = activeCategoryIdSet.value.has(cat.id);
  labelLinkingMap.value[cat.id] = true;
  try {
    const updatedIds = isLinked
      ? await api.unlinkLabelCategory(lbl.label, cat.id)
      : await api.linkLabelCategory(lbl.label, cat.id);
    lbl.recommended_category_ids = updatedIds;
    showToast(
      isLinked
        ? `Đã gỡ "${cat.name}" khỏi nhãn "${lbl.name_vi}"`
        : `Đã gắn "${cat.name}" vào nhãn "${lbl.name_vi}"`
    );
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể cập nhật nhóm món cho nhãn'));
  } finally {
    labelLinkingMap.value[cat.id] = false;
  }
}

type CategoryFilterMode = 'all' | 'linked' | 'unlinked';
const categoryFilterMode = ref<CategoryFilterMode>('all');

const filteredCategories = computed(() => {
  const q = normalizeText(categorySearchQuery.value);
  const mode = categoryFilterMode.value;
  const idSet = activeCategoryIdSet.value;

  return props.globalCategories.filter((cat) => {
    // 1. Text filter
    if (q) {
      const targetText = normalizeText(`${cat.name} ${cat.description || ''}`);
      if (!targetText.includes(q)) return false;
    }

    // 2. Linked status filter
    const isLinked = idSet.has(cat.id);
    if (mode === 'linked' && !isLinked) return false;
    if (mode === 'unlinked' && isLinked) return false;

    return true;
  });
});

// Auto-scroll selected weather into view in left pane
watch(
  () => props.selectedWeather?.id,
  (newId) => {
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

// ====================================================
// MODAL: SỬA KIỂU THỜI TIẾT
// ====================================================
const showEditWeatherModal = ref(false);
const editingWeather = ref<Weather | null>(null);
const editWeatherName = ref('');
const editWeatherSeason = ref('summer');
const editWeatherTemp = ref<number | null>(null);
const editWeatherHumidity = ref<number | null>(null);
const editWeatherDesc = ref('');
const editWeatherIsActive = ref(true);
const editWeatherSaving = ref(false);
const editWeatherError = ref<string | null>(null);

const editWeatherSnapshot = ref('');

function currentEditWeatherState(): string {
  return JSON.stringify([
    editWeatherName.value,
    editWeatherSeason.value,
    editWeatherTemp.value,
    editWeatherHumidity.value,
    editWeatherDesc.value,
    editWeatherIsActive.value,
  ]);
}

const isEditWeatherDirty = computed(
  () => showEditWeatherModal.value && currentEditWeatherState() !== editWeatherSnapshot.value
);

const {
  capture: captureWeatherDirty,
  dirtyMap: weatherDirtyMap,
  changedLabels: weatherChangedLabels,
} = useDirtyFields(
  () => ({
    name: { label: 'Tên thời tiết', value: editWeatherName.value },
    season: { label: 'Mùa áp dụng', value: editWeatherSeason.value },
    isActive: { label: 'Trạng thái', value: editWeatherIsActive.value },
    temp: { label: 'Nhiệt độ', value: editWeatherTemp.value },
    humidity: { label: 'Độ ẩm', value: editWeatherHumidity.value },
    desc: { label: 'Mô tả', value: editWeatherDesc.value },
  }),
  () => showEditWeatherModal.value,
);

const VALID_WEATHER_SEASONS = new Set(['spring', 'summer', 'autumn', 'winter', 'all_year']);

function openEditWeatherModal(w: Weather) {
  editingWeather.value = w;
  editWeatherName.value = w.name;
  const rawSeason = (w.season || '').trim().toLowerCase();
  editWeatherSeason.value =
    rawSeason === 'all' ? 'all_year' : VALID_WEATHER_SEASONS.has(rawSeason) ? rawSeason : 'summer';
  editWeatherTemp.value = w.temperature ?? w.min_temp ?? null;
  editWeatherHumidity.value = w.humidity ?? w.min_humidity ?? null;
  editWeatherDesc.value = w.description || '';
  editWeatherIsActive.value = w.is_active ?? true;
  editWeatherError.value = null;
  editWeatherSnapshot.value = currentEditWeatherState();
  captureWeatherDirty();
  showEditWeatherModal.value = true;
}

async function handleEditWeatherSubmit() {
  if (!editingWeather.value) return;
  editWeatherError.value = null;
  if (!editWeatherName.value.trim()) {
    const msg = 'Tên kiểu thời tiết không được để trống';
    editWeatherError.value = msg;
    showToast(msg);
    return;
  }

  if (
    editWeatherTemp.value != null &&
    String(editWeatherTemp.value).trim() !== '' &&
    (isNaN(Number(editWeatherTemp.value)) || Number(editWeatherTemp.value) < -50 || Number(editWeatherTemp.value) > 60)
  ) {
    const msg = 'Nhiệt độ phải nằm trong khoảng từ -50°C đến 60°C';
    editWeatherError.value = msg;
    showToast(msg);
    return;
  }

  if (
    editWeatherHumidity.value != null &&
    String(editWeatherHumidity.value).trim() !== '' &&
    (isNaN(Number(editWeatherHumidity.value)) || Number(editWeatherHumidity.value) < 0 || Number(editWeatherHumidity.value) > 100)
  ) {
    const msg = 'Độ ẩm phải nằm trong khoảng từ 0% đến 100%';
    editWeatherError.value = msg;
    showToast(msg);
    return;
  }

  editWeatherSaving.value = true;
  try {
    const payload: Partial<Weather> = {
      name: editWeatherName.value.trim(),
      season: editWeatherSeason.value || null,
      temperature: editWeatherTemp.value != null && String(editWeatherTemp.value).trim() !== '' ? Number(editWeatherTemp.value) : null,
      humidity: editWeatherHumidity.value != null && String(editWeatherHumidity.value).trim() !== '' ? Number(editWeatherHumidity.value) : null,
      description: editWeatherDesc.value.trim() || null,
      is_active: editWeatherIsActive.value,
    };

    const updated = await api.updateWeather(editingWeather.value.id, payload);
    const sIdx = serverSamples.value.findIndex((item) => item.id === updated.id);
    if (sIdx !== -1) {
      serverSamples.value[sIdx] = { ...serverSamples.value[sIdx], ...updated };
    }
    emit('weatherUpdated', updated);
    showToast(`Đã cập nhật kiểu thời tiết "${updated.name}"!`);
    showEditWeatherModal.value = false;
  } catch (err: unknown) {
    const msg = getErrorMessage(err, 'Không thể cập nhật kiểu thời tiết');
    editWeatherError.value = msg;
    showToast(msg);
  } finally {
    editWeatherSaving.value = false;
  }
}

// ====================================================
// CONFIRM: XÓA KIỂU THỜI TIẾT
// ====================================================
const showDeleteWeatherConfirm = ref(false);
const deletingWeather = ref<Weather | null>(null);
const deleteWeatherLoading = ref(false);

function confirmDeleteWeather(w: Weather) {
  deletingWeather.value = w;
  showDeleteWeatherConfirm.value = true;
}

async function handleDeleteWeatherSubmit() {
  if (!deletingWeather.value) return;
  deleteWeatherLoading.value = true;
  const target = deletingWeather.value;
  try {
    await api.deleteWeather(target.id);
    serverSamples.value = serverSamples.value.filter((item) => item.id !== target.id);
    serverTotal.value = Math.max(0, serverTotal.value - 1);
    emit('weatherDeleted', target.id);
    showToast(`Đã xóa kiểu thời tiết "${target.name}".`);
    showDeleteWeatherConfirm.value = false;
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể xóa kiểu thời tiết'));
  } finally {
    deleteWeatherLoading.value = false;
  }
}

// ====================================================
// MODAL: TẠO DANH MỤC MỚI (GLOBAL CATEGORY)
// ====================================================
const showCreateCatModal = ref(false);
const newCatName = ref('');
const newCatDesc = ref('');
const newCatSaving = ref(false);
const createCatError = ref<string | null>(null);


// ====================================================
// MODAL: SỬA DANH MỤC (GLOBAL CATEGORY)
// ====================================================
const showEditCatModal = ref(false);
const editingCat = ref<Category | null>(null);
const editCatName = ref('');
const editCatDesc = ref('');
const editCatDisplayOrder = ref(0);
const editCatIsActive = ref(true);
const editCatSaving = ref(false);
const editCatError = ref<string | null>(null);

const editCatSnapshot = ref('');

function currentEditCatState(): string {
  return JSON.stringify([
    editCatName.value,
    editCatDesc.value,
    editCatDisplayOrder.value,
    editCatIsActive.value,
  ]);
}

const isEditCatDirty = computed(
  () => showEditCatModal.value && currentEditCatState() !== editCatSnapshot.value
);

const {
  capture: captureCatDirty,
  dirtyMap: catDirtyMap,
  changedLabels: catChangedLabels,
} = useDirtyFields(
  () => ({
    name: { label: 'Tên nhóm món', value: editCatName.value },
    displayOrder: { label: 'Thứ tự', value: editCatDisplayOrder.value },
    isActive: { label: 'Trạng thái', value: editCatIsActive.value },
    desc: { label: 'Mô tả', value: editCatDesc.value },
  }),
  () => showEditCatModal.value,
);

function openEditCategoryModal(cat: Category) {
  editingCat.value = cat;
  editCatError.value = null;
  editCatName.value = cat.name;
  editCatDesc.value = cat.description || '';
  editCatDisplayOrder.value = cat.display_order ?? 0;
  editCatIsActive.value = cat.is_active ?? true;
  editCatSnapshot.value = currentEditCatState();
  captureCatDirty();
  showEditCatModal.value = true;
}

async function handleEditCatSubmit() {
  if (!editingCat.value) return;
  editCatError.value = null;
  if (!editCatName.value.trim()) {
    const msg = 'Tên danh mục không được để trống';
    editCatError.value = msg;
    showToast(msg);
    return;
  }

  editCatSaving.value = true;
  try {
    const payload = {
      name: editCatName.value.trim(),
      description: editCatDesc.value.trim() || null,
      display_order: Number(editCatDisplayOrder.value) || 0,
      is_active: editCatIsActive.value,
    };
    const updated = await api.updateCategory(editingCat.value.id, payload);
    emit('categoryUpdated', updated);
    showToast(`Đã cập nhật danh mục "${updated.name}" thành công!`);
    showEditCatModal.value = false;
  } catch (err: unknown) {
    const msg = getErrorMessage(err, 'Không thể cập nhật danh mục');
    editCatError.value = msg;
    showToast(msg);
  } finally {
    editCatSaving.value = false;
  }
}

// ====================================================
// CONFIRM: XÓA DANH MỤC (GLOBAL CATEGORY)
// ====================================================
const showDeleteCatConfirm = ref(false);
const deletingCat = ref<Category | null>(null);
const deleteCatLoading = ref(false);

function confirmDeleteCategory(cat: Category) {
  deletingCat.value = cat;
  showDeleteCatConfirm.value = true;
}

async function handleDeleteCatSubmit() {
  if (!deletingCat.value) return;
  deleteCatLoading.value = true;
  const target = deletingCat.value;
  try {
    await api.deleteCategory(target.id);
    emit('categoryDeleted', target.id);
    showToast(`Đã xóa danh mục "${target.name}".`);
    showDeleteCatConfirm.value = false;
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể xóa danh mục'));
  } finally {
    deleteCatLoading.value = false;
  }
}

const categoryLinkedCountMap = computed(() => {
  const counts: Record<number, number> = {};
  for (const lbl of props.weatherLabels) {
    for (const cid of lbl.recommended_category_ids || []) {
      counts[cid] = (counts[cid] || 0) + 1;
    }
  }
  return counts;
});

function getCategoryLinkedLabelCount(categoryId: number): number {
  return categoryLinkedCountMap.value[categoryId] || 0;
}

const newCatLabelIds = ref<number[]>([]);
const createCatSnapshot = ref('');

function currentCreateCatState(): string {
  return JSON.stringify([
    newCatName.value,
    newCatDesc.value,
    [...newCatLabelIds.value].sort((a, b) => a - b),
  ]);
}

const isCreateCatDirty = computed(
  () => showCreateCatModal.value && currentCreateCatState() !== createCatSnapshot.value
);

function toggleNewCatLabel(labelId: number) {
  const idx = newCatLabelIds.value.indexOf(labelId);
  if (idx !== -1) {
    newCatLabelIds.value.splice(idx, 1);
  } else {
    newCatLabelIds.value.push(labelId);
  }
}

function openCreateCatModal() {
  newCatName.value = '';
  newCatDesc.value = '';
  newCatLabelIds.value = [];
  createCatError.value = null;
  createCatSnapshot.value = currentCreateCatState();
  showCreateCatModal.value = true;
}

async function handleCreateCatSubmit() {
  createCatError.value = null;
  if (!newCatName.value.trim()) {
    const msg = 'Tên danh mục không được để trống';
    createCatError.value = msg;
    showToast(msg);
    return;
  }

  newCatSaving.value = true;
  try {
    const created = await api.createGlobalCategory({
      name: newCatName.value.trim(),
      description: newCatDesc.value.trim() || undefined,
      is_active: true,
      display_order: props.globalCategories.length,
    });

    const selectedLabels = [...newCatLabelIds.value];
    if (selectedLabels.length > 0) {
      await Promise.all(
        selectedLabels.map(async (labelId) => {
          const updatedIds = await api.linkLabelCategory(labelId, created.id);
          const lbl = props.weatherLabels.find((l) => l.label === labelId);
          if (lbl) {
            lbl.recommended_category_ids = updatedIds;
          }
        })
      );
    }

    emit('categoryCreated', created);
    showToast(
      selectedLabels.length > 0
        ? `Đã tạo nhóm "${created.name}" và gắn vào ${selectedLabels.length} nhãn thời tiết!`
        : `Đã tạo nhóm "${created.name}" (chưa gắn nhãn thời tiết).`
    );
    showCreateCatModal.value = false;
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể tạo danh mục mới'));
  } finally {
    newCatSaving.value = false;
  }
}
</script>

<template>
  <div class="weather-rules-tab">
    <PageHeader
      title="Luật thời tiết &amp; Gợi ý món"
      subtitle="Cấu hình gợi ý món theo thời tiết và thuật toán"
    >
      <template #actions>
        <button
          v-if="viewMode === 'labels' || viewMode === 'samples'"
          type="button"
          class="btn btn-secondary"
          :disabled="loading"
          aria-label="Làm mới dữ liệu thời tiết"
          @click="emit('refresh')"
        >
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading }" />
          <span>Làm mới</span>
        </button>
        <button
          v-if="viewMode === 'labels' || viewMode === 'samples'"
          type="button"
          class="btn btn-primary"
          aria-label="Thêm danh mục món mới"
          @click="openCreateCatModal"
        >
          <Plus class="btn-icon" />
          <span>Thêm nhóm món</span>
        </button>
      </template>

      <template #tabs>
        <button
          type="button"
          class="btn btn-sm"
          :class="viewMode === 'labels' || viewMode === 'samples' ? 'btn-primary' : 'btn-secondary'"
          @click="viewMode = viewMode === 'samples' ? 'samples' : 'labels'"
        >
          Gợi ý theo thời tiết (15 nhãn)
        </button>
        <button
          type="button"
          class="btn btn-sm"
          :class="viewMode === 'context_rules' ? 'btn-primary' : 'btn-secondary'"
          @click="viewMode = 'context_rules'"
        >
          Luật ngữ cảnh nâng cao
        </button>
        <button
          type="button"
          class="btn btn-sm"
          :class="viewMode === 'algorithm_config' ? 'btn-primary' : 'btn-secondary'"
          @click="viewMode = 'algorithm_config'"
        >
          Trọng số &amp; Ngân sách
        </button>
      </template>
    </PageHeader>

    <Transition name="tab-fade-slide" mode="out-in">
      <ContextRulesPanel v-if="viewMode === 'context_rules'" key="context_rules" />
      <AlgorithmConfigPanel v-else-if="viewMode === 'algorithm_config'" key="algorithm_config" />

      <!-- Master-Detail 2 Column Split Layout -->
      <div v-else key="weather_split" class="split">
      <!-- Cột Trái: 15 nhãn tổng hợp (mặc định) hoặc tra cứu 96,000 mẫu phân trang từ server -->
      <div class="card master-pane">
        <!-- Chuyển chế độ: 15 Nhãn vs Tra cứu mẫu -->
        <div style="display: flex; gap: 6px; margin-bottom: 10px;">
          <button
            type="button"
            class="btn btn-sm"
            :class="viewMode === 'labels' ? 'btn-primary' : 'btn-secondary'"
            style="flex: 1;"
            @click="viewMode = 'labels'"
          >
            15 Nhãn chính
          </button>
          <button
            type="button"
            class="btn btn-sm"
            :class="viewMode === 'samples' ? 'btn-primary' : 'btn-secondary'"
            style="flex: 1;"
            @click="viewMode = 'samples'; fetchPagedSamples()"
          >
            Kho mẫu ({{ (props.weatherTotalCount || serverTotal).toLocaleString('vi-VN') }})
          </button>
        </div>

        <!-- CHẾ ĐỘ 1: 15 NHÃN THỜI TIẾT (0..14) -->
        <template v-if="viewMode === 'labels'">
          <label class="srch master-srch" aria-label="Tìm nhãn thời tiết">
            <Search class="srch-icon" />
            <input
              v-model="labelSearchQuery"
              type="text"
              placeholder="Tìm nhãn (vd: mưa, lạnh, nóng...)"
            />
          </label>

          <div ref="masterListScrollEl" class="master-list-scroll">
            <button
              v-for="lbl in filteredLabels"
              :key="lbl.label"
              type="button"
              class="li"
              :class="{ on: lbl.label === selectedLabel?.label }"
              @click="selectedLabel = lbl"
            >
              <div class="weather-icon-sq">
                <span style="font-weight: 700; font-size: 13px;">{{ lbl.label }}</span>
              </div>
              <div class="master-li-info">
                <div class="w-title-row">
                  <b>{{ lbl.name_vi }}</b>
                  <span v-if="lbl.sample_count > 0" class="hour-badge">
                    {{ lbl.sample_count.toLocaleString('vi-VN') }}
                  </span>
                </div>
                <small>{{ lbl.criteria }}</small>
              </div>
            </button>

            <div v-if="loading && filteredLabels.length === 0" class="master-empty">
              Đang tải nhãn thời tiết...
            </div>
            <div v-else-if="filteredLabels.length === 0" class="master-empty">
              Không tìm thấy nhãn phù hợp
            </div>
          </div>
        </template>

        <!-- CHẾ ĐỘ 2: TRA CỨU MẪU THEO GIỜ (PHÂN TRANG TỪ SERVER) -->
        <template v-else>
          <label class="srch master-srch" aria-label="Tìm kiểu thời tiết">
            <Search class="srch-icon" />
            <input
              v-model="weatherSearchQuery"
              type="text"
              placeholder="Tìm theo tên, mã pattern..."
            />
          </label>

          <!-- Bộ lọc từ server: Mùa, Nhãn, Giờ -->
          <div class="master-season-filter" style="display: flex; flex-direction: column; gap: 6px;">
            <select
              v-model="weatherSeasonFilter"
              class="master-season-select"
              aria-label="Lọc theo mùa"
            >
              <option value="all">Tất cả mùa</option>
              <option value="spring">Mùa xuân</option>
              <option value="summer">Mùa hè</option>
              <option value="autumn">Mùa thu</option>
              <option value="winter">Mùa đông</option>
            </select>
            <div style="display: flex; gap: 6px;">
              <select
                v-model="weatherLabelFilter"
                class="master-season-select"
                style="flex: 1;"
                aria-label="Lọc theo nhãn"
              >
                <option value="all">Tất cả 15 nhãn</option>
                <option v-for="lbl in props.weatherLabels" :key="lbl.label" :value="String(lbl.label)">
                  {{ lbl.label }} - {{ lbl.name_vi }}
                </option>
              </select>
              <select
                v-model="weatherHourFilter"
                class="master-season-select"
                style="width: 96px;"
                aria-label="Lọc theo giờ"
              >
                <option value="all">Mọi giờ</option>
                <option v-for="h in 24" :key="h - 1" :value="String(h - 1)">
                  {{ h - 1 }}:00
                </option>
              </select>
            </div>
          </div>

          <div ref="masterListScrollEl" class="master-list-scroll">
            <button
              v-for="w in pagedWeathers"
              :key="w.id"
              type="button"
              class="li"
              :class="{ on: w.id === selectedWeather?.id }"
              @click="emit('selectWeather', w)"
            >
              <div class="weather-icon-sq">
                <CloudSun class="w-sq-icon" />
              </div>
              <div class="master-li-info">
                <div class="w-title-row">
                  <b>{{ w.name }}</b>
                  <span v-if="w.hour_display || w.hour != null" class="hour-badge">
                    {{ w.hour_display || formatHour12h(w.hour) }}
                  </span>
                  <span v-if="!w.is_active" class="inactive-badge">Tạm ẩn</span>
                </div>
                <small>
                  {{ getSeasonLabel(w.season) }}
                  <span v-if="w.label != null"> · Nhãn {{ w.label }}</span>
                  <span v-if="w.temperature != null"> · {{ w.temperature }}°C</span>
                  <span v-if="w.humidity != null"> · {{ w.humidity }}%</span>
                </small>
              </div>
            </button>

            <div v-if="!samplesLoading && pagedWeathers.length === 0" class="master-empty">
              Không tìm thấy mẫu thời tiết phù hợp
            </div>
            <div v-if="samplesLoading" class="master-empty">
              Đang tải trang...
            </div>
          </div>

          <!-- Phân trang từ server -->
          <div v-if="serverTotal > 0" class="master-pg">
            <div class="master-pg-top">
              <span class="master-pg-info">
                {{ weatherFromItem.toLocaleString('vi-VN') }}–{{ weatherToItem.toLocaleString('vi-VN') }} / {{ serverTotal.toLocaleString('vi-VN') }}
              </span>
              <select
                v-model.number="weatherPageSize"
                class="master-pg-size"
                aria-label="Số bản ghi mỗi trang"
              >
                <option :value="10">10 / trang</option>
                <option :value="20">20 / trang</option>
                <option :value="50">50 / trang</option>
              </select>
            </div>

            <div v-if="weatherTotalPages > 1" class="master-pg-controls">
              <button
                type="button"
                class="master-pg-btn"
                :disabled="weatherCurrentPage <= 1 || samplesLoading"
                aria-label="Trang trước"
                @click="setWeatherPage(weatherCurrentPage - 1)"
              >
                ‹
              </button>

              <span class="master-pg-info" style="flex: 1; text-align: center;">
                Trang {{ weatherCurrentPage.toLocaleString('vi-VN') }} / {{ weatherTotalPages.toLocaleString('vi-VN') }}
              </span>

              <button
                type="button"
                class="master-pg-btn"
                :disabled="weatherCurrentPage >= weatherTotalPages || samplesLoading"
                aria-label="Trang sau"
                @click="setWeatherPage(weatherCurrentPage + 1)"
              >
                ›
              </button>
            </div>
          </div>
        </template>
      </div>

      <!-- Cột Phải: Thông tin chi tiết & danh mục liên kết -->
      <div class="card detail-pane">
        <Transition name="fade" mode="out-in">
          <!-- Chi tiết 15 Nhãn (chế độ cấu hình chính - cho phép bật/tắt nhóm món) -->
          <div v-if="viewMode === 'labels' && selectedLabel" :key="`lbl-${selectedLabel.label}`" class="detail-container">
          <div class="pad detail-header">
            <div class="header-top-row">
              <div class="detail-titles">
                <div style="margin-bottom: 6px;">
                  <span class="hour-badge">Nhãn {{ selectedLabel.label }}</span>
                </div>
                <h3>{{ selectedLabel.name_vi }}</h3>
                <p class="weather-desc">
                  Điều kiện phân loại: <strong>{{ selectedLabel.criteria }}</strong>
                </p>
              </div>
              <div class="weather-header-actions">
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  style="white-space: nowrap;"
                  @click="openSamplesForLabel(selectedLabel.label)"
                >
                  {{ selectedLabel.sample_count > 0 ? `Xem ${selectedLabel.sample_count.toLocaleString('vi-VN')} mẫu →` : 'Xem mẫu liên quan →' }}
                </button>
              </div>
            </div>

            <div class="meta-row">
              <span class="meta-item">
                <Layers class="inline-icon" />
                Đang gợi ý: <b>{{ activeLinkedCount }}/{{ globalCategories.length }}</b> nhóm món
              </span>
            </div>

            <div class="usage-guide-banner">
              Bật công tắc các nhóm món bên dưới để ưu tiên hiển thị trên app khi thời tiết rơi vào trạng thái <b>{{ selectedLabel.name_vi }}</b>. Thay đổi có hiệu lực ngay.
            </div>
          </div>

          <div class="category-toolbar">
            <label class="srch cat-srch" aria-label="Tìm nhóm món">
              <Search class="srch-icon" />
              <input
                v-model="categorySearchQuery"
                type="text"
                placeholder="Lọc nhóm món ăn..."
              />
            </label>

            <div class="seg" role="group" aria-label="Lọc trạng thái gợi ý danh mục">
              <button
                type="button"
                :class="{ on: categoryFilterMode === 'all' }"
                @click="categoryFilterMode = 'all'"
              >
                Tất cả ({{ globalCategories.length }})
              </button>
              <button
                type="button"
                :class="{ on: categoryFilterMode === 'linked' }"
                @click="categoryFilterMode = 'linked'"
              >
                Đang gợi ý ({{ activeLinkedCount }})
              </button>
              <button
                type="button"
                :class="{ on: categoryFilterMode === 'unlinked' }"
                @click="categoryFilterMode = 'unlinked'"
              >
                Chưa gợi ý ({{ globalCategories.length - activeLinkedCount }})
              </button>
            </div>
          </div>

          <div class="rules-list">
            <div
              v-for="cat in filteredCategories"
              :key="cat.id"
              class="rule-row"
              :class="{ 'is-active-rule': activeCategoryIdSet.has(cat.id) }"
            >
              <div class="rule-content">
                <div class="rule-title-row">
                  <b class="rule-name">{{ cat.name }}</b>
                  <Chip v-if="activeCategoryIdSet.has(cat.id)" variant="ok">
                    Ưu tiên gợi ý
                  </Chip>
                  <Chip
                    v-if="getCategoryLinkedLabelCount(cat.id) === 0"
                    variant="warn"
                    title="Nhóm này chưa được bật ở nhãn thời tiết nào nên sẽ không tự gợi ý theo thời tiết"
                  >
                    Chưa gắn nhãn nào
                  </Chip>
                  <span v-else class="label-coverage-tag">
                    {{ getCategoryLinkedLabelCount(cat.id) }}/{{ weatherLabels.length || 15 }} nhãn
                  </span>
                </div>
                <small class="rule-desc">
                  {{ cat.description || 'Chưa cập nhật mô tả danh mục món' }}
                </small>
              </div>

              <div class="rule-actions">
                <SwitchToggle
                  :model-value="activeCategoryIdSet.has(cat.id)"
                  :loading="!!labelLinkingMap[cat.id]"
                  :aria-label="`Gợi ý danh mục ${cat.name}`"
                  @change="handleToggleLabelCategory(cat)"
                />
                <RowActionMenu :aria-label="`Tùy chọn danh mục ${cat.name}`">
                  <button type="button" @click="openEditCategoryModal(cat)">
                    <Edit class="menu-item-icon" />
                    <span>Sửa nhóm món</span>
                  </button>
                  <hr />
                  <button type="button" class="danger-action" @click="confirmDeleteCategory(cat)">
                    <Trash2 class="menu-item-icon" />
                    <span>Xóa nhóm món</span>
                  </button>
                </RowActionMenu>
              </div>
            </div>

            <div v-if="filteredCategories.length === 0" class="empty-rules">
              <p>Không có danh mục nào khớp với bộ lọc.</p>
              <button
                type="button"
                class="btn btn-secondary btn-sm"
                @click="categorySearchQuery = ''; categoryFilterMode = 'all'"
              >
                Đặt lại bộ lọc
              </button>
            </div>
          </div>
        </div>

        <div v-else-if="viewMode === 'labels'" class="empty-detail-guide">
          <CloudSun class="guide-icon" />
          <p>Chọn một nhãn thời tiết bên trái để cấu hình nhóm món gợi ý.</p>
        </div>

        <!-- Empty Guide if no weather is selected -->
        <div v-else-if="!selectedWeather" class="empty-detail-guide">
          <CloudSun class="guide-icon" />
          <h4>Chưa chọn mẫu thời tiết</h4>
          <p>Vui lòng chọn một mẫu thời tiết ở cột bên trái để xem chi tiết.</p>
        </div>

        <!-- Weather sample detail content (Read-only) -->
        <div v-else :key="`sample-${selectedWeather.id}`" class="detail-container">
          <div class="pad detail-header">
            <div class="header-top-row">
              <div class="detail-titles">
                <div v-if="selectedWeather.label != null" style="margin-bottom: 6px;">
                  <span class="hour-badge">Nhãn {{ selectedWeather.label }}</span>
                </div>
                <h3>{{ selectedWeather.name }}</h3>
                <p class="weather-desc">
                  {{ selectedWeather.description || 'Chưa có ghi chú mô tả cho mẫu thời tiết này.' }}
                </p>
              </div>
              <div class="weather-header-actions">
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  aria-label="Chỉnh sửa mẫu thời tiết"
                  @click="openEditWeatherModal(selectedWeather)"
                >
                  <Edit class="btn-icon" />
                  <span>Sửa</span>
                </button>
                <button
                  type="button"
                  class="btn btn-secondary btn-sm danger-btn"
                  aria-label="Xóa mẫu thời tiết"
                  @click="confirmDeleteWeather(selectedWeather)"
                >
                  <Trash2 class="btn-icon" />
                  <span>Xóa</span>
                </button>
              </div>
            </div>

            <!-- Meta details row -->
            <div class="meta-row">
              <span class="meta-item">
                Mã: <b>{{ selectedWeather.code }}</b>
              </span>
              <span v-if="selectedWeather.hour_display || selectedWeather.hour != null" class="meta-item">
                <Clock class="inline-icon" />
                Khung giờ: <b>{{ selectedWeather.hour_display || formatHour12h(selectedWeather.hour) }}</b>
              </span>
              <span class="meta-item">
                Mùa: <b>{{ getSeasonLabel(selectedWeather.season) }}</b>
              </span>
              <span v-if="selectedWeather.temperature != null" class="meta-item">
                <Thermometer class="inline-icon" />
                Nhiệt độ: <b>{{ selectedWeather.temperature }}°C</b>
              </span>
              <span v-if="selectedWeather.humidity != null" class="meta-item">
                Độ ẩm: <b>{{ selectedWeather.humidity }}%</b>
              </span>
              <span v-if="selectedWeather.precipitation != null" class="meta-item">
                Lượng mưa: <b>{{ selectedWeather.precipitation }} mm</b>
              </span>
            </div>
          </div>

          <div style="padding: 20px;">
            <h4 style="margin: 0 0 10px; font-size: 14px; font-weight: 600;">
              Nhóm món ăn gợi ý theo nhãn (chỉ xem — chỉnh sửa ở tab 15 Nhãn):
            </h4>
            <div style="display: flex; flex-wrap: wrap; gap: 8px;">
              <Chip
                v-for="cat in globalCategories.filter((c) => activeCategoryIdSet.has(c.id))"
                :key="cat.id"
                variant="ok"
              >
                {{ cat.name }}
              </Chip>
              <span
                v-if="globalCategories.filter((c) => activeCategoryIdSet.has(c.id)).length === 0"
                style="color: var(--text-muted, #64748b); font-size: 13px;"
              >
                Chưa có nhóm món gợi ý.
              </span>
            </div>
          </div>
        </div>
        </Transition>
      </div>
    </div>
    </Transition>

    <!-- BaseModal: Sửa kiểu thời tiết -->
    <BaseModal
      v-model="showEditWeatherModal"
      :title="`Sửa thời tiết: ${editingWeather?.name || ''}`"
      subtitle="Cập nhật thông số nhiệt độ và mô tả điều kiện thời tiết"
      max-width="500px"
      :prevent-close="editWeatherSaving"
      :dirty="isEditWeatherDirty"
    >
      <form id="editWeatherForm" novalidate @submit.prevent="handleEditWeatherSubmit">
        <div v-if="editWeatherError" class="alert alert-error" role="alert">
          {{ editWeatherError }}
        </div>
        <div class="form-group">
          <label class="form-label">Tên kiểu thời tiết *</label>
          <input
            v-model="editWeatherName"
            type="text"
            class="form-input"
            :class="{ 'is-dirty-input': weatherDirtyMap.name }"
            required
          />
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Mùa áp dụng</label>
            <select v-model="editWeatherSeason" class="form-input" :class="{ 'is-dirty-input': weatherDirtyMap.season }">
              <option value="spring">Mùa xuân</option>
              <option value="summer">Mùa hè</option>
              <option value="autumn">Mùa thu</option>
              <option value="winter">Mùa đông</option>
              <option value="all_year">Quanh năm</option>
            </select>
          </div>

          <div class="form-group">
            <label class="form-label">Trạng thái hoạt động</label>
            <select v-model="editWeatherIsActive" class="form-input" :class="{ 'is-dirty-input': weatherDirtyMap.isActive }">
              <option :value="true">Hoạt động</option>
              <option :value="false">Tạm ẩn</option>
            </select>
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Nhiệt độ (°C)</label>
            <input
              v-model.number="editWeatherTemp"
              type="number"
              min="-50"
              max="60"
              step="0.5"
              class="form-input"
              :class="{ 'is-dirty-input': weatherDirtyMap.temp }"
            />
          </div>
          <div class="form-group">
            <label class="form-label">Độ ẩm (%)</label>
            <input
              v-model.number="editWeatherHumidity"
              type="number"
              min="0"
              max="100"
              step="1"
              class="form-input"
              :class="{ 'is-dirty-input': weatherDirtyMap.humidity }"
              placeholder="VD: 60"
            />
          </div>
        </div>

        <div class="form-group">
          <label class="form-label">Mô tả điều kiện &amp; Gợi ý khẩu vị</label>
          <textarea
            v-model="editWeatherDesc"
            class="form-input"
            :class="{ 'is-dirty-input': weatherDirtyMap.desc }"
            rows="2"
          ></textarea>
        </div>

        <div v-if="weatherChangedLabels.length > 0" class="dirty-summary-bar">
          <b>Chưa lưu ({{ weatherChangedLabels.length }}):</b> {{ weatherChangedLabels.join(', ') }}
        </div>
      </form>

      <template #footer="{ close }">
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="editWeatherSaving"
          @click="close"
        >
          Hủy
        </button>
        <button
          type="submit"
          form="editWeatherForm"
          class="btn btn-primary"
          :disabled="editWeatherSaving"
        >
          {{ editWeatherSaving ? 'Đang lưu...' : 'Lưu thay đổi' }}
        </button>
      </template>
    </BaseModal>

    <!-- ConfirmDialog: Xóa kiểu thời tiết -->
    <ConfirmDialog
      v-model="showDeleteWeatherConfirm"
      title="Xác nhận xóa kiểu thời tiết"
      :message="`Bạn có chắc chắn muốn xóa kiểu thời tiết '${deletingWeather?.name}'? Toàn bộ các liên kết danh mục với kiểu thời tiết này cũng sẽ bị xóa khỏi hệ thống.`"
      confirm-text="Xóa thời tiết"
      cancel-text="Hủy"
      :danger="true"
      :loading="deleteWeatherLoading"
      @confirm="handleDeleteWeatherSubmit"
    />

    <!-- BaseModal: Thêm danh mục hệ thống mới -->
    <BaseModal
      v-model="showCreateCatModal"
      title="Thêm nhóm món mới"
      subtitle="Tạo nhóm món ăn chung cho toàn hệ thống để liên kết gợi ý theo thời tiết"
      max-width="440px"
      :prevent-close="newCatSaving"
      :dirty="isCreateCatDirty"
    >
      <form id="createCatForm" novalidate @submit.prevent="handleCreateCatSubmit">
        <div v-if="createCatError" class="alert alert-error" role="alert">
          {{ createCatError }}
        </div>
        <div class="form-group">
          <label class="form-label">Tên nhóm món *</label>
          <input
            v-model="newCatName"
            type="text"
            class="form-input"
            placeholder="Ví dụ: Đồ uống giải nhiệt, Lẩu & Nướng..."
            required
          />
        </div>

        <div class="form-group">
          <label class="form-label">Mô tả nhóm món</label>
          <textarea
            v-model="newCatDesc"
            class="form-input"
            rows="2"
            placeholder="Ghi chú về phân loại món..."
          ></textarea>
        </div>

        <div v-if="weatherLabels.length > 0" class="form-group" style="margin-bottom: 0;">
          <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
            <label class="form-label" style="margin: 0;">
              Gắn vào nhãn thời tiết ({{ newCatLabelIds.length }}/{{ weatherLabels.length }})
            </label>
            <div style="display: inline-flex; gap: 6px;">
              <button
                type="button"
                class="btn btn-xs btn-secondary"
                @click="newCatLabelIds = weatherLabels.map((l) => l.label)"
              >
                Chọn tất cả
              </button>
              <button
                type="button"
                class="btn btn-xs btn-secondary"
                @click="newCatLabelIds = []"
              >
                Bỏ chọn
              </button>
            </div>
          </div>
          <div class="label-picker-grid">
            <label
              v-for="lbl in weatherLabels"
              :key="lbl.label"
              class="label-picker-item"
              :class="{ selected: newCatLabelIds.includes(lbl.label) }"
            >
              <input
                type="checkbox"
                :checked="newCatLabelIds.includes(lbl.label)"
                @change="toggleNewCatLabel(lbl.label)"
              />
              <span>{{ lbl.label }}. {{ lbl.name_vi }}</span>
            </label>
          </div>
          <p class="field-hint" style="margin-top: 6px; font-size: 12px; color: var(--mut);">
            Chọn các trạng thái thời tiết nên ưu tiên gợi ý nhóm món này (có thể bật/tắt lại sau).
          </p>
        </div>
      </form>

      <template #footer="{ close }">
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="newCatSaving"
          @click="close"
        >
          Hủy
        </button>
        <button
          type="submit"
          form="createCatForm"
          class="btn btn-primary"
          :disabled="newCatSaving"
        >
          {{ newCatSaving ? 'Đang tạo...' : 'Tạo nhóm món' }}
        </button>
      </template>
    </BaseModal>

    <!-- BaseModal: Sửa danh mục món -->
    <BaseModal
      v-model="showEditCatModal"
      :title="`Sửa nhóm món: ${editingCat?.name || ''}`"
      subtitle="Chỉnh sửa thông tin phân loại món dùng chung toàn hệ thống"
      max-width="460px"
      :prevent-close="editCatSaving"
      :dirty="isEditCatDirty"
    >
      <form id="editCatForm" novalidate @submit.prevent="handleEditCatSubmit">
        <div v-if="editCatError" class="alert alert-error" role="alert">
          {{ editCatError }}
        </div>
        <div class="form-group">
          <label class="form-label">Tên nhóm món ăn *</label>
          <input
            v-model="editCatName"
            type="text"
            class="form-input"
            :class="{ 'is-dirty-input': catDirtyMap.name }"
            placeholder="Ví dụ: Lẩu & Nướng, Đồ uống thanh nhiệt..."
            required
          />
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Thứ tự hiển thị</label>
            <input
              v-model.number="editCatDisplayOrder"
              type="number"
              class="form-input"
              :class="{ 'is-dirty-input': catDirtyMap.displayOrder }"
            />
          </div>
          <div class="form-group">
            <label class="form-label">Trạng thái hoạt động</label>
            <select v-model="editCatIsActive" class="form-input" :class="{ 'is-dirty-input': catDirtyMap.isActive }">
              <option :value="true">Hoạt động</option>
              <option :value="false">Tạm ẩn</option>
            </select>
          </div>
        </div>

        <div class="form-group">
          <label class="form-label">Mô tả nhóm món</label>
          <textarea
            v-model="editCatDesc"
            class="form-input"
            :class="{ 'is-dirty-input': catDirtyMap.desc }"
            rows="3"
            placeholder="Mô tả nhóm món ăn hoặc đối tượng phục vụ..."
          ></textarea>
        </div>

        <div v-if="catChangedLabels.length > 0" class="dirty-summary-bar">
          <b>Chưa lưu ({{ catChangedLabels.length }}):</b> {{ catChangedLabels.join(', ') }}
        </div>
      </form>

      <template #footer="{ close }">
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="editCatSaving"
          @click="close"
        >
          Hủy
        </button>
        <button
          type="submit"
          form="editCatForm"
          class="btn btn-primary"
          :disabled="editCatSaving"
        >
          {{ editCatSaving ? 'Đang lưu...' : 'Lưu thay đổi' }}
        </button>
      </template>
    </BaseModal>

    <!-- ConfirmDialog: Xóa danh mục hệ thống -->
    <ConfirmDialog
      v-model="showDeleteCatConfirm"
      title="Xác nhận xóa nhóm món hệ thống"
      :message="`Xác nhận xóa danh mục '${deletingCat?.name}'? Danh mục này đang gắn với ${deletingCat?.dish_count ?? 0} món ăn (các món ăn sẽ KHÔNG bị xóa mà chuyển về Chưa phân loại) và sẽ bị gỡ bỏ khỏi toàn bộ các kiểu thời tiết liên kết.`"
      confirm-text="Xóa nhóm món"
      cancel-text="Hủy"
      :danger="true"
      :loading="deleteCatLoading"
      @confirm="handleDeleteCatSubmit"
    />
  </div>
</template>

<style scoped src="../../assets/weather-rules-tab.css">
</style>

<style scoped>
.usage-guide-banner {
  margin-top: 10px;
  padding: 8px 12px;
  border-radius: 8px;
  background: var(--bg);
  border: 1px solid var(--line);
  font-size: 12.5px;
  color: var(--mut);
  line-height: 1.45;
}

.label-coverage-tag {
  font-size: 11.5px;
  color: var(--mut);
  background: var(--bg);
  border: 1px solid var(--line);
  border-radius: 999px;
  padding: 1px 7px;
  white-space: nowrap;
}

.label-picker-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px;
  max-height: 190px;
  overflow-y: auto;
  padding: 8px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--bg);
}

.label-picker-item {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  padding: 5px 8px;
  border-radius: 6px;
  border: 1px solid transparent;
  cursor: pointer;
  color: var(--ink);
  user-select: none;
}

.label-picker-item:hover {
  background: var(--card);
}

.label-picker-item.selected {
  background: var(--pri-s);
  color: var(--pri);
  border-color: var(--pri);
  font-weight: 500;
}
</style>
