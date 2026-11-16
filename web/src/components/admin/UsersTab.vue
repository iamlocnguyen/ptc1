<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue';
import type { AdminUser, UserProfile, Category, FavouriteDish } from '../../types';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import PageHeader from '../common/PageHeader.vue';
import DataTable from '../common/DataTable.vue';
import Chip from '../common/Chip.vue';
import BaseModal from '../common/BaseModal.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import {
  Search,
  RefreshCw,
  Eye,
  User,
  Activity,
  Heart,
  ShieldAlert,
  UtensilsCrossed,
  Edit,
  Trash2,
} from 'lucide-vue-next';

const props = withDefaults(
  defineProps<{
    users: AdminUser[];
    categories?: Category[];
    loading: boolean;
    error?: string | null;
  }>(),
  {
    categories: () => [],
    error: null,
  }
);

const emit = defineEmits<{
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

// Format local date: dd/MM/yyyy HH:mm (day first, time after, local browser time, never UTC)
function formatLocalDateTime(dateStr?: string | null): string {
  if (!dateStr) return 'â€”';
  try {
    const d = new Date(dateStr);
    if (isNaN(d.getTime())) return dateStr;
    const pad = (n: number) => String(n).padStart(2, '0');
    const day = pad(d.getDate());
    const month = pad(d.getMonth() + 1);
    const year = d.getFullYear();
    const hours = pad(d.getHours());
    const minutes = pad(d.getMinutes());
    return `${day}/${month}/${year} ${hours}:${minutes}`;
  } catch {
    return dateStr;
  }
}

// ====================================================
// LABEL MAPPINGS
// ====================================================
const TARGET_GOAL_MAP: Record<string, string> = {
  maintain: 'Duy trÃ¬ vÃ³c dÃ¡ng',
  lose_weight: 'Giáº£m cÃ¢n',
  gain_muscle: 'TÄƒng cÆ¡',
  eat_healthy: 'Ä‚n lÃ nh máº¡nh',
};

const DIETARY_MAP: Record<string, string> = {
  clean_eating: 'Clean eating',
  vegetarian: 'Ä‚n chay',
  vegan: 'Thuáº§n chay',
  low_carb: 'Low carb',
  keto: 'Keto',
};

const GENDER_MAP: Record<string, string> = {
  male: 'Nam',
  female: 'Ná»¯',
  other: 'KhÃ¡c',
};

const ACTIVITY_LEVEL_MAP: Record<string, string> = {
  sedentary: 'Ãt váº­n Ä‘á»™ng',
  light: 'Váº­n Ä‘á»™ng nháº¹',
  moderate: 'Váº­n Ä‘á»™ng vá»«a',
  active: 'NÄƒng Ä‘á»™ng',
  very_active: 'Ráº¥t nÄƒng Ä‘á»™ng',
};

const SPICY_MAP: Record<string, string> = {
  none: 'KhÃ´ng Äƒn cay',
  mild: 'Cay nháº¹',
  medium: 'Cay vá»«a',
  hot: 'Cay nhiá»u',
};

const BUDGET_MAP: Record<string, string> = {
  budget: 'Tiáº¿t kiá»‡m',
  moderate: 'Vá»«a pháº£i',
  premium: 'Cao cáº¥p',
};

const BMI_CATEGORY_MAP: Record<string, string> = {
  underweight: 'Thiáº¿u cÃ¢n / Gáº§y',
  normal: 'BÃ¬nh thÆ°á»ng',
  overweight: 'Thá»«a cÃ¢n',
  obese: 'BÃ©o phÃ¬',
};

// Map favorite category IDs to category names
const categoryMap = computed(() => {
  const map = new Map<number, string>();
  for (const c of props.categories) {
    map.set(c.id, c.name);
  }
  return map;
});

// ====================================================
// PROFILE CACHING & FETCHING
// ====================================================
const profileCache = new Map<number, UserProfile | null>();
const profileLoadingMap = ref<Record<number, boolean>>({});
const profileErrorMap = ref<Record<number, boolean>>({});
const isPreloadingProfiles = ref(false);

// Request sequence ID to prevent race conditions when changing pages/filters rapidly
let currentUsersPageReqId = 0;

interface UserChipItem {
  key: string;
  label: string;
  variant: 'ok' | 'default' | 'warn';
  group: 'goal' | 'diet' | 'allergy';
}

// Generate chip list for a user profile
function getUserChips(userId: number): UserChipItem[] {
  const p = profileCache.get(userId);
  if (!p) return [];

  const chips: UserChipItem[] = [];

  // 1. Target Goal (variant ok)
  if (p.target_goal) {
    chips.push({
      key: `goal_${p.target_goal}`,
      label: TARGET_GOAL_MAP[p.target_goal] || p.target_goal,
      variant: 'ok',
      group: 'goal',
    });
  }

  // 2. Dietary Preferences (variant default)
  if (Array.isArray(p.dietary_preferences)) {
    for (const d of p.dietary_preferences) {
      if (d) {
        chips.push({
          key: `diet_${d}`,
          label: DIETARY_MAP[d] || d,
          variant: 'default',
          group: 'diet',
        });
      }
    }
  }

  // 3. Allergies (variant warn)
  if (Array.isArray(p.allergies)) {
    for (const a of p.allergies) {
      if (a) {
        chips.push({
          key: `allergy_${a}`,
          label: a,
          variant: 'warn',
          group: 'allergy',
        });
      }
    }
  }

  return chips;
}

// Fetch single user profile
async function fetchSingleProfile(userId: number): Promise<UserProfile | null> {
  if (profileCache.has(userId)) {
    return profileCache.get(userId) || null;
  }
  try {
    profileLoadingMap.value[userId] = true;
    profileErrorMap.value[userId] = false;
    const p = await api.getUserProfile(userId);
    profileCache.set(userId, p);
    return p;
  } catch (err: any) {
    if (err?.status === 404) {
      profileCache.set(userId, null);
    } else {
      profileErrorMap.value[userId] = true;
    }
    return null;
  } finally {
    profileLoadingMap.value[userId] = false;
  }
}

// Preload all users' profiles in background if total users <= 100
async function preloadProfilesIfNeeded() {
  if (props.users.length > 100 || props.users.length === 0) return;
  const missing = props.users.filter((u) => !profileCache.has(u.id));
  if (missing.length === 0) return;

  isPreloadingProfiles.value = true;
  const concurrency = 6;
  for (let i = 0; i < missing.length; i += concurrency) {
    const chunk = missing.slice(i, i + concurrency);
    await Promise.allSettled(chunk.map((u) => fetchSingleProfile(u.id)));
  }
  isPreloadingProfiles.value = false;
}

// ====================================================
// SEARCH & DYNAMIC FILTER CHIPS
// ====================================================
const searchQuery = ref('');
const selectedFilterChip = ref<string | null>(null);
const currentPage = ref(1);
const pageSize = 10;

// Dynamic chips computed from loaded profile cache (only items with >= 1 user)
const dynamicFilterChips = computed(() => {
  if (props.users.length > 100) return [];
  const map = new Map<string, { label: string; variant: 'ok' | 'default' | 'warn'; count: number }>();

  for (const u of props.users) {
    const chips = getUserChips(u.id);
    for (const c of chips) {
      const existing = map.get(c.label);
      if (existing) {
        existing.count++;
      } else {
        map.set(c.label, { label: c.label, variant: c.variant, count: 1 });
      }
    }
  }

  return Array.from(map.values()).sort((a, b) => b.count - a.count || a.label.localeCompare(b.label));
});

function toggleFilterChip(label: string) {
  if (selectedFilterChip.value === label) {
    selectedFilterChip.value = null;
  } else {
    selectedFilterChip.value = label;
  }
  currentPage.value = 1;
}

function handleResetFilters() {
  searchQuery.value = '';
  selectedFilterChip.value = null;
  currentPage.value = 1;
}

// Reset page to 1 when search query changes
watch(searchQuery, () => {
  currentPage.value = 1;
});

// Filter users list based on unaccented search and single-select filter chip
const filteredUsers = computed(() => {
  const q = normalizeText(searchQuery.value);
  const activeChip = selectedFilterChip.value;

  return props.users.filter((u) => {
    // 1. Text Search (email and full_name, unaccented with Ä‘/Ä handling)
    if (q) {
      const targetText = normalizeText(`${u.email} ${u.full_name || ''}`);
      if (!targetText.includes(q)) return false;
    }

    // 2. Chip Filter (target_goal, dietary_preferences, allergies)
    if (activeChip) {
      const chips = getUserChips(u.id);
      if (!chips.some((c) => c.label === activeChip)) {
        return false;
      }
    }

    return true;
  });
});

// Sliced users for current page
const pagedUsers = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredUsers.value.slice(start, start + pageSize);
});

