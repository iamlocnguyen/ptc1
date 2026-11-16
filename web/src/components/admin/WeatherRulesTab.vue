<script setup lang="ts">
import { ref, computed, watch, nextTick } from 'vue';
import type { Weather, Category } from '../../types';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import PageHeader from '../common/PageHeader.vue';
import Chip from '../common/Chip.vue';
import BaseModal from '../common/BaseModal.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import SwitchToggle from '../common/SwitchToggle.vue';
import RowActionMenu from '../common/RowActionMenu.vue';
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
    globalCategories: Category[];
    selectedWeather: Weather | null;
    weatherCategoryIds: Set<number>;
    weatherLinkingMap?: Record<number, boolean>;
    loading: boolean;
    error?: string | null;
  }>(),
  {
    weatherLinkingMap: () => ({}),
    error: null,
  }
);

const emit = defineEmits<{
  (e: 'selectWeather', weather: Weather): void;
  (e: 'toggleCategory', category: Category): void;
  (e: 'weatherCreated', weather: Weather): void;
  (e: 'weatherUpdated', weather: Weather): void;
  (e: 'weatherDeleted', weatherId: number): void;
  (e: 'categoryCreated', category: Category): void;
  (e: 'categoryUpdated', category: Category): void;
  (e: 'categoryDeleted', categoryId: number): void;
  (e: 'refresh'): void;
  (e: 'retry'): void;
}>();

const { showToast } = useToast();

// Normalization function (toLowerCase FIRST, then normalize NFD, remove accents and Ä‘)
function normalizeText(str: string): string {
  if (!str) return '';
  return str
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/Ä‘/g, 'd')
    .trim();
}

function getSeasonLabel(season?: string | null): string {
  if (!season) return 'Quanh nÄƒm';
  const key = season.trim().toLowerCase();
  const map: Record<string, string> = {
    spring: 'MÃ¹a xuÃ¢n',
    summer: 'MÃ¹a hÃ¨',
    autumn: 'MÃ¹a thu',
    winter: 'MÃ¹a Ä‘Ã´ng',
    rainy: 'MÃ¹a mÆ°a',
    dry: 'MÃ¹a khÃ´',
    all: 'Quanh nÄƒm',
  };
  return map[key] || season;
}

function formatHour12h(hour?: number | null): string {
  if (hour == null || isNaN(hour)) return '';
  const suffix = hour < 12 ? 'AM' : 'PM';
  const h12 = hour % 12 || 12;
  return `${h12}:00 ${suffix}`;
}

// Master list search & season filter state (left pane)
const weatherSearchQuery = ref('');
const weatherSeasonFilter = ref('all');
const masterListScrollEl = ref<HTMLElement | null>(null);

const availableSeasons = computed(() => {
  const counts: Record<string, number> = {
    all: props.weathers.length,
  };
  for (const w of props.weathers) {
    const s = (w.season || 'all').toLowerCase();
    counts[s] = (counts[s] || 0) + 1;
  }
  return counts;
});

const filteredWeathers = computed(() => {
  const q = normalizeText(weatherSearchQuery.value);
  const s = weatherSeasonFilter.value;
  return props.weathers.filter((w) => {
    if (s !== 'all' && (w.season || '').toLowerCase() !== s.toLowerCase()) {
      return false;
    }
    if (!q) return true;
    const textTarget = normalizeText(
      `${w.name} ${w.code} ${w.hour_display || formatHour12h(w.hour)} ${getSeasonLabel(w.season)} ${w.description || ''} ${w.temperature ?? ''} ${w.humidity ?? ''} ${w.min_temp ?? ''} ${w.max_temp ?? ''}`
    );
    return textTarget.includes(q);
  });
});

// Master list pagination
const weatherCurrentPage = ref(1);
const weatherPageSize = ref(10);

const weatherTotalPages = computed(() =>
  Math.max(1, Math.ceil(filteredWeathers.value.length / weatherPageSize.value))
);

const pagedWeathers = computed(() => {
  const start = (weatherCurrentPage.value - 1) * weatherPageSize.value;
  return filteredWeathers.value.slice(start, start + weatherPageSize.value);
});

const weatherFromItem = computed(() =>
  filteredWeathers.value.length === 0
    ? 0
    : (weatherCurrentPage.value - 1) * weatherPageSize.value + 1
);

const weatherToItem = computed(() =>
  Math.min(
    weatherCurrentPage.value * weatherPageSize.value,
    filteredWeathers.value.length
  )
);

function setWeatherPage(p: number) {
  if (p >= 1 && p <= weatherTotalPages.value) {
    weatherCurrentPage.value = p;
    if (masterListScrollEl.value) {
      masterListScrollEl.value.scrollTop = 0;
    }
  }
}

watch([weatherSearchQuery, weatherSeasonFilter, weatherPageSize], () => {
  weatherCurrentPage.value = 1;
});

watch(weatherTotalPages, (max) => {
  if (weatherCurrentPage.value > max) {
    weatherCurrentPage.value = max;
  }
});

const isSelectedWeatherOnCurrentPage = computed(() => {
  if (!props.selectedWeather) return false;
  return pagedWeathers.value.some((w) => w.id === props.selectedWeather?.id);
});

function jumpToSelectedWeatherPage() {
  if (!props.selectedWeather) return;
  if (
    weatherSeasonFilter.value !== 'all' &&
    (props.selectedWeather.season || '').toLowerCase() !== weatherSeasonFilter.value.toLowerCase()
  ) {
    weatherSeasonFilter.value = 'all';
  }
  weatherSearchQuery.value = '';
  nextTick(() => {
    const idx = filteredWeathers.value.findIndex((w) => w.id === props.selectedWeather?.id);
    if (idx !== -1) {
      weatherCurrentPage.value = Math.floor(idx / weatherPageSize.value) + 1;
      nextTick(() => {
        const activeEl = masterListScrollEl.value?.querySelector('.li.on') as HTMLElement | null;
        if (activeEl) {
          activeEl.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
        }
      });
    }
  });
}

