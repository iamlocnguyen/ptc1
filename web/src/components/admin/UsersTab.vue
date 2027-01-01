<script setup lang="ts">
import { ref, reactive, computed, watch, onMounted } from 'vue';
import type { AdminUser, UserProfile, Category, FavouriteDish, FavouriteRestaurant } from '../../types';
import {
  parseActivityLevelCode,
  parseBudgetRangeCode,
  parseGenderCode,
  parseSpicyToleranceCode,
  parseTargetGoalCode,
} from '../../types';
import { getErrorMessage, isApiStatus } from '../../types/errors';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { useDirtyFields } from '../../composables/useDirtyFields';
import { normalizeText, formatLocalDateTime } from '../../utils/text';
import PageHeader from '../common/PageHeader.vue';
import Chip from '../common/Chip.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import {
  Search,
  RefreshCw,
  User,
  Activity,
  Heart,
  ShieldAlert,
  UtensilsCrossed,
  Edit,
  Trash2,
  Lock,
  Unlock,
  Store,
} from 'lucide-vue-next';

const props = withDefaults(
  defineProps<{
    users: AdminUser[];
    categories?: Category[];
    loading: boolean;
  }>(),
  {
    categories: () => [],
  }
);

const emit = defineEmits<{
  (e: 'refresh'): void;
}>();

const { showToast } = useToast();

const failedAvatars = ref<Record<number, boolean>>({});

function getSafeAvatarUrl(raw?: string | null): string | null {
  if (!raw) return null;
  const trimmed = raw.trim();
  if (!trimmed || trimmed.length > 1000) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') return null;
    if (parsed.username || parsed.password) return null;
    return trimmed;
  } catch {
    return null;
  }
}

// ====================================================
// LABEL MAPPINGS
// ====================================================
const TARGET_GOAL_MAP: Record<string, string> = {
  MAINTAIN_WEIGHT: 'Duy trì vóc dáng',
  LOSE_WEIGHT: 'Giảm cân',
  GAIN_WEIGHT: 'Tăng cân',
  HEALTHY_EATING: 'Ăn lành mạnh',
};

const DIETARY_MAP: Record<string, string> = {
  HEALTHY: 'Ăn lành mạnh',
  VEGETARIAN: 'Ăn chay',
  VEGAN: 'Thuần chay',
  LOW_CARB: 'Ít tinh bột',
  KETO: 'Keto',
  GLUTEN_FREE: 'Không gluten',
  HIGH_PROTEIN: 'Giàu đạm',
};

const GENDER_MAP: Record<string, string> = {
  MALE: 'Nam',
  FEMALE: 'Nữ',
  OTHER: 'Khác',
};

const ACTIVITY_LEVEL_MAP: Record<string, string> = {
  LOW: 'Ít vận động',
  MODERATE: 'Vận động vừa',
  HIGH: 'Năng động',
  VERY_HIGH: 'Rất năng động',
};

const SPICY_MAP: Record<string, string> = {
  none: 'Không ăn cay',
  mild: 'Cay nhẹ',
  medium: 'Cay vừa',
  hot: 'Cay nhiều',
};

const BUDGET_MAP: Record<string, string> = {
  LOW: 'Tiết kiệm (≤30k)',
  MEDIUM: 'Vừa phải (≤50k)',
  HIGH: 'Thoải mái (≤80k)',
  UNLIMITED: 'Không giới hạn',
};

const BMI_CATEGORY_MAP: Record<string, string> = {
  underweight: 'Thiếu cân / Gầy',
  normal: 'Bình thường',
  overweight: 'Thừa cân',
  obese: 'Béo phì',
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
type CachedUserProfile = UserProfile & { _partial?: boolean };
const profileCache = reactive(new Map<number, CachedUserProfile | null>());
const inflightProfileReqs = new Map<number, Promise<UserProfile | null>>();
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
  const cached = profileCache.get(userId);
  if (profileCache.has(userId) && (cached === null || !cached?._partial)) {
    return cached || null;
  }
  const existingReq = inflightProfileReqs.get(userId);
  if (existingReq) {
    return existingReq;
  }
  const req = (async () => {
    try {
      profileLoadingMap.value[userId] = true;
      profileErrorMap.value[userId] = false;
      const p = await api.getUserProfile(userId);
      profileCache.set(userId, { ...p, _partial: false });
      return p;
    } catch (err: unknown) {
      if (isApiStatus(err, 404)) {
        profileCache.set(userId, null);
      } else {
        profileErrorMap.value[userId] = true;
        if (cached) {
          profileCache.set(userId, { ...cached, _partial: false });
        }
      }
      return cached || null;
    } finally {
      profileLoadingMap.value[userId] = false;
      inflightProfileReqs.delete(userId);
    }
  })();
  inflightProfileReqs.set(userId, req);
  return req;
}

