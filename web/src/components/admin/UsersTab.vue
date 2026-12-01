<script setup lang="ts">
import { ref, computed, watch, onMounted } from 'vue';
import type { AdminUser, AllergenRule, UserProfile, Category, FavouriteDish } from '../../types';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { normalizeText } from '../../utils/text';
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
  Check,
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

// Format local date: dd/MM/yyyy HH:mm (day first, time after, local browser time, never UTC)
function formatLocalDateTime(dateStr?: string | null): string {
  if (!dateStr) return '—';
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
  maintain: 'Duy trì vóc dáng',
  lose_weight: 'Giảm cân',
  gain_muscle: 'Tăng cơ',
  eat_healthy: 'Ăn lành mạnh',
};

const DIETARY_MAP: Record<string, string> = {
  clean_eating: 'Clean eating',
  vegetarian: 'Ăn chay',
  vegan: 'Thuần chay',
  low_carb: 'Low carb',
  keto: 'Keto',
};

const GENDER_MAP: Record<string, string> = {
  male: 'Nam',
  female: 'Nữ',
  other: 'Khác',
};

const ACTIVITY_LEVEL_MAP: Record<string, string> = {
  sedentary: 'Ít vận động',
  light: 'Vận động nhẹ',
  moderate: 'Vận động vừa',
  active: 'Năng động',
  very_active: 'Rất năng động',
};

const SPICY_MAP: Record<string, string> = {
  none: 'Không ăn cay',
  mild: 'Cay nhẹ',
  medium: 'Cay vừa',
  hot: 'Cay nhiều',
};

const BUDGET_MAP: Record<string, string> = {
  budget: 'Tiết kiệm',
  moderate: 'Vừa phải',
  premium: 'Cao cấp',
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
        gender: u.gender as any,
        birth_year: u.birth_year,
        activity_level: u.activity_level as any,
        target_goal: u.target_goal as any,
        favorite_category_ids: u.favorite_category_ids || [],
        dietary_preferences: u.dietary_preferences || [],
        spicy_tolerance: u.spicy_tolerance as any,
        allergies: u.allergies || [],
        budget_range: u.budget_range as any,
        is_onboarded: u.is_onboarded ?? false,
        created_at: u.created_at,
        updated_at: u.created_at,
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
  showToast('Đã làm mới danh sách người dùng và hồ sơ!');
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
    favouritesError.value = err?.message || 'Không thể nạp danh sách món yêu thích';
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
  { key: 'clean_eating', label: 'Ăn sạch' },
  { key: 'light', label: 'Ăn thanh đạm' },
  { key: 'less_oil', label: 'Ít dầu mỡ' },
  { key: 'low_carb', label: 'Ít tinh bột' },
  { key: 'keto', label: 'Chế độ Keto' },
  { key: 'vegetarian', label: 'Ăn chay' },
  { key: 'vegan', label: 'Thuần chay' },
  { key: 'high_protein', label: 'Nhiều đạm' },
];

const allergenRules = ref<AllergenRule[]>([]);
const allergySearch = ref('');
const dynamicDietaryTags = ref<string[]>([]);

async function loadDynamicAllergens() {
  try {
    const [cfgRes, tagsRes] = await Promise.allSettled([
      api.getAlgorithmConfig(),
      api.getDishTags(),
    ]);
    if (tagsRes.status === 'fulfilled' && tagsRes.value?.dietary_tags) {
      dynamicDietaryTags.value = tagsRes.value.dietary_tags;
    }
    if (cfgRes.status === 'fulfilled' && cfgRes.value?.allergen_rules?.length) {
      allergenRules.value = cfgRes.value.allergen_rules;
      return;
    }
  } catch {
    // fallback bên dưới
  }
  try {
    const names = (await api.getAllergenOptions()) || [];
    allergenRules.value = names.map((name) => ({
      name,
      aliases: [],
      children: [],
      name_keywords: [],
      exclude_keywords: [],
    }));
  } catch {
    // ignore
  }
}

onMounted(loadDynamicAllergens);