// Fetch profiles for the current page users
async function fetchProfilesForPage() {
  const currentItems = pagedUsers.value;
  if (currentItems.length === 0) return;

  const missing = currentItems.filter((u) => !profileCache.has(u.id));
  if (missing.length === 0) return;

  const reqId = ++currentUsersPageReqId;

  for (const u of missing) {
    profileLoadingMap.value[u.id] = true;
    profileErrorMap.value[u.id] = false;
  }

  const results = await Promise.allSettled(
    missing.map(async (u) => {
      try {
        const p = await api.getUserProfile(u.id);
        return { userId: u.id, profile: p, error: false };
      } catch (err: any) {
        return { userId: u.id, profile: null, error: err?.status !== 404 };
      }
    })
  );

  if (reqId !== currentUsersPageReqId) return;

  for (const res of results) {
    if (res.status === 'fulfilled') {
      const { userId, profile, error } = res.value;
      profileCache.set(userId, profile);
      profileLoadingMap.value[userId] = false;
      if (error) profileErrorMap.value[userId] = true;
    }
  }
}

// Watch paged users to trigger profile fetching
watch(pagedUsers, () => {
  fetchProfilesForPage();
}, { immediate: true });

// Background preload when users prop changes or tab mounts
watch(() => props.users, () => {
  preloadProfilesIfNeeded();
}, { immediate: true });

onMounted(() => {
  preloadProfilesIfNeeded();
});

// ====================================================
// REFRESH ACTION
// ====================================================
const refreshing = ref(false);

async function handleRefreshClick() {
  refreshing.value = true;
  profileCache.clear();
  favouritesCache.clear();
  profileLoadingMap.value = {};
  profileErrorMap.value = {};
  emit('refresh');
  await preloadProfilesIfNeeded();
  await fetchProfilesForPage();
  refreshing.value = false;
  showToast('ÄÃ£ lÃ m má»›i danh sÃ¡ch ngÆ°á»i dÃ¹ng vÃ  há»“ sÆ¡!');
}

// ====================================================

// ====================================================
// FAVOURITES CACHING & FETCHING
// ====================================================
const favouritesCache = new Map<number, FavouriteDish[]>();
const favouritesLoading = ref(false);
const favouritesError = ref<string | null>(null);
const userFavourites = ref<FavouriteDish[]>([]);

async function fetchUserFavourites(userId: number) {
  if (favouritesCache.has(userId)) {
    userFavourites.value = favouritesCache.get(userId) || [];
    return;
  }

  favouritesLoading.value = true;
  favouritesError.value = null;
  try {
    const list = await api.getUserFavourites(userId);
    favouritesCache.set(userId, list || []);
    userFavourites.value = list || [];
  } catch (err: any) {
    favouritesError.value = err?.message || 'KhÃ´ng thá»ƒ náº¡p danh sÃ¡ch mÃ³n yÃªu thÃ­ch';
  } finally {
    favouritesLoading.value = false;
  }
}

// ====================================================
// USER PROFILE EDIT STATE & METHODS
// ====================================================
const isEditingUser = ref(false);
const userSaving = ref(false);
const showCancelEditConfirm = ref(false);

const editFullName = ref('');
const editPhone = ref('');
const editHeightCm = ref<number | null>(null);
const editWeightKg = ref<number | null>(null);
const editBirthYear = ref<number | null>(null);
const editGender = ref<string>('');
const editActivityLevel = ref<string>('');
const editTargetGoal = ref<string>('');
const editSpicyTolerance = ref<string>('');
const editBudgetRange = ref<string>('');
const editDietaryPreferences = ref<string[]>([]);
const editAllergies = ref<string[]>([]);