// Category search & filter (right pane)
const categorySearchQuery = ref('');
type CategoryFilterMode = 'all' | 'linked' | 'unlinked';
const categoryFilterMode = ref<CategoryFilterMode>('all');

const filteredCategories = computed(() => {
  const q = normalizeText(categorySearchQuery.value);
  const mode = categoryFilterMode.value;

  return props.globalCategories.filter((cat) => {
    // 1. Text filter
    if (q) {
      const targetText = normalizeText(`${cat.name} ${cat.description || ''}`);
      if (!targetText.includes(q)) return false;
    }

    // 2. Linked status filter
    const isLinked = props.weatherCategoryIds.has(cat.id);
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

// Number of categories linked to current weather
const linkedCount = computed(() => {
  let count = 0;
  for (const cat of props.globalCategories) {
    if (props.weatherCategoryIds.has(cat.id)) count++;
  }
  return count;
});

// ====================================================
// MODAL: Táº O KIá»‚U THá»œI TIáº¾T
// ====================================================
const showCreateWeatherModal = ref(false);
const newWeatherName = ref('');
const newWeatherCode = ref('');
const newWeatherSeason = ref('summer');
const newWeatherMinTemp = ref<number | null>(null);
const newWeatherMaxTemp = ref<number | null>(null);
const newWeatherMinHumidity = ref<number | null>(null);
const newWeatherMaxHumidity = ref<number | null>(null);
const newWeatherDesc = ref('');
const newWeatherSaving = ref(false);

function openCreateWeatherModal() {
  newWeatherName.value = '';
  newWeatherCode.value = '';
  newWeatherSeason.value = 'summer';
  newWeatherMinTemp.value = null;
  newWeatherMaxTemp.value = null;
  newWeatherMinHumidity.value = null;
  newWeatherMaxHumidity.value = null;
  newWeatherDesc.value = '';
  showCreateWeatherModal.value = true;
}

async function handleCreateWeatherSubmit() {
  if (!newWeatherName.value.trim() || !newWeatherCode.value.trim()) {
    showToast('TÃªn vÃ  mÃ£ Ä‘á»‹nh danh thá»i tiáº¿t khÃ´ng Ä‘Æ°á»£c Ä‘á»ƒ trá»‘ng');
    return;
  }

  if (
    newWeatherMinTemp.value != null &&
    newWeatherMaxTemp.value != null &&
    Number(newWeatherMinTemp.value) > Number(newWeatherMaxTemp.value)
  ) {
    showToast('Nhiá»‡t Ä‘á»™ tá»‘i thiá»ƒu khÃ´ng Ä‘Æ°á»£c lá»›n hÆ¡n nhiá»‡t Ä‘á»™ tá»‘i Ä‘a');
    return;
  }

  if (
    newWeatherMinHumidity.value != null &&
    newWeatherMaxHumidity.value != null &&
    Number(newWeatherMinHumidity.value) > Number(newWeatherMaxHumidity.value)
  ) {
    showToast('Äá»™ áº©m tá»‘i thiá»ƒu khÃ´ng Ä‘Æ°á»£c lá»›n hÆ¡n Ä‘á»™ áº©m tá»‘i Ä‘a');
    return;
  }

  if (
    (newWeatherMinHumidity.value != null && (Number(newWeatherMinHumidity.value) < 0 || Number(newWeatherMinHumidity.value) > 100)) ||
    (newWeatherMaxHumidity.value != null && (Number(newWeatherMaxHumidity.value) < 0 || Number(newWeatherMaxHumidity.value) > 100))
  ) {
    showToast('Äá»™ áº©m pháº£i náº±m trong khoáº£ng tá»« 0% Ä‘áº¿n 100%');
    return;
  }

  newWeatherSaving.value = true;
  try {
    const payload: Partial<Weather> = {
      name: newWeatherName.value.trim(),
      code: newWeatherCode.value.trim().toLowerCase(),
      season: newWeatherSeason.value || null,
      temperature: newWeatherMinTemp.value != null ? Number(newWeatherMinTemp.value) : null,
      humidity: newWeatherMinHumidity.value != null ? Number(newWeatherMinHumidity.value) : null,
      description: newWeatherDesc.value.trim() || null,
      is_active: true,
      condition: 'clear',
      icon: 'weather-partly-cloudy',
      sort_order: props.weathers.length + 1,
    };

    const created = await api.createWeather(payload);
    emit('weatherCreated', created);
    showToast(`ÄÃ£ thÃªm kiá»ƒu thá»i tiáº¿t "${created.name}" thÃ nh cÃ´ng!`);
    showCreateWeatherModal.value = false;
    weatherSeasonFilter.value = 'all';
    weatherSearchQuery.value = '';
    nextTick(() => {
      jumpToSelectedWeatherPage();
    });
  } catch (err: any) {
    showToast(err?.message || 'KhÃ´ng thá»ƒ táº¡o kiá»ƒu thá»i tiáº¿t');
  } finally {
    newWeatherSaving.value = false;
  }
}

// ====================================================
// MODAL: Sá»¬A KIá»‚U THá»œI TIáº¾T
// ====================================================
const showEditWeatherModal = ref(false);
const editingWeather = ref<Weather | null>(null);
const editWeatherName = ref('');
const editWeatherSeason = ref('summer');
const editWeatherMinTemp = ref<number | null>(null);
const editWeatherMaxTemp = ref<number | null>(null);
const editWeatherMinHumidity = ref<number | null>(null);
const editWeatherMaxHumidity = ref<number | null>(null);
const editWeatherDesc = ref('');
const editWeatherIsActive = ref(true);
const editWeatherSaving = ref(false);

function openEditWeatherModal(w: Weather) {
  editingWeather.value = w;
  editWeatherName.value = w.name;
  editWeatherSeason.value = w.season || 'summer';
  editWeatherMinTemp.value = w.temperature ?? w.min_temp ?? null;
  editWeatherMaxTemp.value = w.max_temp ?? null;
  editWeatherMinHumidity.value = w.humidity ?? w.min_humidity ?? null;
  editWeatherMaxHumidity.value = w.max_humidity ?? null;
  editWeatherDesc.value = w.description || '';
  editWeatherIsActive.value = w.is_active ?? true;
  showEditWeatherModal.value = true;
}

async function handleEditWeatherSubmit() {
  if (!editingWeather.value) return;
  if (!editWeatherName.value.trim()) {
    showToast('TÃªn kiá»ƒu thá»i tiáº¿t khÃ´ng Ä‘Æ°á»£c Ä‘á»ƒ trá»‘ng');
    return;
  }

  if (
    editWeatherMinTemp.value != null &&
    editWeatherMaxTemp.value != null &&
    Number(editWeatherMinTemp.value) > Number(editWeatherMaxTemp.value)
  ) {
    showToast('Nhiá»‡t Ä‘á»™ tá»‘i thiá»ƒu khÃ´ng Ä‘Æ°á»£c lá»›n hÆ¡n nhiá»‡t Ä‘á»™ tá»‘i Ä‘a');
    return;
  }

  if (
    editWeatherMinHumidity.value != null &&
    editWeatherMaxHumidity.value != null &&
    Number(editWeatherMinHumidity.value) > Number(editWeatherMaxHumidity.value)
  ) {
    showToast('Äá»™ áº©m tá»‘i thiá»ƒu khÃ´ng Ä‘Æ°á»£c lá»›n hÆ¡n Ä‘á»™ áº©m tá»‘i Ä‘a');
    return;
  }

  if (
    (editWeatherMinHumidity.value != null && (Number(editWeatherMinHumidity.value) < 0 || Number(editWeatherMinHumidity.value) > 100)) ||
    (editWeatherMaxHumidity.value != null && (Number(editWeatherMaxHumidity.value) < 0 || Number(editWeatherMaxHumidity.value) > 100))
  ) {
    showToast('Äá»™ áº©m pháº£i náº±m trong khoáº£ng tá»« 0% Ä‘áº¿n 100%');
    return;
  }

  editWeatherSaving.value = true;
  try {
    const payload: Partial<Weather> = {
      name: editWeatherName.value.trim(),
      season: editWeatherSeason.value || null,
      temperature: editWeatherMinTemp.value != null ? Number(editWeatherMinTemp.value) : null,
      humidity: editWeatherMinHumidity.value != null ? Number(editWeatherMinHumidity.value) : null,
      description: editWeatherDesc.value.trim() || null,
      is_active: editWeatherIsActive.value,
    };

    const updated = await api.updateWeather(editingWeather.value.id, payload);
    emit('weatherUpdated', updated);
    showToast(`ÄÃ£ cáº­p nháº­t kiá»ƒu thá»i tiáº¿t "${updated.name}"!`);
    showEditWeatherModal.value = false;
  } catch (err: any) {
    showToast(err?.message || 'KhÃ´ng thá»ƒ cáº­p nháº­t kiá»ƒu thá»i tiáº¿t');
  } finally {
    editWeatherSaving.value = false;
  }
}

// ====================================================
// CONFIRM: XÃ“A KIá»‚U THá»œI TIáº¾T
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
    emit('weatherDeleted', target.id);
    showToast(`ÄÃ£ xÃ³a kiá»ƒu thá»i tiáº¿t "${target.name}".`);
    showDeleteWeatherConfirm.value = false;
  } catch (err: any) {
    showToast(err?.message || 'KhÃ´ng thá»ƒ xÃ³a kiá»ƒu thá»i tiáº¿t');
  } finally {
    deleteWeatherLoading.value = false;
  }
}

// ====================================================
// MODAL: Táº O DANH Má»¤C Má»šI (GLOBAL CATEGORY)
// ====================================================
const showCreateCatModal = ref(false);
const newCatName = ref('');
const newCatDesc = ref('');
const newCatSaving = ref(false);


// ====================================================
// MODAL: Sá»¬A DANH Má»¤C (GLOBAL CATEGORY)
// ====================================================
const showEditCatModal = ref(false);
const editingCat = ref<Category | null>(null);
const editCatName = ref('');
const editCatDesc = ref('');
const editCatDisplayOrder = ref(0);
const editCatIsActive = ref(true);
const editCatSaving = ref(false);

function openEditCategoryModal(cat: Category) {
  editingCat.value = cat;
  editCatName.value = cat.name;
  editCatDesc.value = cat.description || '';
  editCatDisplayOrder.value = cat.display_order ?? 0;
  editCatIsActive.value = cat.is_active ?? true;
  showEditCatModal.value = true;
}

async function handleEditCatSubmit() {
  if (!editingCat.value) return;
  if (!editCatName.value.trim()) {
    showToast('TÃªn danh má»¥c khÃ´ng Ä‘Æ°á»£c Ä‘á»ƒ trá»‘ng');
    return;
  }

  editCatSaving.value = true;
  try {
    const payload = {
      name: editCatName.value.trim(),
      description: editCatDesc.value.trim() || undefined,
      display_order: Number(editCatDisplayOrder.value) || 0,
      is_active: editCatIsActive.value,
    };
    const updated = await api.updateCategory(editingCat.value.id, payload);
    emit('categoryUpdated', updated);
    showToast(`ÄÃ£ cáº­p nháº­t danh má»¥c "${updated.name}" thÃ nh cÃ´ng!`);
    showEditCatModal.value = false;
  } catch (err: any) {
    showToast(err?.message || 'KhÃ´ng thá»ƒ cáº­p nháº­t danh má»¥c');
  } finally {
    editCatSaving.value = false;
  }
}

// ====================================================
// CONFIRM: XÃ“A DANH Má»¤C (GLOBAL CATEGORY)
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
    showToast(`ÄÃ£ xÃ³a danh má»¥c "${target.name}".`);
    showDeleteCatConfirm.value = false;
  } catch (err: any) {
    showToast(err?.message || 'KhÃ´ng thá»ƒ xÃ³a danh má»¥c');
  } finally {
    deleteCatLoading.value = false;
  }
}