const availableDiets = computed(() => {
  const seen = new Set<string>();
  const list: Array<{ key: string; label: string }> = [];
  for (const d of AVAILABLE_DIETS) {
    seen.add(d.key.toLowerCase());
    list.push(d);
  }
  for (const raw of [...dynamicDietaryTags.value, ...editDietaryPreferences.value]) {
    const clean = (raw || '').trim();
    if (!clean) continue;
    const cf = clean.toLowerCase();
    if (!seen.has(cf)) {
      seen.add(cf);
      list.push({ key: clean, label: DIETARY_MAP[clean] || clean });
    }
  }
  return list;
});

const groupedAllergies = computed(() => {
  const q = normalizeText(allergySearch.value);
  const groups: Array<{ key: string; label: string; hint?: string }> = [];
  const items: Array<{ key: string; label: string; hint?: string }> = [];
  const knownLower = new Set<string>();
  const hiddenNestedLower = new Set<string>();
  const childrenMap = new Map<string, Set<string>>();

  // Ẩn nhãn con thuộc nhóm cha khác và nhóm nhỏ nằm gọn trong nhóm lớn hơn để tránh trùng lặp
  for (const r of allergenRules.value) {
    const clean = (r.name || '').trim();
    const cf = clean.toLowerCase();
    if (!cf) continue;
    for (const al of r.aliases || []) {
      const alCf = (al || '').trim().toLowerCase();
      if (alCf && alCf !== cf) hiddenNestedLower.add(alCf);
    }
    const chSet = new Set<string>();
    for (const ch of r.children || []) {
      const chCf = (ch || '').trim().toLowerCase();
      if (chCf && chCf !== cf) {
        hiddenNestedLower.add(chCf);
        chSet.add(chCf);
      }
    }
    if (chSet.size > 0) childrenMap.set(cf, chSet);
  }

  for (const [subName, subSet] of childrenMap.entries()) {
    for (const [supName, supSet] of childrenMap.entries()) {
      if (subName === supName) continue;
      const isSubset = [...subSet].every((x) => supSet.has(x));
      if (isSubset && (subSet.size < supSet.size || supName < subName)) {
        hiddenNestedLower.add(subName);
        break;
      }
    }
  }

  for (const r of allergenRules.value) {
    const clean = (r.name || '').trim();
    if (!clean) continue;
    const cf = clean.toLowerCase();
    if (knownLower.has(cf) || hiddenNestedLower.has(cf)) continue;
    knownLower.add(cf);

    const hintParts = [
      ...(r.aliases || []),
      ...(r.children || []),
    ];
    const matchTarget = normalizeText(`${clean} ${hintParts.join(' ')}`);
    if (q && !matchTarget.includes(q)) continue;

    const childHint = r.children?.length ? `Bao gồm: ${r.children.join(', ')}` : '';
    const aliasHint = r.aliases?.length ? `Tên khác: ${r.aliases.join(', ')}` : '';
    const entry = {
      key: clean,
      label: clean,
      hint: [childHint, aliasHint].filter(Boolean).join(' • ') || undefined,
    };
    if (r.children && r.children.length > 0) {
      groups.push(entry);
    } else {
      items.push(entry);
    }
  }

  const extras: Array<{ key: string; label: string }> = [];
  for (const saved of editAllergies.value) {
    const clean = (saved || '').trim();
    if (!clean || knownLower.has(clean.toLowerCase())) continue;
    if (q && !normalizeText(clean).includes(q)) continue;
    extras.push({ key: clean, label: clean });
  }

  return { groups, items, extras };
});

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
    showToast('Chiều cao không hợp lệ');
    return;
  }
  if (editWeightKg.value != null && (isNaN(Number(editWeightKg.value)) || Number(editWeightKg.value) < 0)) {
    showToast('Cân nặng không hợp lệ');
    return;
  }
  if (editBirthYear.value != null && (isNaN(Number(editBirthYear.value)) || Number(editBirthYear.value) < 1900)) {
    showToast('Năm sinh không hợp lệ');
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
    showToast('Cập nhật hồ sơ người dùng thành công!');
  } catch (err: any) {
    showToast(err?.message || 'Không thể cập nhật hồ sơ người dùng');
  } finally {
    userSaving.value = false;
  }
}