let initialEditSnapshot = '';

const AVAILABLE_DIETS = [
  { key: 'clean_eating', label: 'Ä‚n sáº¡ch' },
  { key: 'light', label: 'Ä‚n thanh Ä‘áº¡m' },
  { key: 'less_oil', label: 'Ãt dáº§u má»¡' },
  { key: 'low_carb', label: 'Ãt tinh bá»™t' },
  { key: 'keto', label: 'Cháº¿ Ä‘á»™ Keto' },
  { key: 'vegetarian', label: 'Ä‚n chay' },
  { key: 'vegan', label: 'Thuáº§n chay' },
  { key: 'high_protein', label: 'Nhiá»u Ä‘áº¡m' },
];

const AVAILABLE_ALLERGIES = [
  { key: 'seafood', label: 'Háº£i sáº£n' },
  { key: 'peanut', label: 'Äáº­u phá»™ng' },
  { key: 'egg', label: 'Trá»©ng' },
  { key: 'milk', label: 'Sá»¯a bÃ²' },
  { key: 'gluten', label: 'Gluten / LÃºa mÃ¬' },
  { key: 'soy', label: 'Äáº­u nÃ nh' },
];

function startEditUser() {
  if (!selectedUser.value) return;
  editFullName.value = selectedUser.value.full_name || '';
  const p = activeProfile.value;
  editPhone.value = selectedUser.value.phone || p?.phone || '';
  editHeightCm.value = p?.height_cm ?? null;
  editWeightKg.value = p?.weight_kg ?? null;
  editBirthYear.value = p?.birth_year ?? null;
  editGender.value = p?.gender || '';
  editActivityLevel.value = p?.activity_level || '';
  editTargetGoal.value = p?.target_goal || '';
  editSpicyTolerance.value = p?.spicy_tolerance || '';
  editBudgetRange.value = p?.budget_range || '';
  editDietaryPreferences.value = p?.dietary_preferences ? [...p.dietary_preferences] : [];
  editAllergies.value = p?.allergies ? [...p.allergies] : [];

  initialEditSnapshot = JSON.stringify({
    fullName: editFullName.value,
    phone: editPhone.value,
    height: editHeightCm.value,
    weight: editWeightKg.value,
    year: editBirthYear.value,
    gender: editGender.value,
    act: editActivityLevel.value,
    goal: editTargetGoal.value,
    spicy: editSpicyTolerance.value,
    budget: editBudgetRange.value,
    diet: editDietaryPreferences.value,
    alg: editAllergies.value,
  });

  isEditingUser.value = true;
}

function isFormDirty(): boolean {
  const currentSnapshot = JSON.stringify({
    fullName: editFullName.value,
    phone: editPhone.value,
    height: editHeightCm.value,
    weight: editWeightKg.value,
    year: editBirthYear.value,
    gender: editGender.value,
    act: editActivityLevel.value,
    goal: editTargetGoal.value,
    spicy: editSpicyTolerance.value,
    budget: editBudgetRange.value,
    diet: editDietaryPreferences.value,
    alg: editAllergies.value,
  });
  return currentSnapshot !== initialEditSnapshot;
}

function handleCancelEditClick() {
  if (isFormDirty()) {
    showCancelEditConfirm.value = true;
  } else {
    isEditingUser.value = false;
  }
}

function confirmCancelEdit() {
  isEditingUser.value = false;
  showCancelEditConfirm.value = false;
}

function toggleDietaryPreference(key: string) {
  const idx = editDietaryPreferences.value.indexOf(key);
  if (idx >= 0) {
    editDietaryPreferences.value.splice(idx, 1);
  } else {
    editDietaryPreferences.value.push(key);
  }
}

function toggleAllergy(key: string) {
  const idx = editAllergies.value.indexOf(key);
  if (idx >= 0) {
    editAllergies.value.splice(idx, 1);
  } else {
    editAllergies.value.push(key);
  }
}

async function saveUserChanges() {
  if (!selectedUser.value) return;

  // Validation: numbers cannot be negative or NaN
  if (editHeightCm.value != null && (isNaN(Number(editHeightCm.value)) || Number(editHeightCm.value) < 0)) {
    showToast('Chiá»u cao khÃ´ng há»£p lá»‡');
    return;
  }
  if (editWeightKg.value != null && (isNaN(Number(editWeightKg.value)) || Number(editWeightKg.value) < 0)) {
    showToast('CÃ¢n náº·ng khÃ´ng há»£p lá»‡');
    return;
  }
  if (editBirthYear.value != null && (isNaN(Number(editBirthYear.value)) || Number(editBirthYear.value) < 1900)) {
    showToast('NÄƒm sinh khÃ´ng há»£p lá»‡');
    return;
  }

  userSaving.value = true;
  try {
    const payload: any = {
      full_name: editFullName.value.trim() || undefined,
      phone: editPhone.value.trim() || undefined,
      height_cm: editHeightCm.value != null && !isNaN(Number(editHeightCm.value)) && Number(editHeightCm.value) > 0
        ? Number(editHeightCm.value)
        : undefined,
      weight_kg: editWeightKg.value != null && !isNaN(Number(editWeightKg.value)) && Number(editWeightKg.value) > 0
        ? Number(editWeightKg.value)
        : undefined,
      birth_year: editBirthYear.value != null && !isNaN(Number(editBirthYear.value)) && Number(editBirthYear.value) > 0
        ? Number(editBirthYear.value)
        : undefined,
      gender: editGender.value || undefined,
      activity_level: editActivityLevel.value || undefined,
      target_goal: editTargetGoal.value || undefined,
      spicy_tolerance: editSpicyTolerance.value || undefined,
      budget_range: editBudgetRange.value || undefined,
      dietary_preferences: editDietaryPreferences.value,
      allergies: editAllergies.value,
    };

    const updatedProfile = await api.updateUserProfile(selectedUser.value.id, payload);
    profileCache.set(selectedUser.value.id, updatedProfile);

    // Update in-place in selected user and users list
    selectedUser.value.full_name = payload.full_name || null;
    selectedUser.value.phone = payload.phone || null;
    const uInList = props.users.find((u) => u.id === selectedUser.value!.id);
    if (uInList) {
      uInList.full_name = payload.full_name || null;
      uInList.phone = payload.phone || null;
    }

    isEditingUser.value = false;
    showToast('Cáº­p nháº­t há»“ sÆ¡ ngÆ°á»i dÃ¹ng thÃ nh cÃ´ng!');
  } catch (err: any) {
    showToast(err?.message || 'KhÃ´ng thá»ƒ cáº­p nháº­t há»“ sÆ¡ ngÆ°á»i dÃ¹ng');
  } finally {
    userSaving.value = false;
  }
}