// Preload partial profiles immediately from users list (full BMI profile is fetched on demand)
function initProfileCacheFromUsers() {
  for (const u of props.users) {
    if (!profileCache.has(u.id)) {
      profileCache.set(u.id, {
        id: u.id,
        user_id: u.id,
        full_name: u.full_name,
        phone: u.phone,
        avatar_url: u.avatar_url,
        height_cm: u.height_cm,
        weight_kg: u.weight_kg,
        gender: parseGenderCode(u.gender),
        birth_year: u.birth_year,
        activity_level: parseActivityLevelCode(u.activity_level),
        target_goal: parseTargetGoalCode(u.target_goal),
        favorite_category_ids: u.favorite_category_ids || [],
        dietary_preferences: u.dietary_preferences || [],
        spicy_tolerance: parseSpicyToleranceCode(u.spicy_tolerance),
        allergies: u.allergies || [],
        budget_range: parseBudgetRangeCode(u.budget_range),
        is_onboarded: u.is_onboarded ?? false,
        created_at: u.created_at,
        updated_at: u.created_at,
        _partial: true,
      });
    }
  }
}

async function preloadProfilesIfNeeded() {
  initProfileCacheFromUsers();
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
    // 1. Text Search (email and full_name, unaccented with đ/Đ handling)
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

  const missing = currentItems.filter((u) => {
    if (!profileCache.has(u.id)) return true;
    const cached = profileCache.get(u.id);
    return cached != null && Boolean(cached._partial);
  });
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
        return { userId: u.id, profile: { ...p, _partial: false } as CachedUserProfile, error: false };
      } catch (err: unknown) {
        return { userId: u.id, profile: null, error: !isApiStatus(err, 404) };
      }
    })
  );

  if (reqId !== currentUsersPageReqId) return;

  for (const res of results) {
    if (res.status === 'fulfilled') {
      const { userId, profile, error } = res.value;
      if (profile !== null) {
        profileCache.set(userId, profile);
      } else if (!error) {
        profileCache.set(userId, null);
      } else {
        const existing = profileCache.get(userId);
        if (existing) profileCache.set(userId, { ...existing, _partial: false });
      }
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
  favRestaurantsCache.clear();
  profileLoadingMap.value = {};
  profileErrorMap.value = {};
  emit('refresh');
  await preloadProfilesIfNeeded();
  await fetchProfilesForPage();
  if (selectedUser.value) {
    const activeId = selectedUser.value.id;
    fetchSingleProfile(activeId);
    fetchUserFavourites(activeId);
    fetchUserFavRestaurants(activeId);
  }
  refreshing.value = false;
  showToast('Đã làm mới danh sách người dùng và hồ sơ!');
}

// ====================================================

// ====================================================
// FAVOURITES CACHING & FETCHING
// ====================================================
const FAV_PREVIEW_LIMIT = 4;
const favouritesCache = new Map<number, FavouriteDish[]>();
const favouritesLoading = ref(false);
const favouritesError = ref<string | null>(null);
const userFavourites = ref<FavouriteDish[]>([]);
const showAllFavDishes = ref(false);

const favRestaurantsCache = new Map<number, FavouriteRestaurant[]>();
const favRestaurantsLoading = ref(false);
const favRestaurantsError = ref<string | null>(null);
const userFavRestaurants = ref<FavouriteRestaurant[]>([]);
const showAllFavRestaurants = ref(false);

const visibleFavDishes = computed(() =>
  showAllFavDishes.value ? userFavourites.value : userFavourites.value.slice(0, FAV_PREVIEW_LIMIT),
);

const visibleFavRestaurants = computed(() =>
  showAllFavRestaurants.value ? userFavRestaurants.value : userFavRestaurants.value.slice(0, FAV_PREVIEW_LIMIT),
);

let favDishesReqSeq = 0;
let favRestaurantsReqSeq = 0;

async function fetchUserFavourites(userId: number) {
  const reqSeq = ++favDishesReqSeq;
  if (favouritesCache.has(userId)) {
    if (selectedUser.value?.id === userId) {
      favouritesLoading.value = false;
      favouritesError.value = null;
      userFavourites.value = favouritesCache.get(userId) || [];
    }
    return;
  }

  userFavourites.value = [];
  favouritesLoading.value = true;
  favouritesError.value = null;
  try {
    const list = await api.getUserFavourites(userId);
    favouritesCache.set(userId, list || []);
    if (reqSeq !== favDishesReqSeq || selectedUser.value?.id !== userId) return;
    userFavourites.value = list || [];
  } catch (err: unknown) {
    if (reqSeq !== favDishesReqSeq || selectedUser.value?.id !== userId) return;
    favouritesError.value = getErrorMessage(err, 'Không thể nạp danh sách món yêu thích');
  } finally {
    if (reqSeq === favDishesReqSeq && selectedUser.value?.id === userId) {
      favouritesLoading.value = false;
    }
  }
}

async function fetchUserFavRestaurants(userId: number) {
  const reqSeq = ++favRestaurantsReqSeq;
  if (favRestaurantsCache.has(userId)) {
    if (selectedUser.value?.id === userId) {
      favRestaurantsLoading.value = false;
      favRestaurantsError.value = null;
      userFavRestaurants.value = favRestaurantsCache.get(userId) || [];
    }
    return;
  }

  userFavRestaurants.value = [];
  favRestaurantsLoading.value = true;
  favRestaurantsError.value = null;
  try {
    const list = await api.getUserFavouriteRestaurants(userId);
    favRestaurantsCache.set(userId, list || []);
    if (reqSeq !== favRestaurantsReqSeq || selectedUser.value?.id !== userId) return;
    userFavRestaurants.value = list || [];
  } catch (err: unknown) {
    if (reqSeq !== favRestaurantsReqSeq || selectedUser.value?.id !== userId) return;
    favRestaurantsError.value = getErrorMessage(err, 'Không thể nạp danh sách quán yêu thích');
  } finally {
    if (reqSeq === favRestaurantsReqSeq && selectedUser.value?.id === userId) {
      favRestaurantsLoading.value = false;
    }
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
let initialEditSnapshot = '';

const {
  capture: captureUserDirty,
  dirtyMap: userDirtyMap,
  changedLabels: userChangedLabels,
} = useDirtyFields(
  () => ({
    fullName: { label: 'Họ tên', value: editFullName.value },
    phone: { label: 'Số điện thoại', value: editPhone.value },
  }),
  () => isEditingUser.value,
);

function startEditUser() {
  if (!selectedUser.value) return;
  editFullName.value = selectedUser.value.full_name || '';
  const p = activeProfile.value;
  editPhone.value = selectedUser.value.phone || p?.phone || '';

  initialEditSnapshot = JSON.stringify({
    fullName: editFullName.value,
    phone: editPhone.value,
  });

  captureUserDirty();
  isEditingUser.value = true;
}

function isFormDirty(): boolean {
  const currentSnapshot = JSON.stringify({
    fullName: editFullName.value,
    phone: editPhone.value,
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

async function saveUserChanges() {
  if (!selectedUser.value) return;
  const targetUser = selectedUser.value;
  const targetId = targetUser.id;

  userSaving.value = true;
  try {
    const payload = {
      full_name: editFullName.value.trim() || null,
      phone: editPhone.value.trim() || null,
    };

    const updatedProfile = await api.updateUserProfile(targetId, payload);
    profileCache.set(targetId, { ...updatedProfile, _partial: false });

    // Update in-place in selected user and users list
    const nextFullName = updatedProfile.full_name ?? null;
    const nextPhone = updatedProfile.phone ?? null;
    targetUser.full_name = nextFullName;
    targetUser.phone = nextPhone;
    const uInList = props.users.find((u) => u.id === targetId);
    if (uInList) {
      uInList.full_name = nextFullName;
      uInList.phone = nextPhone;
    }

    if (selectedUser.value?.id === targetId) {
      isEditingUser.value = false;
    }
    showToast('Cập nhật thông tin liên hệ người dùng thành công!');
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể cập nhật thông tin người dùng'));
  } finally {
    if (selectedUser.value?.id === targetId || !selectedUser.value) {
      userSaving.value = false;
    }
  }
}

// ====================================================
// USER DETAIL SELECTION (MASTER-DETAIL)
// ====================================================
const selectedUser = ref<AdminUser | null>(null);
let activeUserSelectionSeq = 0;

function resetUserEditState() {
  isEditingUser.value = false;
  showCancelEditConfirm.value = false;
  userSaving.value = false;
  editFullName.value = '';
  editPhone.value = '';
  initialEditSnapshot = '';
}

function selectUser(u: AdminUser) {
  if (selectedUser.value?.id === u.id) return;
  const selectionSeq = ++activeUserSelectionSeq;
  selectedUser.value = u;
  resetUserEditState();
  showAllFavDishes.value = false;
  showAllFavRestaurants.value = false;
  fetchSingleProfile(u.id).then(() => {
    if (selectionSeq !== activeUserSelectionSeq || selectedUser.value?.id !== u.id) return;
  });
  fetchUserFavourites(u.id);
  fetchUserFavRestaurants(u.id);
}

// Auto-select first user when list loads or selected user is removed
watch(
  () => filteredUsers.value,
  (list) => {
    if (list.length === 0) {
      if (!selectedUser.value || !props.users.some((u) => u.id === selectedUser.value?.id)) {
        selectedUser.value = null;
        resetUserEditState();
      }
      return;
    }
    if (!selectedUser.value || !props.users.some((u) => u.id === selectedUser.value?.id)) {
      selectUser(list[0]);
    }
  },
  { immediate: true }
);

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
    showToast(`Đã xóa tài khoản "${target.email}" thành công!`);
    showDeleteUserConfirm.value = false;
    const idx = props.users.findIndex((u) => u.id === target.id);
    if (idx !== -1) {
      props.users.splice(idx, 1);
    }
    if (selectedUser.value?.id === target.id) {
      selectedUser.value = null;
      isEditingUser.value = false;
    }
    emit('refresh');
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể xóa tài khoản người dùng'));
  } finally {
    deleteUserLoading.value = false;
  }
}

const statusUpdating = ref(false);

async function handleToggleUserStatus(u: AdminUser) {
  if (statusUpdating.value) return;
  const nextStatus: 'ACTIVE' | 'BANNED' = (u.status || 'ACTIVE').toUpperCase() === 'BANNED' ? 'ACTIVE' : 'BANNED';
  statusUpdating.value = true;
  try {
    const updated = await api.updateUserStatus(u.id, nextStatus);
    u.status = updated.status;
    if (selectedUser.value?.id === u.id) {
      selectedUser.value = { ...selectedUser.value, status: updated.status };
    }
    showToast(
      nextStatus === 'BANNED'
        ? `Đã khóa tài khoản "${u.email}"`
        : `Đã mở khóa tài khoản "${u.email}"`,
    );
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể cập nhật trạng thái tài khoản'));
  } finally {
    statusUpdating.value = false;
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
      title="Người dùng &amp; Hồ sơ dinh dưỡng"
      subtitle="Quản lý tài khoản và hồ sơ người dùng"
    >
      <template #actions>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="loading || refreshing"
          aria-label="Làm mới danh sách người dùng"
          @click="handleRefreshClick"
        >
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading || refreshing }" />
          <span>Làm mới</span>
        </button>
      </template>
    </PageHeader>

    <!-- Bố cục 2 cột Master-Detail -->
    <div class="split">
      <!-- Cột Trái (290px): Danh sách người dùng -->
      <aside class="card master-pane" aria-label="Danh sách người dùng">
        <label class="srch master-srch" aria-label="Tìm kiếm người dùng">
          <Search class="srch-icon" />
          <input
            v-model="searchQuery"
            type="text"
            placeholder="Tìm email, họ tên (không dấu)..."
          />
        </label>

        <!-- Lọc theo tag dạng dropdown gọn 1 dòng -->
        <select
          v-if="users.length <= 100 && dynamicFilterChips.length > 0"
          :value="selectedFilterChip || ''"
          class="filter-select"
          aria-label="Lọc theo tag dinh dưỡng"
          @change="selectedFilterChip = ($event.target as HTMLSelectElement).value || null"
        >
          <option value="">Tất cả tag ({{ users.length }})</option>
          <option
            v-for="chip in dynamicFilterChips"
            :key="chip.label"
            :value="chip.label"
          >
            {{ chip.label }} ({{ chip.count }})
          </option>
        </select>

        <!-- Trạng thái loading / list -->
        <div v-if="loading && users.length === 0" class="master-list-scroll" style="padding: 8px; gap: 10px;">
          <div v-for="n in 5" :key="n" style="display: flex; align-items: center; gap: 10px; padding: 6px 4px;">
            <span class="skeleton-box" style="width: 34px; height: 34px; border-radius: 50%; flex-shrink: 0;"></span>
            <div style="flex: 1; display: flex; flex-direction: column; gap: 6px;">
              <span class="skeleton-box" style="height: 12px; width: 65%;"></span>
              <span class="skeleton-box" style="height: 10px; width: 85%;"></span>
            </div>
          </div>
        </div>
        <div v-else class="master-list-scroll">
          <button
            v-for="u in filteredUsers"
            :key="u.id"
            type="button"
            class="li"
            :class="{ on: selectedUser?.id === u.id }"
            @click="selectUser(u)"
          >
            <img
              v-if="getSafeAvatarUrl(u.avatar_url) && !failedAvatars[u.id]"
              :src="getSafeAvatarUrl(u.avatar_url)!"
              :alt="u.full_name || u.email"
              class="user-avatar"
              style="object-fit: cover;"
              referrerpolicy="no-referrer"
              loading="lazy"
              decoding="async"
              @error="failedAvatars[u.id] = true"
            />
            <div v-else class="user-avatar">
              {{ getInitialLetter(u.full_name, u.email) }}
            </div>

            <div class="master-li-info">
              <b :title="u.full_name || 'Chưa đặt họ tên'">
                {{ u.full_name || 'Chưa đặt họ tên' }}
                <span v-if="(u.status || '').toUpperCase() === 'BANNED'" style="color: #dc2626; font-size: 11px; margin-left: 4px;">(Đã khóa)</span>
              </b>
              <small :title="u.email">{{ u.email }}</small>
            </div>
          </button>

          <div v-if="filteredUsers.length === 0" class="master-empty">
            <p>Không tìm thấy người dùng phù hợp</p>
            <button
              v-if="searchQuery || selectedFilterChip"
              type="button"
              class="btn btn-secondary btn-sm"
              @click="handleResetFilters"
            >
              Đặt lại bộ lọc
            </button>
          </div>
        </div>
      </aside>

      <!-- Cột Phải: Chi tiết & Chỉnh sửa hồ sơ người dùng -->
      <div class="card detail-pane">
        <Transition name="fade" mode="out-in">
        <div v-if="!selectedUser" key="user-empty" class="empty-detail-guide">
          <User class="guide-icon" />
          <h4>Chưa chọn người dùng</h4>
          <p>Chọn một người dùng ở danh sách bên trái để xem hồ sơ sức khỏe, dị ứng và món yêu thích.</p>
        </div>

        <div v-else :key="selectedUser.id" class="user-detail-content">
          <!-- Header chi tiết -->
          <div class="detail-header">
            <div class="detail-user-head">
              <img
                v-if="getSafeAvatarUrl(selectedUser.avatar_url) && !failedAvatars[selectedUser.id]"
                :src="getSafeAvatarUrl(selectedUser.avatar_url)!"
                :alt="selectedUser.full_name || selectedUser.email"
                class="user-avatar user-avatar-lg"
                style="object-fit: cover;"
                referrerpolicy="no-referrer"
                @error="failedAvatars[selectedUser.id] = true"
              />
              <div v-else class="user-avatar user-avatar-lg">
                {{ getInitialLetter(selectedUser.full_name, selectedUser.email) }}
              </div>
              <div class="detail-titles">
                <h3>{{ selectedUser.full_name || 'Chưa đặt họ tên' }}</h3>
                <div class="detail-sub-meta">
                  <span>{{ selectedUser.email }}</span>
                  <span v-if="selectedUser.phone || activeProfile?.phone">· {{ selectedUser.phone || activeProfile?.phone }}</span>
                  <span>· Tạo: {{ formatLocalDateTime(selectedUser.created_at) }}</span>
                </div>
              </div>
            </div>

            <div class="detail-actions">
              <template v-if="!isEditingUser">
                <Chip :variant="(selectedUser.status || '').toUpperCase() === 'BANNED' ? 'bad' : 'ok'">
                  {{ (selectedUser.status || '').toUpperCase() === 'BANNED' ? 'Đã khóa' : 'Hoạt động' }}
                </Chip>
                <button
                  type="button"
                  class="btn btn-secondary"
                  :disabled="statusUpdating"
                  :title="(selectedUser.status || '').toUpperCase() === 'BANNED' ? 'Mở khóa tài khoản' : 'Khóa tài khoản'"
                  @click="handleToggleUserStatus(selectedUser)"
                >
                  <Unlock v-if="(selectedUser.status || '').toUpperCase() === 'BANNED'" class="btn-icon" />
                  <Lock v-else class="btn-icon" />
                  <span>{{ (selectedUser.status || '').toUpperCase() === 'BANNED' ? 'Mở khóa' : 'Khóa' }}</span>
                </button>
                <button
                  type="button"
                  class="btn btn-primary"
                  :disabled="isModalProfileLoading"
                  @click="startEditUser"
                >
                  <Edit class="btn-icon" />
                  <span>Chỉnh sửa</span>
                </button>
                <button
                  type="button"
                  class="btn btn-danger"
                  title="Xóa vĩnh viễn tài khoản người dùng này"
                  @click="confirmDeleteUser(selectedUser)"
                >
                  <Trash2 class="btn-icon" />
                </button>
              </template>
              <template v-else>
                <button
                  type="button"
                  class="btn btn-secondary"
                  :disabled="userSaving"
                  @click="handleCancelEditClick"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  form="editUserForm"
                  class="btn btn-primary"
                  :disabled="userSaving"
                >
                  {{ userSaving ? 'Đang lưu...' : 'Lưu thay đổi' }}
                </button>
              </template>
            </div>
          </div>

          <!-- Thanh báo chưa lưu ghim cố định ngay dưới header -->
          <div
            v-if="isEditingUser && userChangedLabels.length > 0"
            class="dirty-summary-bar"
            style="margin: 0; border-radius: 0; border-left: none; border-right: none; border-top: none; flex-shrink: 0;"
          >
            <b>Chưa lưu ({{ userChangedLabels.length }}):</b> {{ userChangedLabels.join(', ') }}
          </div>

          <!-- Nội dung hồ sơ -->
          <div class="detail-body">
            <div v-if="isModalProfileLoading && !isEditingUser" class="modal-loading-state">
              <RefreshCw class="spin-icon modal-spin" />
              <span>Đang nạp thông tin hồ sơ...</span>
            </div>

      <!-- NỘI DUNG HỒ SƠ (XEM & SỬA THÔNG TIN LIÊN HỆ) -->
      <div v-else-if="selectedUser" class="modal-detail-content">
        <!-- 1. Thông tin cơ bản -->
        <section class="detail-section">
          <div class="section-heading">
            <User class="section-icon" />
            <h4>Thông tin tài khoản</h4>
          </div>
          <div v-if="!isEditingUser" class="field-grid">
            <div class="field-item">
              <span class="field-lbl">Email</span>
              <b class="field-val">{{ selectedUser.email }}</b>
            </div>
            <div class="field-item">
              <span class="field-lbl">Họ và tên</span>
              <b class="field-val">{{ selectedUser.full_name || '—' }}</b>
            </div>
            <div class="field-item">
              <span class="field-lbl">Số điện thoại</span>
              <b class="field-val">{{ selectedUser.phone || activeProfile?.phone || '—' }}</b>
            </div>
            <div class="field-item">
              <span class="field-lbl">Ngày tạo tài khoản</span>
              <span class="field-val">{{ formatLocalDateTime(selectedUser.created_at) }}</span>
            </div>
          </div>
          <form v-else id="editUserForm" @submit.prevent="saveUserChanges">
            <div class="field-grid">
              <div class="field-item">
                <label class="field-lbl">Email tài khoản</label>
                <input
                  :value="selectedUser?.email"
                  type="text"
                  class="form-input"
                  disabled
                />
                <small class="field-hint">Email đăng nhập không thể thay đổi</small>
              </div>
              <div class="field-item">
                <label class="field-lbl">Họ và tên</label>
                <input
                  v-model="editFullName"
                  type="text"
                  class="form-input"
                  :class="{ 'is-dirty-input': userDirtyMap.fullName }"
                  placeholder="Nhập họ và tên..."
                />
              </div>
              <div class="field-item">
                <label class="field-lbl">Số điện thoại</label>
                <input
                  v-model="editPhone"
                  type="tel"
                  class="form-input"
                  :class="{ 'is-dirty-input': userDirtyMap.phone }"
                  placeholder="Ví dụ: 0912345678"
                />
              </div>
            </div>
          </form>
        </section>

        <!-- 2. Thể trạng & Chỉ số BMI -->
        <section class="detail-section">
          <div class="section-heading">
            <Activity class="section-icon" />
            <h4>Thể trạng &amp; Chỉ số thể chất</h4>
          </div>
          <div class="field-grid">
            <div class="field-item">
              <span class="field-lbl">Chiều cao</span>
              <span class="field-val">
                {{ activeProfile?.height_cm ? `${activeProfile.height_cm} cm` : '—' }}
              </span>
            </div>
            <div class="field-item">
              <span class="field-lbl">Cân nặng</span>
              <span class="field-val">
                {{ activeProfile?.weight_kg ? `${activeProfile.weight_kg} kg` : '—' }}
              </span>
            </div>
            <div class="field-item">
              <span class="field-lbl">Chỉ số BMI</span>
              <span class="field-val bmi-val">
                <b>{{ activeProfile?.bmi != null ? activeProfile.bmi : '—' }}</b>
                <Chip v-if="activeProfile?.bmi_category" variant="default">
                  {{ BMI_CATEGORY_MAP[activeProfile.bmi_category] || activeProfile.bmi_category }}
                </Chip>
              </span>
            </div>
            <div class="field-item">
              <span class="field-lbl">Giới tính</span>
              <span class="field-val">
                {{ activeProfile?.gender ? (GENDER_MAP[activeProfile.gender] || activeProfile.gender) : '—' }}
              </span>
            </div>
            <div class="field-item">
              <span class="field-lbl">Năm sinh</span>
              <span class="field-val">{{ activeProfile?.birth_year || '—' }}</span>
            </div>
            <div class="field-item">
              <span class="field-lbl">Mức độ vận động</span>
              <span class="field-val">
                {{ activeProfile?.activity_level ? (ACTIVITY_LEVEL_MAP[activeProfile.activity_level] || activeProfile.activity_level) : '—' }}
              </span>
            </div>
          </div>
        </section>

        <!-- 2.5 Món ăn yêu thích -->
        <section class="detail-section">
          <div class="section-heading" style="justify-content: space-between;">
            <div style="display: flex; align-items: center; gap: 8px;">
              <Heart class="section-icon text-warn" />
              <h4>Món ăn yêu thích ({{ userFavourites.length }})</h4>
            </div>
            <button
              v-if="userFavourites.length > FAV_PREVIEW_LIMIT"
              type="button"
              class="btn btn-secondary btn-sm"
              @click="showAllFavDishes = !showAllFavDishes"
            >
              {{ showAllFavDishes ? 'Thu gọn' : `Xem thêm ${userFavourites.length - FAV_PREVIEW_LIMIT} món` }}
            </button>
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
              Thử lại
            </button>
          </div>

          <div v-else-if="userFavourites.length === 0" class="text-mut">
            Chưa có món yêu thích
          </div>

          <div
            v-else
            class="fav-dishes-grid"
            :style="showAllFavDishes ? 'max-height: 250px; overflow-y: auto; padding-right: 4px;' : ''"
          >
            <div v-for="fav in visibleFavDishes" :key="fav.id" class="fav-dish-card">
              <b class="fav-dish-name">{{ fav.dish?.name || `Món ăn #${fav.dish_id}` }}</b>
              <div class="fav-dish-meta">
                <span v-if="fav.dish?.price" class="fav-dish-price">
                  {{ fav.dish.price.toLocaleString('vi-VN') }} đ
                </span>
                <span class="fav-dish-date">
                  Đã lưu: {{ formatLocalDateTime(fav.created_at) }}
                </span>
              </div>
            </div>
          </div>
        </section>

        <!-- 2.6 Quán ăn yêu thích -->
        <section class="detail-section">
          <div class="section-heading" style="justify-content: space-between;">
            <div style="display: flex; align-items: center; gap: 8px;">
              <Store class="section-icon" />
              <h4>Quán ăn yêu thích ({{ userFavRestaurants.length }})</h4>
            </div>
            <button
              v-if="userFavRestaurants.length > FAV_PREVIEW_LIMIT"
              type="button"
              class="btn btn-secondary btn-sm"
              @click="showAllFavRestaurants = !showAllFavRestaurants"
            >
              {{ showAllFavRestaurants ? 'Thu gọn' : `Xem thêm ${userFavRestaurants.length - FAV_PREVIEW_LIMIT} quán` }}
            </button>
          </div>

          <div v-if="favRestaurantsLoading" class="fav-loading">
            <div class="mini-skeleton-chip" style="width: 160px;"></div>
            <div class="mini-skeleton-chip" style="width: 200px;"></div>
          </div>

          <div v-else-if="favRestaurantsError" class="fav-error-box">
            <span>{{ favRestaurantsError }}</span>
            <button
              type="button"
              class="btn btn-secondary btn-sm"
              @click="fetchUserFavRestaurants(selectedUser.id)"
            >
              Thử lại
            </button>
          </div>

          <div v-else-if="userFavRestaurants.length === 0" class="text-mut">
            Chưa có quán ăn yêu thích
          </div>

          <div
            v-else
            class="fav-dishes-grid"
            :style="showAllFavRestaurants ? 'max-height: 250px; overflow-y: auto; padding-right: 4px;' : ''"
          >
            <div v-for="fav in visibleFavRestaurants" :key="fav.id" class="fav-dish-card">
              <b class="fav-dish-name">{{ fav.restaurant?.name || `Quán ăn #${fav.restaurant_id}` }}</b>
              <div class="fav-dish-meta">
                <span v-if="fav.restaurant?.address" class="fav-dish-date" style="display: block;">
                  {{ fav.restaurant.address }}
                </span>
                <span class="fav-dish-date">
                  Đã lưu: {{ formatLocalDateTime(fav.created_at) }}
                </span>
              </div>
            </div>
          </div>
        </section>

        <!-- 3. Mục tiêu & Chế độ ăn -->
        <section class="detail-section">
          <div class="section-heading">
            <Heart class="section-icon" />
            <h4>Mục tiêu sức khỏe &amp; Chế độ ăn</h4>
          </div>
          <div class="field-grid">
            <div class="field-item full-width">
              <span class="field-lbl">Mục tiêu dinh dưỡng</span>
              <div class="field-val">
                <Chip v-if="activeProfile?.target_goal" variant="ok">
                  {{ TARGET_GOAL_MAP[activeProfile.target_goal] || activeProfile.target_goal }}
                </Chip>
                <span v-else class="text-mut">—</span>
              </div>
            </div>
            <div class="field-item full-width">
              <span class="field-lbl">Chế độ ăn kiêng / Sở thích</span>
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
                <span v-else class="text-mut">—</span>
              </div>
            </div>
          </div>
        </section>

        <!-- 4. Dị ứng -->
        <section class="detail-section">
          <div class="section-heading">
            <ShieldAlert class="section-icon text-warn" />
            <h4>Thành phần dị ứng</h4>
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
            <span v-else class="text-mut">Không có ghi nhận thành phần dị ứng</span>
          </div>
        </section>

        <!-- 5. Khẩu vị & Ngân sách -->
        <section class="detail-section">
          <div class="section-heading">
            <UtensilsCrossed class="section-icon" />
            <h4>Khẩu vị &amp; Ngân sách</h4>
          </div>
          <div class="field-grid">
            <div class="field-item">
              <span class="field-lbl">Độ cay thích hợp</span>
              <span class="field-val">
                {{ activeProfile?.spicy_tolerance ? (SPICY_MAP[activeProfile.spicy_tolerance] || activeProfile.spicy_tolerance) : '—' }}
              </span>
            </div>
            <div class="field-item">
              <span class="field-lbl">Khung chi tiêu</span>
              <span class="field-val">
                {{ activeProfile?.budget_range ? (BUDGET_MAP[activeProfile.budget_range] || activeProfile.budget_range) : '—' }}
              </span>
            </div>
            <!-- Favorite categories if matched -->
            <div
              v-if="activeProfile?.favorite_category_ids && activeProfile.favorite_category_ids.length > 0"
              class="field-item full-width"
            >
              <span class="field-lbl">Nhóm món yêu thích</span>
              <div class="field-val chip-list">
                <Chip
                  v-for="cid in activeProfile.favorite_category_ids"
                  :key="cid"
                  variant="default"
                >
                  {{ categoryMap.get(cid) || `Nhóm #${cid}` }}
                </Chip>
              </div>
            </div>
          </div>
        </section>
      </div>
          </div>
        </div>
        </Transition>
      </div>
    </div>

    <!-- ConfirmDialog: Xác nhận hủy thay đổi khi đang sửa -->
    <ConfirmDialog
      v-model="showCancelEditConfirm"
      title="Hủy các thay đổi?"
      message="Bạn đang có các thông tin đã chỉnh sửa nhưng chưa lưu. Bạn có chắc chắn muốn hủy và quay về chế độ xem không?"
      confirm-text="Hủy thay đổi"
      cancel-text="Tiếp tục sửa"
      :danger="true"
      @confirm="confirmCancelEdit"
    />

    <!-- ConfirmDialog: Xác nhận xóa người dùng -->
    <ConfirmDialog
      v-model="showDeleteUserConfirm"
      title="Xác nhận xóa tài khoản người dùng"
      :message="`Bạn có chắc chắn muốn xóa vĩnh viễn tài khoản '${deletingUser?.email}' (${deletingUser?.full_name || 'Chưa đặt tên'})? Toàn bộ hồ sơ sức khỏe, danh mục yêu thích và tùy chọn của người dùng này sẽ bị xóa khỏi hệ thống.`"
      confirm-text="Xóa vĩnh viễn"
      cancel-text="Hủy"
      :danger="true"
      :loading="deleteUserLoading"
      @confirm="handleDeleteUserSubmit"
    />
  </div>
</template>

<style scoped src="../../assets/users-tab.css">
</style>