function openCreateCatModal() {
  newCatName.value = '';
  newCatDesc.value = '';
  showCreateCatModal.value = true;
}

async function handleCreateCatSubmit() {
  if (!newCatName.value.trim()) {
    showToast('TÃªn danh má»¥c khÃ´ng Ä‘Æ°á»£c Ä‘á»ƒ trá»‘ng');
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
    emit('categoryCreated', created);
    showToast(`ÄÃ£ táº¡o danh má»¥c "${created.name}" thÃ nh cÃ´ng!`);
    showCreateCatModal.value = false;
  } catch (err: any) {
    showToast(err?.message || 'KhÃ´ng thá»ƒ táº¡o danh má»¥c má»›i');
  } finally {
    newCatSaving.value = false;
  }
}
</script>

<template>
  <div class="weather-rules-tab">
    <PageHeader
      title="Luáº­t thá»i tiáº¿t &amp; Gá»£i Ã½ mÃ³n"
      subtitle="Thiáº¿t láº­p liÃªn káº¿t phÃ¢n nhÃ³m áº©m thá»±c Æ°u tiÃªn hiá»ƒn thá»‹ theo tá»«ng Ä‘iá»u kiá»‡n thá»i tiáº¿t"
    >
      <template #actions>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="loading"
          aria-label="LÃ m má»›i dá»¯ liá»‡u thá»i tiáº¿t"
          @click="emit('refresh')"
        >
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading }" />
          <span>LÃ m má»›i</span>
        </button>
        <button
          type="button"
          class="btn btn-secondary"
          aria-label="ThÃªm kiá»ƒu thá»i tiáº¿t má»›i"
          @click="openCreateWeatherModal"
        >
          <Plus class="btn-icon" />
          <span>Kiá»ƒu thá»i tiáº¿t</span>
        </button>
        <button
          type="button"
          class="btn btn-primary"
          aria-label="ThÃªm danh má»¥c mÃ³n má»›i"
          @click="openCreateCatModal"
        >
          <Plus class="btn-icon" />
          <span>ThÃªm nhÃ³m mÃ³n</span>
        </button>
      </template>
    </PageHeader>

    <!-- Master-Detail 2 Column Split Layout -->
    <div class="split">
      <!-- Cá»™t TrÃ¡i: Danh sÃ¡ch cÃ¡c kiá»ƒu thá»i tiáº¿t -->
      <div class="card master-pane">
        <label class="srch master-srch" aria-label="TÃ¬m kiá»ƒu thá»i tiáº¿t">
          <Search class="srch-icon" />
          <input
            v-model="weatherSearchQuery"
            type="text"
            placeholder="TÃ¬m theo tÃªn, mÃ£, mÃ´ táº£..."
          />
        </label>

        <!-- Lá»c theo mÃ¹a -->
        <div class="master-season-filter">
          <select
            v-model="weatherSeasonFilter"
            class="master-season-select"
            aria-label="Lá»c theo mÃ¹a"
          >
            <option value="all">Táº¥t cáº£ mÃ¹a ({{ props.weathers.length }})</option>
            <option value="spring">MÃ¹a xuÃ¢n ({{ availableSeasons['spring'] || 0 }})</option>
            <option value="summer">MÃ¹a hÃ¨ ({{ availableSeasons['summer'] || 0 }})</option>
            <option value="autumn">MÃ¹a thu ({{ availableSeasons['autumn'] || 0 }})</option>
            <option value="winter">MÃ¹a Ä‘Ã´ng ({{ availableSeasons['winter'] || 0 }})</option>
            <option v-if="availableSeasons['rainy']" value="rainy">MÃ¹a mÆ°a ({{ availableSeasons['rainy'] }})</option>
            <option v-if="availableSeasons['dry']" value="dry">MÃ¹a khÃ´ ({{ availableSeasons['dry'] }})</option>
          </select>
        </div>

        <!-- Chá»‰ dáº«n chuyá»ƒn trang náº¿u má»¥c Ä‘ang chá»n á»Ÿ trang khÃ¡c -->
        <div
          v-if="selectedWeather && !isSelectedWeatherOnCurrentPage"
          class="master-selected-hint"
          title="Báº¥m Ä‘á»ƒ chuyá»ƒn Ä‘áº¿n trang chá»©a kiá»ƒu thá»i tiáº¿t Ä‘ang chá»n"
          @click="jumpToSelectedWeatherPage"
        >
          <div class="hint-text">
            <span>Äang chá»n:</span>
            <b>{{ selectedWeather.name }}</b>
          </div>
          <span class="hint-jump">Äáº¿n trang â€º</span>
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
                <span v-if="!w.is_active" class="inactive-badge">Táº¡m áº©n</span>
              </div>
              <small>
                {{ getSeasonLabel(w.season) }}
                <span v-if="w.temperature != null">
                  Â· {{ w.temperature }}Â°C
                </span>
                <span v-else-if="w.min_temp != null && w.max_temp != null">
                  Â· {{ w.min_temp }}â€“{{ w.max_temp }}Â°C
                </span>
                <span v-if="w.humidity != null">
                  Â· {{ w.humidity }}%
                </span>
                <span v-else-if="w.min_humidity != null && w.max_humidity != null">
                  Â· {{ w.min_humidity }}â€“{{ w.max_humidity }}%
                </span>
                <span v-else-if="w.min_humidity != null">
                  Â· â‰¥{{ w.min_humidity }}%
                </span>
                <span v-else-if="w.max_humidity != null">
                  Â· â‰¤{{ w.max_humidity }}%
                </span>
              </small>
            </div>
          </button>

          <div v-if="filteredWeathers.length === 0" class="master-empty">
            KhÃ´ng tÃ¬m tháº¥y kiá»ƒu thá»i tiáº¿t phÃ¹ há»£p
          </div>
        </div>

        <!-- PhÃ¢n trang danh sÃ¡ch thá»i tiáº¿t -->
        <div v-if="filteredWeathers.length > 0" class="master-pg">
          <div class="master-pg-top">
            <span class="master-pg-info">
              {{ weatherFromItem }}â€“{{ weatherToItem }} / {{ filteredWeathers.length }}
            </span>
            <select
              v-model.number="weatherPageSize"
              class="master-pg-size"
              aria-label="Sá»‘ báº£n ghi má»—i trang"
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
              :disabled="weatherCurrentPage <= 1"
              aria-label="Trang trÆ°á»›c"
              @click="setWeatherPage(weatherCurrentPage - 1)"
            >
              â€¹
            </button>

            <select
              v-model.number="weatherCurrentPage"
              class="master-pg-select"
              aria-label="Chá»n trang"
            >
              <option v-for="p in weatherTotalPages" :key="p" :value="p">
                Trang {{ p }} / {{ weatherTotalPages }}
              </option>
            </select>

            <button
              type="button"
              class="master-pg-btn"
              :disabled="weatherCurrentPage >= weatherTotalPages"
              aria-label="Trang sau"
              @click="setWeatherPage(weatherCurrentPage + 1)"
            >
              â€º
            </button>
          </div>
        </div>
      </div>

      <!-- Cá»™t Pháº£i: ThÃ´ng tin chi tiáº¿t & danh má»¥c liÃªn káº¿t -->
      <div class="card detail-pane">
        <!-- Error State -->
        <div v-if="error" class="error-detail-state">
          <p>{{ error }}</p>
          <button type="button" class="btn btn-secondary btn-sm" @click="emit('retry')">
            <RefreshCw class="btn-icon" /> Thá»­ láº¡i
          </button>
        </div>

        <!-- Empty Guide if no weather is selected -->
        <div v-else-if="!selectedWeather" class="empty-detail-guide">
          <CloudSun class="guide-icon" />
          <h4>ChÆ°a chá»n kiá»ƒu thá»i tiáº¿t</h4>
          <p>Vui lÃ²ng chá»n má»™t kiá»ƒu thá»i tiáº¿t á»Ÿ cá»™t bÃªn trÃ¡i Ä‘á»ƒ quáº£n lÃ½ cÃ¡c danh má»¥c gá»£i Ã½.</p>
        </div>

        <!-- Weather detail content -->
        <div v-else class="detail-container">
          <!-- Header thá»i tiáº¿t Ä‘ang chá»n -->
          <div class="pad detail-header">
            <div class="header-top-row">
              <div class="detail-titles">
                <h3>{{ selectedWeather.name }}</h3>
                <p class="weather-desc">
                  {{ selectedWeather.description || 'ChÆ°a cÃ³ ghi chÃº mÃ´ táº£ cho kiá»ƒu thá»i tiáº¿t nÃ y.' }}
                </p>
              </div>

              <!-- Action buttons -->
              <div class="weather-header-actions">
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  aria-label="Chá»‰nh sá»­a kiá»ƒu thá»i tiáº¿t"
                  @click="openEditWeatherModal(selectedWeather)"
                >
                  <Edit class="btn-icon" />
                  <span>Sá»­a</span>
                </button>
                <button
                  type="button"
                  class="btn btn-secondary btn-sm danger-btn"
                  aria-label="XÃ³a kiá»ƒu thá»i tiáº¿t"
                  @click="confirmDeleteWeather(selectedWeather)"
                >
                  <Trash2 class="btn-icon" />
                  <span>XÃ³a</span>
                </button>
              </div>
            </div>

            <!-- Meta details row -->
            <div class="meta-row">
              <span class="meta-item">
                MÃ£: <b>{{ selectedWeather.code }}</b>
              </span>
              <span v-if="selectedWeather.hour_display || selectedWeather.hour != null" class="meta-item">
                <Clock class="inline-icon" />
                Khung giá»: <b>{{ selectedWeather.hour_display || formatHour12h(selectedWeather.hour) }}</b>
              </span>
              <span class="meta-item">
                MÃ¹a: <b>{{ getSeasonLabel(selectedWeather.season) }}</b>
              </span>
              <span v-if="selectedWeather.temperature != null" class="meta-item">
                <Thermometer class="inline-icon" />
                Nhiá»‡t Ä‘á»™: <b>{{ selectedWeather.temperature }}Â°C</b>
              </span>
              <span v-else-if="selectedWeather.min_temp != null && selectedWeather.max_temp != null" class="meta-item">
                <Thermometer class="inline-icon" />
                Nhiá»‡t Ä‘á»™: <b>{{ selectedWeather.min_temp }}Â°C â€“ {{ selectedWeather.max_temp }}Â°C</b>
              </span>
              <span v-if="selectedWeather.humidity != null" class="meta-item">
                Äá»™ áº©m: <b>{{ selectedWeather.humidity }}%</b>
              </span>
              <span v-else-if="selectedWeather.min_humidity != null && selectedWeather.max_humidity != null" class="meta-item">
                Äá»™ áº©m: <b>{{ selectedWeather.min_humidity }}% â€“ {{ selectedWeather.max_humidity }}%</b>
              </span>
              <span v-else-if="selectedWeather.min_humidity != null" class="meta-item">
                Äá»™ áº©m: <b>â‰¥{{ selectedWeather.min_humidity }}%</b>
              </span>
              <span v-else-if="selectedWeather.max_humidity != null" class="meta-item">
                Äá»™ áº©m: <b>â‰¤{{ selectedWeather.max_humidity }}%</b>
              </span>
              <span class="meta-item">
                <Layers class="inline-icon" />
                Äang gá»£i Ã½: <b>{{ linkedCount }}/{{ globalCategories.length }}</b> nhÃ³m mÃ³n
              </span>
            </div>
          </div>

          <!-- Category filter & search toolbar -->
          <div class="category-toolbar">
            <label class="srch cat-srch" aria-label="TÃ¬m nhÃ³m mÃ³n">
              <Search class="srch-icon" />
              <input
                v-model="categorySearchQuery"
                type="text"
                placeholder="Lá»c nhÃ³m mÃ³n Äƒn..."
              />
            </label>

            <!-- Segmented filter: Táº¥t cáº£ / Äang gá»£i Ã½ / ChÆ°a gá»£i Ã½ -->
            <div class="seg" role="group" aria-label="Lá»c tráº¡ng thÃ¡i gá»£i Ã½ danh má»¥c">
              <button
                type="button"
                :class="{ on: categoryFilterMode === 'all' }"
                @click="categoryFilterMode = 'all'"
              >
                Táº¥t cáº£ ({{ globalCategories.length }})
              </button>
              <button
                type="button"
                :class="{ on: categoryFilterMode === 'linked' }"
                @click="categoryFilterMode = 'linked'"
              >
                Äang gá»£i Ã½ ({{ linkedCount }})
              </button>
              <button
                type="button"
                :class="{ on: categoryFilterMode === 'unlinked' }"
                @click="categoryFilterMode = 'unlinked'"
              >
                ChÆ°a gá»£i Ã½ ({{ globalCategories.length - linkedCount }})
              </button>
            </div>
          </div>

          <!-- Category rules list -->
          <div class="rules-list">
            <div
              v-for="cat in filteredCategories"
              :key="cat.id"
              class="rule-row"
              :class="{ 'is-active-rule': weatherCategoryIds.has(cat.id) }"
            >
              <div class="rule-content">
                <div class="rule-title-row">
                  <b class="rule-name">{{ cat.name }}</b>
                  <Chip v-if="weatherCategoryIds.has(cat.id)" variant="ok">
                    Æ¯u tiÃªn gá»£i Ã½
                  </Chip>
                </div>
                <small class="rule-desc">
                  {{ cat.description || 'ChÆ°a cáº­p nháº­t mÃ´ táº£ danh má»¥c mÃ³n' }}
                </small>
              </div>

              <!-- Action controls: SwitchToggle & RowActionMenu -->
              <div class="rule-actions">
                <SwitchToggle
                  :model-value="weatherCategoryIds.has(cat.id)"
                  :loading="!!weatherLinkingMap[cat.id]"
                  :aria-label="`Gá»£i Ã½ danh má»¥c ${cat.name}`"
                  @change="emit('toggleCategory', cat)"
                />
                <RowActionMenu :aria-label="`TÃ¹y chá»n danh má»¥c ${cat.name}`">
                  <button type="button" @click="openEditCategoryModal(cat)">
                    <Edit class="menu-item-icon" />
                    <span>Sá»­a nhÃ³m mÃ³n</span>
                  </button>
                  <hr />
                  <button type="button" class="danger-action" @click="confirmDeleteCategory(cat)">
                    <Trash2 class="menu-item-icon" />
                    <span>XÃ³a nhÃ³m mÃ³n</span>
                  </button>
                </RowActionMenu>
              </div>
            </div>

            <div v-if="filteredCategories.length === 0" class="empty-rules">
              <p>KhÃ´ng cÃ³ danh má»¥c nÃ o khá»›p vá»›i bá»™ lá»c.</p>
              <button
                type="button"
                class="btn btn-secondary btn-sm"
                @click="categorySearchQuery = ''; categoryFilterMode = 'all'"
              >
                Äáº·t láº¡i bá»™ lá»c
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>

    <!-- BaseModal: ThÃªm kiá»ƒu thá»i tiáº¿t -->
    <BaseModal
      v-model="showCreateWeatherModal"
      title="ThÃªm kiá»ƒu thá»i tiáº¿t má»›i"
      subtitle="Thiáº¿t láº­p Ä‘iá»u kiá»‡n khÃ­ háº­u vÃ  ngÆ°á»¡ng nhiá»‡t Ä‘á»™ phá»¥c vá»¥ gá»£i Ã½ mÃ³n"
      max-width="500px"
      :prevent-close="newWeatherSaving"
    >
      <form id="createWeatherForm" @submit.prevent="handleCreateWeatherSubmit">
        <div class="form-group">
          <label class="form-label">TÃªn kiá»ƒu thá»i tiáº¿t *</label>
          <input
            v-model="newWeatherName"
            type="text"
            class="form-input"
            placeholder="VÃ­ dá»¥: Náº¯ng nÃ³ng gay gáº¯t"
            required
          />
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">MÃ£ Ä‘á»‹nh danh (code) *</label>
            <input
              v-model="newWeatherCode"
              type="text"
              class="form-input"
              placeholder="VÃ­ dá»¥: hot, rainy, stormy..."
              required
            />
          </div>

          <div class="form-group">
            <label class="form-label">MÃ¹a Ã¡p dá»¥ng</label>
            <select v-model="newWeatherSeason" class="form-input">
              <option value="summer">MÃ¹a hÃ¨</option>
              <option value="winter">MÃ¹a Ä‘Ã´ng</option>
              <option value="autumn">MÃ¹a thu</option>
              <option value="spring">MÃ¹a xuÃ¢n</option>
              <option value="rainy">MÃ¹a mÆ°a</option>
              <option value="dry">MÃ¹a khÃ´</option>
              <option value="all">Quanh nÄƒm</option>
            </select>
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Nhiá»‡t Ä‘á»™ tá»‘i thiá»ƒu (Â°C)</label>
            <input
              v-model.number="newWeatherMinTemp"
              type="number"
              step="1"
              class="form-input"
              placeholder="VD: 25"
            />
          </div>
          <div class="form-group">
            <label class="form-label">Nhiá»‡t Ä‘á»™ tá»‘i Ä‘a (Â°C)</label>
            <input
              v-model.number="newWeatherMaxTemp"
              type="number"
              step="1"
              class="form-input"
              placeholder="VD: 38"
            />
          </div>
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Äá»™ áº©m tá»‘i thiá»ƒu (%)</label>
            <input
              v-model.number="newWeatherMinHumidity"
              type="number"
              min="0"
              max="100"
              step="1"
              class="form-input"
              placeholder="VD: 60"
            />
          </div>
          <div class="form-group">
            <label class="form-label">Äá»™ áº©m tá»‘i Ä‘a (%)</label>
            <input
              v-model.number="newWeatherMaxHumidity"
              type="number"
              min="0"
              max="100"
              step="1"
              class="form-input"
              placeholder="VD: 85"
            />
          </div>
        </div>
        </div>

        <div class="form-group">
          <label class="form-label">MÃ´ táº£ Ä‘iá»u kiá»‡n &amp; Gá»£i Ã½ kháº©u vá»‹</label>
          <textarea
            v-model="newWeatherDesc"
            class="form-input"
            rows="2"
            placeholder="Nhiá»‡t Ä‘á»™ cao, oi bá»©c, thÃ­ch há»£p mÃ³n mÃ¡t, giáº£i nhiá»‡t..."
          ></textarea>
        </div>
      </form>

      <template #footer>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="newWeatherSaving"
          @click="showCreateWeatherModal = false"
        >
          Há»§y
        </button>
        <button
          type="submit"
          form="createWeatherForm"
          class="btn btn-primary"
          :disabled="newWeatherSaving"
        >
          {{ newWeatherSaving ? 'Äang táº¡o...' : 'Táº¡o kiá»ƒu thá»i tiáº¿t' }}
        </button>
      </template>
    </BaseModal>

    <!-- BaseModal: Sá»­a kiá»ƒu thá»i tiáº¿t -->
    <BaseModal
      v-model="showEditWeatherModal"
      :title="`Sá»­a thá»i tiáº¿t: ${editingWeather?.name || ''}`"
      subtitle="Cáº­p nháº­t thÃ´ng sá»‘ nhiá»‡t Ä‘á»™ vÃ  mÃ´ táº£ Ä‘iá»u kiá»‡n thá»i tiáº¿t"
      max-width="500px"
      :prevent-close="editWeatherSaving"
    >
      <form id="editWeatherForm" @submit.prevent="handleEditWeatherSubmit">
        <div class="form-group">
          <label class="form-label">TÃªn kiá»ƒu thá»i tiáº¿t *</label>
          <input
            v-model="editWeatherName"
            type="text"
            class="form-input"
            required
          />
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">MÃ¹a Ã¡p dá»¥ng</label>
            <select v-model="editWeatherSeason" class="form-input">
              <option value="summer">MÃ¹a hÃ¨</option>
              <option value="winter">MÃ¹a Ä‘Ã´ng</option>
              <option value="autumn">MÃ¹a thu</option>
              <option value="spring">MÃ¹a xuÃ¢n</option>
              <option value="rainy">MÃ¹a mÆ°a</option>
              <option value="dry">MÃ¹a khÃ´</option>
              <option value="all">Quanh nÄƒm</option>
            </select>
          </div>

          <div class="form-group">
            <label class="form-label">Tráº¡ng thÃ¡i hoáº¡t Ä‘á»™ng</label>
            <select v-model="editWeatherIsActive" class="form-input">
              <option :value="true">Hoáº¡t Ä‘á»™ng</option>
              <option :value="false">Táº¡m áº©n</option>
            </select>
          </div>
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Nhiá»‡t Ä‘á»™ tá»‘i thiá»ƒu (Â°C)</label>
            <input
              v-model.number="editWeatherMinTemp"
              type="number"
              step="1"
              class="form-input"
            />
          </div>
          <div class="form-group">
            <label class="form-label">Nhiá»‡t Ä‘á»™ tá»‘i Ä‘a (Â°C)</label>
            <input
              v-model.number="editWeatherMaxTemp"
              type="number"
              step="1"
              class="form-input"
            />
          </div>
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Äá»™ áº©m tá»‘i thiá»ƒu (%)</label>
            <input
              v-model.number="editWeatherMinHumidity"
              type="number"
              min="0"
              max="100"
              step="1"
              class="form-input"
              placeholder="VD: 60"
            />
          </div>
          <div class="form-group">
            <label class="form-label">Äá»™ áº©m tá»‘i Ä‘a (%)</label>
            <input
              v-model.number="editWeatherMaxHumidity"
              type="number"
              min="0"
              max="100"
              step="1"
              class="form-input"
              placeholder="VD: 85"
            />
          </div>
        </div>
        </div>

        <div class="form-group">
          <label class="form-label">MÃ´ táº£ Ä‘iá»u kiá»‡n &amp; Gá»£i Ã½ kháº©u vá»‹</label>
          <textarea
            v-model="editWeatherDesc"
            class="form-input"
            rows="2"
          ></textarea>
        </div>
      </form>

      <template #footer>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="editWeatherSaving"
          @click="showEditWeatherModal = false"
        >
          Há»§y
        </button>
        <button
          type="submit"
          form="editWeatherForm"
          class="btn btn-primary"
          :disabled="editWeatherSaving"
        >
          {{ editWeatherSaving ? 'Äang lÆ°u...' : 'LÆ°u thay Ä‘á»•i' }}
        </button>
      </template>
    </BaseModal>

    <!-- ConfirmDialog: XÃ³a kiá»ƒu thá»i tiáº¿t -->
    <ConfirmDialog
      v-model="showDeleteWeatherConfirm"
      title="XÃ¡c nháº­n xÃ³a kiá»ƒu thá»i tiáº¿t"
      :message="`Báº¡n cÃ³ cháº¯c cháº¯n muá»‘n xÃ³a kiá»ƒu thá»i tiáº¿t '${deletingWeather?.name}'? ToÃ n bá»™ cÃ¡c liÃªn káº¿t danh má»¥c vá»›i kiá»ƒu thá»i tiáº¿t nÃ y cÅ©ng sáº½ bá»‹ xÃ³a khá»i há»‡ thá»‘ng.`"
      confirm-text="XÃ³a thá»i tiáº¿t"
      cancel-text="Há»§y"
      :danger="true"
      :loading="deleteWeatherLoading"
      @confirm="handleDeleteWeatherSubmit"
    />

    <!-- BaseModal: ThÃªm danh má»¥c há»‡ thá»‘ng má»›i -->
    <BaseModal
      v-model="showCreateCatModal"
      title="ThÃªm nhÃ³m mÃ³n má»›i"
      subtitle="Táº¡o nhÃ³m mÃ³n Äƒn chung cho toÃ n há»‡ thá»‘ng Ä‘á»ƒ liÃªn káº¿t gá»£i Ã½ theo thá»i tiáº¿t"
      max-width="440px"
      :prevent-close="newCatSaving"
    >
      <form id="createCatForm" @submit.prevent="handleCreateCatSubmit">
        <div class="form-group">
          <label class="form-label">TÃªn nhÃ³m mÃ³n *</label>
          <input
            v-model="newCatName"
            type="text"
            class="form-input"
            placeholder="VÃ­ dá»¥: Äá»“ uá»‘ng giáº£i nhiá»‡t, Láº©u & NÆ°á»›ng..."
            required
          />
        </div>

        <div class="form-group">
          <label class="form-label">MÃ´ táº£ nhÃ³m mÃ³n</label>
          <textarea
            v-model="newCatDesc"
            class="form-input"
            rows="2"
            placeholder="Ghi chÃº vá» phÃ¢n loáº¡i mÃ³n..."
          ></textarea>
        </div>
      </form>

      <template #footer>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="newCatSaving"
          @click="showCreateCatModal = false"
        >
          Há»§y
        </button>
        <button
          type="submit"
          form="createCatForm"
          class="btn btn-primary"
          :disabled="newCatSaving"
        >
          {{ newCatSaving ? 'Äang táº¡o...' : 'Táº¡o nhÃ³m mÃ³n' }}
        </button>
      </template>
    </BaseModal>

    <!-- BaseModal: Sá»­a danh má»¥c mÃ³n -->
    <BaseModal
      v-model="showEditCatModal"
      :title="`Sá»­a nhÃ³m mÃ³n: ${editingCat?.name || ''}`"
      subtitle="Chá»‰nh sá»­a thÃ´ng tin phÃ¢n loáº¡i mÃ³n dÃ¹ng chung toÃ n há»‡ thá»‘ng"
      max-width="460px"
      :close-on-backdrop="false"
      :prevent-close="editCatSaving"
    >
      <form id="editCatForm" @submit.prevent="handleEditCatSubmit">
        <div class="form-group">
          <label class="form-label">TÃªn nhÃ³m mÃ³n Äƒn *</label>
          <input
            v-model="editCatName"
            type="text"
            class="form-input"
            placeholder="VÃ­ dá»¥: Láº©u & NÆ°á»›ng, Äá»“ uá»‘ng thanh nhiá»‡t..."
            required
          />
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Thá»© tá»± hiá»ƒn thá»‹</label>
            <input
              v-model.number="editCatDisplayOrder"
              type="number"
              class="form-input"
            />
          </div>
          <div class="form-group">
            <label class="form-label">Tráº¡ng thÃ¡i hoáº¡t Ä‘á»™ng</label>
            <select v-model="editCatIsActive" class="form-input">
              <option :value="true">Hoáº¡t Ä‘á»™ng</option>
              <option :value="false">Táº¡m áº©n</option>
            </select>
          </div>
        </div>

        <div class="form-group">
          <label class="form-label">MÃ´ táº£ nhÃ³m mÃ³n</label>
          <textarea
            v-model="editCatDesc"
            class="form-input"
            rows="3"
            placeholder="MÃ´ táº£ nhÃ³m mÃ³n Äƒn hoáº·c Ä‘á»‘i tÆ°á»£ng phá»¥c vá»¥..."
          ></textarea>
        </div>
      </form>

      <template #footer>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="editCatSaving"
          @click="showEditCatModal = false"
        >
          Há»§y
        </button>
        <button
          type="submit"
          form="editCatForm"
          class="btn btn-primary"
          :disabled="editCatSaving"
        >
          {{ editCatSaving ? 'Äang lÆ°u...' : 'LÆ°u thay Ä‘á»•i' }}
        </button>
      </template>
    </BaseModal>

    <!-- ConfirmDialog: XÃ³a danh má»¥c há»‡ thá»‘ng -->
    <ConfirmDialog
      v-model="showDeleteCatConfirm"
      title="XÃ¡c nháº­n xÃ³a nhÃ³m mÃ³n há»‡ thá»‘ng"
      :message="`XÃ¡c nháº­n xÃ³a danh má»¥c '${deletingCat?.name}'? Danh má»¥c nÃ y Ä‘ang gáº¯n vá»›i ${deletingCat?.dish_count ?? 0} mÃ³n Äƒn (cÃ¡c mÃ³n Äƒn sáº½ KHÃ”NG bá»‹ xÃ³a mÃ  chuyá»ƒn vá» ChÆ°a phÃ¢n loáº¡i) vÃ  sáº½ bá»‹ gá»¡ bá» khá»i toÃ n bá»™ cÃ¡c kiá»ƒu thá»i tiáº¿t liÃªn káº¿t.`"
      confirm-text="XÃ³a nhÃ³m mÃ³n"
      cancel-text="Há»§y"
      :danger="true"
      :loading="deleteCatLoading"
      @confirm="handleDeleteCatSubmit"
    />
  </div>
</template>

<style scoped src="../../assets/weather-rules-tab.css">
</style>