// USER DETAIL MODAL
// ====================================================
const showDetailModal = ref(false);
const selectedUser = ref<AdminUser | null>(null);

function openUserDetail(u: AdminUser) {
  selectedUser.value = u;
  isEditingUser.value = false;
  showDetailModal.value = true;
  fetchSingleProfile(u.id);
  fetchUserFavourites(u.id);
}

const activeProfile = computed(() => {
  if (!selectedUser.value) return null;
  return profileCache.get(selectedUser.value.id) || null;
});

const isModalProfileLoading = computed(() => {
  if (!selectedUser.value) return false;
  return !!profileLoadingMap.value[selectedUser.value.id];
});

// ====================================================
// DELETE USER
// ====================================================
const showDeleteUserConfirm = ref(false);
const deletingUser = ref<AdminUser | null>(null);
const deleteUserLoading = ref(false);

function confirmDeleteUser(u: AdminUser | null) {
  if (!u) return;
  deletingUser.value = u;
  showDeleteUserConfirm.value = true;
}

async function handleDeleteUserSubmit() {
  if (!deletingUser.value) return;
  deleteUserLoading.value = true;
  const target = deletingUser.value;
  try {
    await api.deleteUserAsAdmin(target.id);
    showToast(`ÄÃ£ xÃ³a tÃ i khoáº£n "${target.email}" thÃ nh cÃ´ng!`);
    showDeleteUserConfirm.value = false;
    if (selectedUser.value?.id === target.id) {
      showDetailModal.value = false;
    }
    const idx = props.users.findIndex((u) => u.id === target.id);
    if (idx !== -1) {
      props.users.splice(idx, 1);
    }
    emit('refresh');
  } catch (err: any) {
    showToast(err?.message || 'KhÃ´ng thá»ƒ xÃ³a tÃ i khoáº£n ngÆ°á»i dÃ¹ng');
  } finally {
    deleteUserLoading.value = false;
  }
}

function getInitialLetter(name?: string | null, email?: string): string {
  if (name && name.trim()) return name.trim().charAt(0).toUpperCase();
  if (email && email.trim()) return email.trim().charAt(0).toUpperCase();
  return '?';
}
</script>