// ====================================================
// USER DETAIL SELECTION (MASTER-DETAIL)
// ====================================================
const selectedUser = ref<AdminUser | null>(null);

function selectUser(u: AdminUser) {
  if (selectedUser.value?.id === u.id) return;
  selectedUser.value = u;
  isEditingUser.value = false;
  fetchSingleProfile(u.id);
  fetchUserFavourites(u.id);
}

// Auto-select first user when list loads or selected user is removed
watch(
  () => filteredUsers.value,
  (list) => {
    if (list.length === 0) {
      if (!selectedUser.value || !props.users.some((u) => u.id === selectedUser.value?.id)) {
        selectedUser.value = null;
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
  } catch (err: any) {
    showToast(err?.message || 'Không thể xóa tài khoản người dùng');
  } finally {
    deleteUserLoading.value = false;
  }
}

const statusUpdating = ref(false);

async function handleToggleUserStatus(u: AdminUser) {
  if (statusUpdating.value) return;
  const nextStatus: 'active' | 'banned' = u.status === 'banned' ? 'active' : 'banned';
  statusUpdating.value = true;
  try {
    const updated = await api.updateUserStatus(u.id, nextStatus);
    u.status = updated.status;
    if (selectedUser.value?.id === u.id) {
      selectedUser.value = { ...selectedUser.value, status: updated.status };
    }
    showToast(
      nextStatus === 'banned'
        ? `Đã khóa tài khoản "${u.email}"`
        : `Đã mở khóa tài khoản "${u.email}"`,
    );
  } catch (err: any) {
    showToast(err?.message || 'Không thể cập nhật trạng thái tài khoản');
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
      subtitle="Quản lý danh sách thực khách, thể trạng và mục tiêu ăn uống cá nhân hóa"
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

        <!-- Trạng thái loading / error / list -->
        <div v-if="loading && users.length === 0" class="master-empty">
          Đang tải danh sách...
        </div>
        <div v-else-if="error && users.length === 0" class="master-empty">
          <p class="text-bad">{{ error }}</p>
          <button type="button" class="btn btn-secondary btn-sm" @click="emit('retry')">
            Thử lại
          </button>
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
                <span v-if="u.status === 'banned'" style="color: #dc2626; font-size: 11px; margin-left: 4px;">(Đã khóa)</span>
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
        <div v-if="!selectedUser" class="empty-detail-guide">
          <User class="guide-icon" />
          <h4>Chưa chọn người dùng</h4>
          <p>Chọn một người dùng ở danh sách bên trái để xem hồ sơ sức khỏe, dị ứng và món yêu thích.</p>
        </div>

        <template v-else>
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
                <Chip :variant="selectedUser.status === 'banned' ? 'bad' : 'ok'">
                  {{ selectedUser.status === 'banned' ? 'Đã khóa' : 'Hoạt động' }}
                </Chip>
                <button
                  type="button"
                  class="btn btn-secondary"
                  :disabled="statusUpdating"
                  :title="selectedUser.status === 'banned' ? 'Mở khóa tài khoản' : 'Khóa tài khoản'"
                  @click="handleToggleUserStatus(selectedUser)"
                >
                  <Unlock v-if="selectedUser.status === 'banned'" class="btn-icon" />
                  <Lock v-else class="btn-icon" />
                  <span>{{ selectedUser.status === 'banned' ? 'Mở khóa' : 'Khóa' }}</span>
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

          <!-- Nội dung hồ sơ -->
          <div class="detail-body">
            <div v-if="isModalProfileLoading && !isEditingUser" class="modal-loading-state">
              <RefreshCw class="spin-icon modal-spin" />
              <span>Đang nạp thông tin hồ sơ...</span>
            </div>

      <!-- CHẾ ĐỘ 1: XEM CHI TIẾT (READ-ONLY) -->
      <div v-else-if="selectedUser && !isEditingUser" class="modal-detail-content">
        <!-- 1. Thông tin cơ bản -->
        <section class="detail-section">
          <div class="section-heading">
            <User class="section-icon" />
            <h4>Thông tin tài khoản</h4>
          </div>
          <div class="field-grid">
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

        <!-- 2.5 Món ăn yêu thích (Tách biệt lỗi, có Thử lại riêng) -->
        <section class="detail-section">
          <div class="section-heading">
            <Heart class="section-icon text-warn" />
            <h4>Món ăn yêu thích ({{ userFavourites.length }})</h4>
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

          <div v-else class="fav-dishes-grid">
            <div v-for="fav in userFavourites" :key="fav.id" class="fav-dish-card">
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

      <!-- CHẾ ĐỘ 2: CHỈNH SỬA HỒ SƠ (FORM EDIT) -->
      <form v-else id="editUserForm" class="modal-detail-content" @submit.prevent="saveUserChanges">
        <!-- 1. Thông tin cơ bản -->
        <section class="detail-section">
          <div class="section-heading">
            <User class="section-icon" />
            <h4>Thông tin cơ bản</h4>
          </div>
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
                placeholder="Nhập họ và tên..."
              />
            </div>
            <div class="field-item">
              <label class="field-lbl">Số điện thoại</label>
              <input
                v-model="editPhone"
                type="tel"
                class="form-input"
                placeholder="Ví dụ: 0912345678"
              />
            </div>
          </div>
        </section>

        <!-- 2. Thể chất & Mục tiêu dinh dưỡng -->
        <section class="detail-section">
          <div class="section-heading">
            <Activity class="section-icon" />
            <h4>Thể chất &amp; Mục tiêu dinh dưỡng</h4>
          </div>
          <div class="field-grid-3">
            <div class="field-item">
              <label class="field-lbl">Chiều cao (cm)</label>
              <input
                v-model.number="editHeightCm"
                type="number"
                min="50"
                max="260"
                class="form-input"
                placeholder="Ví dụ: 170"
              />
            </div>
            <div class="field-item">
              <label class="field-lbl">Cân nặng (kg)</label>
              <input
                v-model.number="editWeightKg"
                type="number"
                min="10"
                max="500"
                step="0.5"
                class="form-input"
                placeholder="Ví dụ: 65"
              />
            </div>
            <div class="field-item">
              <label class="field-lbl">Năm sinh</label>
              <input
                v-model.number="editBirthYear"
                type="number"
                min="1920"
                max="2026"
                class="form-input"
                placeholder="Ví dụ: 1998"
              />
            </div>
          </div>

          <div class="field-grid-3" style="margin-top: 10px;">
            <div class="field-item">
              <label class="field-lbl">Giới tính</label>
              <select v-model="editGender" class="form-input">
                <option value="">Chưa chọn</option>
                <option value="male">Nam</option>
                <option value="female">Nữ</option>
                <option value="other">Khác</option>
              </select>
            </div>
            <div class="field-item">
              <label class="field-lbl">Mức độ vận động</label>
              <select v-model="editActivityLevel" class="form-input">
                <option value="">Chưa chọn</option>
                <option value="sedentary">Ít vận động</option>
                <option value="light">Vận động nhẹ</option>
                <option value="moderate">Vận động vừa</option>
                <option value="active">Năng động</option>
                <option value="very_active">Cường độ cao</option>
              </select>
            </div>
            <div class="field-item">
              <label class="field-lbl">Mục tiêu dinh dưỡng</label>
              <select v-model="editTargetGoal" class="form-input">
                <option value="">Chưa chọn</option>
                <option value="maintain">Duy trì vóc dáng</option>
                <option value="lose_weight">Giảm cân &amp; Đốt mỡ</option>
                <option value="gain_muscle">Tăng cơ &amp; Bổ sung đạm</option>
                <option value="eat_healthy">Ăn lành mạnh</option>
              </select>
            </div>
          </div>
        </section>

        <!-- 3. Khẩu vị & Ngân sách -->
        <section class="detail-section">
          <div class="section-heading">
            <UtensilsCrossed class="section-icon" />
            <h4>Khẩu vị &amp; Chế độ ăn uống</h4>
          </div>
          <div class="field-grid">
            <div class="field-item">
              <label class="field-lbl">Khẩu vị ăn cay</label>
              <select v-model="editSpicyTolerance" class="form-input">
                <option value="">Chưa chọn</option>
                <option value="none">Không ăn cay</option>
                <option value="mild">Cay nhẹ</option>
                <option value="medium">Cay vừa</option>
                <option value="hot">Rất cay</option>
              </select>
            </div>
            <div class="field-item">
              <label class="field-lbl">Ngân sách mỗi bữa</label>
              <select v-model="editBudgetRange" class="form-input">
                <option value="">Chưa chọn</option>
                <option value="budget">Tiết kiệm, dưới 50.000đ</option>
                <option value="moderate">Vừa phải, 50.000đ - 100.000đ</option>
                <option value="premium">Cao cấp, trên 100.000đ</option>
              </select>
            </div>
          </div>

          <!-- Chế độ ăn kiêng / Sở thích -->
          <div class="tag-selector-group" style="margin-top: 12px;">
            <label class="field-lbl">Chế độ ăn kiêng / Sở thích:</label>
            <div class="tag-selector-list">
              <button
                v-for="diet in availableDiets"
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

          <!-- Dị ứng thực phẩm -->
          <div class="tag-selector-group" style="margin-top: 14px;">
            <div style="display: flex; flex-wrap: wrap; justify-content: space-between; align-items: center; gap: 8px;">
              <label class="field-lbl" style="margin: 0;">
                Dị ứng thực phẩm (Đã chọn: {{ editAllergies.length }})
              </label>
              <label class="srch" style="max-width: 240px; min-width: 160px;">
                <Search class="srch-icon" />
                <input v-model="allergySearch" type="text" placeholder="Lọc nhanh dị ứng..." style="padding: 5px 0; font-size: 12.5px;" />
              </label>
            </div>

            <div v-if="groupedAllergies.groups.length > 0" class="allergy-group-block">
              <span class="allergy-group-title">Nhóm dị ứng tổng quát</span>
              <div class="tag-selector-list">
                <button
                  v-for="alg in groupedAllergies.groups"
                  :key="alg.key"
                  type="button"
                  class="tag-toggle-btn tag-allergy-btn"
                  :class="{ active: editAllergies.includes(alg.key) }"
                  :title="alg.hint"
                  @click="toggleAllergy(alg.key)"
                >
                  <Check v-if="editAllergies.includes(alg.key)" style="width: 13px; height: 13px;" />
                  <span>{{ alg.label }}</span>
                </button>
              </div>
            </div>

            <div v-if="groupedAllergies.items.length > 0" class="allergy-group-block">
              <span class="allergy-group-title">Thành phần dị ứng cụ thể</span>
              <div class="tag-selector-list">
                <button
                  v-for="alg in groupedAllergies.items"
                  :key="alg.key"
                  type="button"
                  class="tag-toggle-btn tag-allergy-btn"
                  :class="{ active: editAllergies.includes(alg.key) }"
                  :title="alg.hint"
                  @click="toggleAllergy(alg.key)"
                >
                  <Check v-if="editAllergies.includes(alg.key)" style="width: 13px; height: 13px;" />
                  <span>{{ alg.label }}</span>
                </button>
              </div>
            </div>

            <div v-if="groupedAllergies.extras.length > 0" class="allergy-group-block">
              <span class="allergy-group-title">Giá trị khác đã lưu trên hồ sơ</span>
              <div class="tag-selector-list">
                <button
                  v-for="alg in groupedAllergies.extras"
                  :key="alg.key"
                  type="button"
                  class="tag-toggle-btn tag-allergy-btn"
                  :class="{ active: editAllergies.includes(alg.key) }"
                  @click="toggleAllergy(alg.key)"
                >
                  <Check v-if="editAllergies.includes(alg.key)" style="width: 13px; height: 13px;" />
                  <span>{{ alg.label }}</span>
                </button>
              </div>
            </div>
          </div>
        </section>
      </form>
          </div>
        </template>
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