<template>
  <div class="users-tab">
    <PageHeader
      title="NgÆ°á»i dÃ¹ng &amp; Há»“ sÆ¡ dinh dÆ°á»¡ng"
      subtitle="Quáº£n lÃ½ danh sÃ¡ch thá»±c khÃ¡ch, thá»ƒ tráº¡ng vÃ  má»¥c tiÃªu Äƒn uá»‘ng cÃ¡ nhÃ¢n hÃ³a"
    >
      <template #actions>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="loading || refreshing"
          aria-label="LÃ m má»›i danh sÃ¡ch ngÆ°á»i dÃ¹ng"
          @click="handleRefreshClick"
        >
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading || refreshing }" />
          <span>{{ loading || refreshing ? 'Äang náº¡p...' : 'LÃ m má»›i' }}</span>
        </button>
      </template>
    </PageHeader>

    <DataTable
      v-model:current-page="currentPage"
      :total-items="filteredUsers.length"
      :page-size="pageSize"
      item-name="ngÆ°á»i dÃ¹ng"
      :loading="loading"
      :error="error"
      :empty="filteredUsers.length === 0"
      empty-message="KhÃ´ng tÃ¬m tháº¥y ngÆ°á»i dÃ¹ng nÃ o phÃ¹ há»£p vá»›i bá»™ lá»c."
      empty-action="Äáº·t láº¡i bá»™ lá»c"
      @empty-action-click="handleResetFilters"
      @retry="emit('retry')"
    >
      <!-- Toolbar slot: Search box & dynamic filter chips -->
      <template #toolbar>
        <div class="users-toolbar">
          <!-- Unaccented search box -->
          <label class="srch" aria-label="TÃ¬m kiáº¿m ngÆ°á»i dÃ¹ng">
            <Search class="srch-icon" />
            <input
              v-model="searchQuery"
              type="text"
              placeholder="TÃ¬m theo email, há» tÃªn (khÃ´ng dáº¥u)..."
            />
          </label>

          <!-- Dynamic filter chips (Single-select) -->
          <div v-if="users.length <= 100 && dynamicFilterChips.length > 0" class="filter-chips-bar">
            <span class="filter-label">Lá»c theo tag:</span>
            <div class="chips-scroll">
              <button
                type="button"
                class="filter-chip-btn"
                :class="{ on: selectedFilterChip === null }"
                @click="selectedFilterChip = null; currentPage = 1"
              >
                Táº¥t cáº£
              </button>

              <button
                v-for="chip in dynamicFilterChips"
                :key="chip.label"
                type="button"
                class="filter-chip-btn"
                :class="[chip.variant, { on: selectedFilterChip === chip.label }]"
                @click="toggleFilterChip(chip.label)"
              >
                <span>{{ chip.label }}</span>
                <span class="chip-count">{{ chip.count }}</span>
              </button>
            </div>
          </div>

          <!-- Note if users > 100 -->
          <div v-else-if="users.length > 100" class="filter-notice">
            <small>Bá»™ lá»c tag nÃ¢ng cao táº¡m áº©n do sá»‘ lÆ°á»£ng ngÆ°á»i dÃ¹ng vÆ°á»£t quÃ¡ 100.</small>
          </div>
        </div>
      </template>

      <!-- Table headers in default slot -->
      <thead>
        <tr>
          <th style="width: 320px;">NgÆ°á»i dÃ¹ng</th>
          <th>Há»“ sÆ¡ sá»©c khá»e &amp; Cháº¿ Ä‘á»™ Äƒn</th>
          <th style="width: 170px;">NgÃ y táº¡o</th>
          <th style="width: 120px; text-align: right;">Thao tÃ¡c</th>
        </tr>
      </thead>

      <!-- Table body rows in default slot -->
      <tbody>
        <tr v-for="u in pagedUsers" :key="u.id">
          <!-- Cá»™t 1: NgÆ°á»i dÃ¹ng (Avatar chá»¯ cÃ¡i, full_name Ä‘áº­m, email nhá») -->
          <td>
            <div class="user-cell">
              <div class="user-avatar">
                {{ getInitialLetter(u.full_name, u.email) }}
              </div>
              <div class="user-meta">
                <span class="user-name">{{ u.full_name || 'ChÆ°a Ä‘áº·t há» tÃªn' }}</span>
                <span class="user-email">{{ u.email }}</span>
                <span v-if="u.phone" class="user-phone">{{ u.phone }}</span>
              </div>
            </div>
          </td>

          <!-- Cá»™t 2: Há»“ sÆ¡ sá»©c khá»e & Äƒn uá»‘ng -->
          <td>
            <!-- Skeleton while profile is loading -->
            <div v-if="profileLoadingMap[u.id]" class="profile-chips-skeleton">
              <div class="mini-skeleton-chip"></div>
              <div class="mini-skeleton-chip" style="width: 72px;"></div>
            </div>

            <!-- Error chip if network error occurred -->
            <div v-else-if="profileErrorMap[u.id]" class="profile-chips-wrap">
              <span class="error-chip">KhÃ´ng táº£i Ä‘Æ°á»£c</span>
            </div>

            <!-- Chips or ChÆ°a khai bÃ¡o -->
            <div v-else class="profile-chips-wrap">
              <template v-if="getUserChips(u.id).length > 0">
                <Chip
                  v-for="c in getUserChips(u.id)"
                  :key="c.key"
                  :variant="c.variant"
                >
                  {{ c.label }}
                </Chip>
              </template>
              <span v-else class="unonboarded-hint">
                ChÆ°a khai bÃ¡o
              </span>
            </div>
          </td>

          <!-- Cá»™t 3: NgÃ y táº¡o (Local time dd/MM/yyyy HH:mm) -->
          <td>
            <span class="date-cell">
              {{ formatLocalDateTime(u.created_at) }}
            </span>
          </td>

          <!-- Cá»™t 4: Thao tÃ¡c (NÃºt Xem chi tiáº¿t & XÃ³a) -->
          <td style="text-align: right;">
            <div class="user-actions-row">
              <button
                type="button"
                class="btn-detail"
                aria-label="Xem chi tiáº¿t há»“ sÆ¡ ngÆ°á»i dÃ¹ng"
                @click="openUserDetail(u)"
              >
                <Eye class="detail-icon" />
                <span>Xem chi tiáº¿t</span>
              </button>
              <button
                type="button"
                class="btn-delete-user"
                title="XÃ³a ngÆ°á»i dÃ¹ng"
                aria-label="XÃ³a ngÆ°á»i dÃ¹ng"
                @click="confirmDeleteUser(u)"
              >
                <Trash2 class="trash-icon" />
              </button>
            </div>
          </td>
        </tr>
      </tbody>
    </DataTable>

    <!-- BaseModal: Chi tiáº¿t & Chá»‰nh sá»­a há»“ sÆ¡ ngÆ°á»i dÃ¹ng -->
    <BaseModal
      v-model="showDetailModal"
      :title="isEditingUser ? 'Chá»‰nh sá»­a há»“ sÆ¡ ngÆ°á»i dÃ¹ng' : 'Chi tiáº¿t há»“ sÆ¡ ngÆ°á»i dÃ¹ng'"
      :subtitle="selectedUser ? `ID: #${selectedUser.id} Â· ${selectedUser.email}` : ''"
      max-width="640px"
      :close-on-backdrop="!isEditingUser"
      :close-on-esc="!isEditingUser"
      :prevent-close="userSaving"
    >
      <div v-if="isModalProfileLoading && !isEditingUser" class="modal-loading-state">
        <RefreshCw class="spin-icon modal-spin" />
        <span>Äang náº¡p thÃ´ng tin há»“ sÆ¡...</span>
      </div>

      <!-- CHáº¾ Äá»˜ 1: XEM CHI TIáº¾T (READ-ONLY) -->
      <div v-else-if="selectedUser && !isEditingUser" class="modal-detail-content">
        <!-- 1. ThÃ´ng tin cÆ¡ báº£n -->
        <section class="detail-section">
          <div class="section-heading">
            <User class="section-icon" />
            <h4>ThÃ´ng tin tÃ i khoáº£n</h4>
          </div>
          <div class="field-grid">
            <div class="field-item">
              <span class="field-lbl">Email</span>
              <b class="field-val">{{ selectedUser.email }}</b>
            </div>
            <div class="field-item">
              <span class="field-lbl">Há» vÃ  tÃªn</span>
              <b class="field-val">{{ selectedUser.full_name || 'â€”' }}</b>
            </div>
            <div class="field-item">
              <span class="field-lbl">Sá»‘ Ä‘iá»‡n thoáº¡i</span>
              <b class="field-val">{{ selectedUser.phone || activeProfile?.phone || 'â€”' }}</b>
            </div>
            <div class="field-item">
              <span class="field-lbl">NgÃ y táº¡o tÃ i khoáº£n</span>
              <span class="field-val">{{ formatLocalDateTime(selectedUser.created_at) }}</span>
            </div>
          </div>
        </section>

        <!-- 2. Thá»ƒ tráº¡ng & Chá»‰ sá»‘ BMI -->
        <section class="detail-section">
          <div class="section-heading">
            <Activity class="section-icon" />
            <h4>Thá»ƒ tráº¡ng &amp; Chá»‰ sá»‘ thá»ƒ cháº¥t</h4>
          </div>
          <div class="field-grid">
            <div class="field-item">
              <span class="field-lbl">Chiá»u cao</span>
              <span class="field-val">
                {{ activeProfile?.height_cm ? `${activeProfile.height_cm} cm` : 'â€”' }}
              </span>
            </div>
            <div class="field-item">
              <span class="field-lbl">CÃ¢n náº·ng</span>
              <span class="field-val">
                {{ activeProfile?.weight_kg ? `${activeProfile.weight_kg} kg` : 'â€”' }}
              </span>
            </div>
            <div class="field-item">
              <span class="field-lbl">Chá»‰ sá»‘ BMI</span>
              <span class="field-val bmi-val">
                <b>{{ activeProfile?.bmi != null ? activeProfile.bmi : 'â€”' }}</b>
                <Chip v-if="activeProfile?.bmi_category" variant="default">
                  {{ BMI_CATEGORY_MAP[activeProfile.bmi_category] || activeProfile.bmi_category }}
                </Chip>
              </span>
            </div>
            <div class="field-item">
              <span class="field-lbl">Giá»›i tÃ­nh</span>
              <span class="field-val">
                {{ activeProfile?.gender ? (GENDER_MAP[activeProfile.gender] || activeProfile.gender) : 'â€”' }}
              </span>
            </div>
            <div class="field-item">
              <span class="field-lbl">NÄƒm sinh</span>
              <span class="field-val">{{ activeProfile?.birth_year || 'â€”' }}</span>
            </div>
            <div class="field-item">
              <span class="field-lbl">Má»©c Ä‘á»™ váº­n Ä‘á»™ng</span>
              <span class="field-val">
                {{ activeProfile?.activity_level ? (ACTIVITY_LEVEL_MAP[activeProfile.activity_level] || activeProfile.activity_level) : 'â€”' }}
              </span>
            </div>
          </div>
        </section>

        <!-- 2.5 MÃ³n Äƒn yÃªu thÃ­ch (TÃ¡ch biá»‡t lá»—i, cÃ³ Thá»­ láº¡i riÃªng) -->
        <section class="detail-section">
          <div class="section-heading">
            <Heart class="section-icon text-warn" />
            <h4>MÃ³n Äƒn yÃªu thÃ­ch ({{ userFavourites.length }})</h4>
          </div>

          <div v-if="favouritesLoading" class="fav-loading">
            <div class="mini-skeleton-chip" style="width: 140px;"></div>
            <div class="mini-skeleton-chip" style="width: 180px;"></div>
          </div>

          <div v-else-if="favouritesError" class="fav-error-box">
            <span>{{ favouritesError }}</span>
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              @click="fetchUserFavourites(selectedUser.id)"
            >
              Thá»­ láº¡i
            </button>
          </div>

          <div v-else-if="userFavourites.length === 0" class="text-mut">
            ChÆ°a cÃ³ mÃ³n yÃªu thÃ­ch
          </div>

          <div v-else class="fav-dishes-grid">
            <div v-for="fav in userFavourites" :key="fav.id" class="fav-dish-card">
              <b class="fav-dish-name">{{ fav.dish?.name || `MÃ³n Äƒn #${fav.dish_id}` }}</b>
              <div class="fav-dish-meta">
                <span v-if="fav.dish?.price" class="fav-dish-price">
                  {{ fav.dish.price.toLocaleString('vi-VN') }} Ä‘
                </span>
                <span class="fav-dish-date">
                  ÄÃ£ lÆ°u: {{ formatLocalDateTime(fav.created_at) }}
                </span>
              </div>
            </div>
          </div>
        </section>

        <!-- 3. Má»¥c tiÃªu & Cháº¿ Ä‘á»™ Äƒn -->
        <section class="detail-section">
          <div class="section-heading">
            <Heart class="section-icon" />
            <h4>Má»¥c tiÃªu sá»©c khá»e &amp; Cháº¿ Ä‘á»™ Äƒn</h4>
          </div>
          <div class="field-grid">
            <div class="field-item full-width">
              <span class="field-lbl">Má»¥c tiÃªu dinh dÆ°á»¡ng</span>
              <div class="field-val">
                <Chip v-if="activeProfile?.target_goal" variant="ok">
                  {{ TARGET_GOAL_MAP[activeProfile.target_goal] || activeProfile.target_goal }}
                </Chip>
                <span v-else class="text-mut">â€”</span>
              </div>
            </div>
            <div class="field-item full-width">
              <span class="field-lbl">Cháº¿ Ä‘á»™ Äƒn kiÃªng / Sá»Ÿ thÃ­ch</span>
              <div class="field-val chip-list">
                <template v-if="activeProfile?.dietary_preferences && activeProfile.dietary_preferences.length > 0">
                  <Chip
                    v-for="d in activeProfile.dietary_preferences"
                    :key="d"
                    variant="default"
                  >
                    {{ DIETARY_MAP[d] || d }}
                  </Chip>
                </template>
                <span v-else class="text-mut">â€”</span>
              </div>
            </div>
          </div>
        </section>

        <!-- 4. Dá»‹ á»©ng -->
        <section class="detail-section">
          <div class="section-heading">
            <ShieldAlert class="section-icon text-warn" />
            <h4>ThÃ nh pháº§n dá»‹ á»©ng</h4>
          </div>
          <div class="chip-list">
            <template v-if="activeProfile?.allergies && activeProfile.allergies.length > 0">
              <Chip
                v-for="a in activeProfile.allergies"
                :key="a"
                variant="warn"
              >
                {{ a }}
              </Chip>
            </template>
            <span v-else class="text-mut">KhÃ´ng cÃ³ ghi nháº­n thÃ nh pháº§n dá»‹ á»©ng</span>
          </div>
        </section>

        <!-- 5. Kháº©u vá»‹ & NgÃ¢n sÃ¡ch -->
        <section class="detail-section">
          <div class="section-heading">
            <UtensilsCrossed class="section-icon" />
            <h4>Kháº©u vá»‹ &amp; NgÃ¢n sÃ¡ch</h4>
          </div>
          <div class="field-grid">
            <div class="field-item">
              <span class="field-lbl">Äá»™ cay thÃ­ch há»£p</span>
              <span class="field-val">
                {{ activeProfile?.spicy_tolerance ? (SPICY_MAP[activeProfile.spicy_tolerance] || activeProfile.spicy_tolerance) : 'â€”' }}
              </span>
            </div>
            <div class="field-item">
              <span class="field-lbl">Khung chi tiÃªu</span>
              <span class="field-val">
                {{ activeProfile?.budget_range ? (BUDGET_MAP[activeProfile.budget_range] || activeProfile.budget_range) : 'â€”' }}
              </span>
            </div>
            <!-- Favorite categories if matched -->
            <div
              v-if="activeProfile?.favorite_category_ids && activeProfile.favorite_category_ids.length > 0"
              class="field-item full-width"
            >
              <span class="field-lbl">NhÃ³m mÃ³n yÃªu thÃ­ch</span>
              <div class="field-val chip-list">
                <Chip
                  v-for="cid in activeProfile.favorite_category_ids"
                  :key="cid"
                  variant="default"
                >
                  {{ categoryMap.get(cid) || `NhÃ³m #${cid}` }}
                </Chip>
              </div>
            </div>
          </div>
        </section>
      </div>

      <!-- CHáº¾ Äá»˜ 2: CHá»ˆNH Sá»¬A Há»’ SÆ  (FORM EDIT) -->
      <form v-else id="editUserForm" class="modal-detail-content" @submit.prevent="saveUserChanges">
        <!-- 1. ThÃ´ng tin cÆ¡ báº£n -->
        <section class="detail-section">
          <div class="section-heading">
            <User class="section-icon" />
            <h4>ThÃ´ng tin cÆ¡ báº£n</h4>
          </div>
          <div class="field-grid">
            <div class="field-item">
              <label class="field-lbl">Email tÃ i khoáº£n</label>
              <input
                :value="selectedUser?.email"
                type="text"
                class="form-input"
                disabled
              />
              <small class="field-hint">Email Ä‘Äƒng nháº­p khÃ´ng thá»ƒ thay Ä‘á»•i</small>
            </div>
            <div class="field-item">
              <label class="field-lbl">Há» vÃ  tÃªn</label>
              <input
                v-model="editFullName"
                type="text"
                class="form-input"
                placeholder="Nháº­p há» vÃ  tÃªn..."
              />
            </div>
            <div class="field-item">
              <label class="field-lbl">Sá»‘ Ä‘iá»‡n thoáº¡i</label>
              <input
                v-model="editPhone"
                type="tel"
                class="form-input"
                placeholder="VÃ­ dá»¥: 0912345678"
              />
            </div>
          </div>
        </section>

        <!-- 2. Thá»ƒ cháº¥t & Má»¥c tiÃªu dinh dÆ°á»¡ng -->
        <section class="detail-section">
          <div class="section-heading">
            <Activity class="section-icon" />
            <h4>Thá»ƒ cháº¥t &amp; Má»¥c tiÃªu dinh dÆ°á»¡ng</h4>
          </div>
          <div class="field-grid-3">
            <div class="field-item">
              <label class="field-lbl">Chiá»u cao (cm)</label>
              <input
                v-model.number="editHeightCm"
                type="number"
                min="50"
                max="260"
                class="form-input"
                placeholder="VÃ­ dá»¥: 170"
              />
            </div>
            <div class="field-item">
              <label class="field-lbl">CÃ¢n náº·ng (kg)</label>
              <input
                v-model.number="editWeightKg"
                type="number"
                min="10"
                max="500"
                step="0.5"
                class="form-input"
                placeholder="VÃ­ dá»¥: 65"
              />
            </div>
            <div class="field-item">
              <label class="field-lbl">NÄƒm sinh</label>
              <input
                v-model.number="editBirthYear"
                type="number"
                min="1920"
                max="2026"
                class="form-input"
                placeholder="VÃ­ dá»¥: 1998"
              />
            </div>
          </div>

          <div class="field-grid-3" style="margin-top: 10px;">
            <div class="field-item">
              <label class="field-lbl">Giá»›i tÃ­nh</label>
              <select v-model="editGender" class="form-input">
                <option value="">ChÆ°a chá»n</option>
                <option value="male">Nam</option>
                <option value="female">Ná»¯</option>
                <option value="other">KhÃ¡c</option>
              </select>
            </div>
            <div class="field-item">
              <label class="field-lbl">Má»©c Ä‘á»™ váº­n Ä‘á»™ng</label>
              <select v-model="editActivityLevel" class="form-input">
                <option value="">ChÆ°a chá»n</option>
                <option value="sedentary">Ãt váº­n Ä‘á»™ng</option>
                <option value="light">Váº­n Ä‘á»™ng nháº¹</option>
                <option value="moderate">Váº­n Ä‘á»™ng vá»«a</option>
                <option value="active">NÄƒng Ä‘á»™ng</option>
                <option value="very_active">CÆ°á»ng Ä‘á»™ cao</option>
              </select>
            </div>
            <div class="field-item">
              <label class="field-lbl">Má»¥c tiÃªu dinh dÆ°á»¡ng</label>
              <select v-model="editTargetGoal" class="form-input">
                <option value="">ChÆ°a chá»n</option>
                <option value="maintain">Duy trÃ¬ vÃ³c dÃ¡ng</option>
                <option value="lose_weight">Giáº£m cÃ¢n &amp; Äá»‘t má»¡</option>
                <option value="gain_muscle">TÄƒng cÆ¡ &amp; Bá»• sung Ä‘áº¡m</option>
                <option value="eat_healthy">Ä‚n lÃ nh máº¡nh</option>
              </select>
            </div>
          </div>
        </section>

        <!-- 3. Kháº©u vá»‹ & NgÃ¢n sÃ¡ch -->
        <section class="detail-section">
          <div class="section-heading">
            <UtensilsCrossed class="section-icon" />
            <h4>Kháº©u vá»‹ &amp; Cháº¿ Ä‘á»™ Äƒn uá»‘ng</h4>
          </div>
          <div class="field-grid">
            <div class="field-item">
              <label class="field-lbl">Kháº©u vá»‹ Äƒn cay</label>
              <select v-model="editSpicyTolerance" class="form-input">
                <option value="">ChÆ°a chá»n</option>
                <option value="none">KhÃ´ng Äƒn cay</option>
                <option value="mild">Cay nháº¹</option>
                <option value="medium">Cay vá»«a</option>
                <option value="hot">Ráº¥t cay</option>
              </select>
            </div>
            <div class="field-item">
              <label class="field-lbl">NgÃ¢n sÃ¡ch má»—i bá»¯a</label>
              <select v-model="editBudgetRange" class="form-input">
                <option value="">ChÆ°a chá»n</option>
                <option value="budget">Tiáº¿t kiá»‡m, dÆ°á»›i 50.000Ä‘</option>
                <option value="moderate">Vá»«a pháº£i, 50.000Ä‘ - 100.000Ä‘</option>
                <option value="premium">Cao cáº¥p, trÃªn 100.000Ä‘</option>
              </select>
            </div>
          </div>

          <!-- Cháº¿ Ä‘á»™ Äƒn kiÃªng / Sá»Ÿ thÃ­ch -->
          <div class="tag-selector-group" style="margin-top: 12px;">
            <label class="field-lbl">Cháº¿ Ä‘á»™ Äƒn kiÃªng / Sá»Ÿ thÃ­ch:</label>
            <div class="tag-selector-list">
              <button
                v-for="diet in AVAILABLE_DIETS"
                :key="diet.key"
                type="button"
                class="tag-toggle-btn"
                :class="{ active: editDietaryPreferences.includes(diet.key) }"
                @click="toggleDietaryPreference(diet.key)"
              >
                {{ diet.label }}
              </button>
            </div>
          </div>

          <!-- Dá»‹ á»©ng thá»±c pháº©m -->
          <div class="tag-selector-group" style="margin-top: 12px;">
            <label class="field-lbl">Dá»‹ á»©ng thá»±c pháº©m:</label>
            <div class="tag-selector-list">
              <button
                v-for="alg in AVAILABLE_ALLERGIES"
                :key="alg.key"
                type="button"
                class="tag-toggle-btn tag-allergy-btn"
                :class="{ active: editAllergies.includes(alg.key) }"
                @click="toggleAllergy(alg.key)"
              >
                {{ alg.label }}
              </button>
            </div>
          </div>
        </section>
      </form>

      <template #footer>
        <!-- Footer cháº¿ Ä‘á»™ Xem chi tiáº¿t -->
        <template v-if="!isEditingUser">
          <button
            type="button"
            class="btn btn-danger"
            style="margin-right: auto;"
            title="XÃ³a vÄ©nh viá»…n tÃ i khoáº£n ngÆ°á»i dÃ¹ng nÃ y"
            @click="confirmDeleteUser(selectedUser)"
          >
            <Trash2 class="btn-icon" />
            <span>XÃ³a tÃ i khoáº£n</span>
          </button>
          <button
            type="button"
            class="btn btn-secondary"
            @click="showDetailModal = false"
          >
            ÄÃ³ng
          </button>
          <button
            type="button"
            class="btn btn-primary"
            :disabled="isModalProfileLoading"
            @click="startEditUser"
          >
            <Edit class="btn-icon" />
            <span>Chá»‰nh sá»­a</span>
          </button>
        </template>

        <!-- Footer cháº¿ Ä‘á»™ Chá»‰nh sá»­a -->
        <template v-else>
          <button
            type="button"
            class="btn btn-secondary"
            :disabled="userSaving"
            @click="handleCancelEditClick"
          >
            Há»§y
          </button>
          <button
            type="submit"
            form="editUserForm"
            class="btn btn-primary"
            :disabled="userSaving"
          >
            {{ userSaving ? 'Äang lÆ°u...' : 'LÆ°u thay Ä‘á»•i' }}
          </button>
        </template>
      </template>
    </BaseModal>

    <!-- ConfirmDialog: XÃ¡c nháº­n há»§y thay Ä‘á»•i khi Ä‘ang sá»­a -->
    <ConfirmDialog
      v-model="showCancelEditConfirm"
      title="Há»§y cÃ¡c thay Ä‘á»•i?"
      message="Báº¡n Ä‘ang cÃ³ cÃ¡c thÃ´ng tin Ä‘Ã£ chá»‰nh sá»­a nhÆ°ng chÆ°a lÆ°u. Báº¡n cÃ³ cháº¯c cháº¯n muá»‘n há»§y vÃ  quay vá» cháº¿ Ä‘á»™ xem khÃ´ng?"
      confirm-text="Há»§y thay Ä‘á»•i"
      cancel-text="Tiáº¿p tá»¥c sá»­a"
      :danger="true"
      @confirm="confirmCancelEdit"
    />

    <!-- ConfirmDialog: XÃ¡c nháº­n xÃ³a ngÆ°á»i dÃ¹ng -->
    <ConfirmDialog
      v-model="showDeleteUserConfirm"
      title="XÃ¡c nháº­n xÃ³a tÃ i khoáº£n ngÆ°á»i dÃ¹ng"
      :message="`Báº¡n cÃ³ cháº¯c cháº¯n muá»‘n xÃ³a vÄ©nh viá»…n tÃ i khoáº£n '${deletingUser?.email}' (${deletingUser?.full_name || 'ChÆ°a Ä‘áº·t tÃªn'})? ToÃ n bá»™ há»“ sÆ¡ sá»©c khá»e, danh má»¥c yÃªu thÃ­ch vÃ  tÃ¹y chá»n cá»§a ngÆ°á»i dÃ¹ng nÃ y sáº½ bá»‹ xÃ³a khá»i há»‡ thá»‘ng.`"
      confirm-text="XÃ³a vÄ©nh viá»…n"
      cancel-text="Há»§y"
      :danger="true"
      :loading="deleteUserLoading"
      @confirm="handleDeleteUserSubmit"
    />
  </div>
</template>

<style scoped src="../../assets/users-tab.css">
</style>
