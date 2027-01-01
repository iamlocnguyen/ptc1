<script setup lang="ts">
import { ref, computed, watch, onMounted, onUnmounted } from 'vue';
import type { Restaurant, ServiceLicenseType } from '../../types';
import { getErrorMessage } from '../../types/errors';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import BaseModal from '../common/BaseModal.vue';
import { Upload, Trash2, Check, X, RefreshCw, Image as ImageIcon, Eye, EyeOff, ExternalLink, Loader2, ChevronRight } from 'lucide-vue-next';

const MAX_SELECTABLE = 8;

const props = withDefaults(
  defineProps<{
    modelValue: string[];
    dirty?: boolean;
    restaurantId?: number | null;
    savedLicenses?: string[];
    proofImages?: Record<string, string>;
    pendingProofFiles?: Record<string, File>;
  }>(),
  {
    dirty: false,
    restaurantId: null,
    savedLicenses: () => [],
    proofImages: () => ({}),
    pendingProofFiles: () => ({}),
  },
);

const emit = defineEmits<{
  (e: 'update:modelValue', value: string[]): void;
  (e: 'update:pendingProofFiles', value: Record<string, File>): void;
  (e: 'proofUpdated', restaurant: Restaurant): void;
  (e: 'catalogChanged'): void;
}>();

const { showToast } = useToast();

const catalog = ref<ServiceLicenseType[]>([]);
const loading = ref(false);
const loadError = ref<string | null>(null);

// Quick-add inline form
const showQuickAdd = ref(false);
const newLabel = ref('');
const newImageFile = ref<File | null>(null);
const newImagePreview = ref<string | null>(null);
const creating = ref(false);
const createError = ref<string | null>(null);
const quickFileInput = ref<HTMLInputElement | null>(null);

// Manage modal
const showManageModal = ref(false);
const editingId = ref<number | null>(null);
const editingLabel = ref('');
const busyId = ref<number | null>(null);
const manageError = ref<string | null>(null);
const confirmHardDeleteItem = ref<ServiceLicenseType | null>(null);

const activeCatalog = computed(() => catalog.value.filter((item) => item.is_active));

const selectedSet = computed(() => new Set(props.modelValue || []));
const savedSet = computed(() => new Set(props.savedLicenses || []));
const showProofsModal = ref(false);
const proofCount = computed(() => selectedItems.value.filter((item) =>
  Boolean(props.pendingProofFiles?.[item.code] || props.proofImages?.[item.code]),
).length);

// Danh sách các chứng chỉ đang được chọn cho quán (giữ đúng thứ tự danh mục, kèm fallback nhãn nếu chưa kịp tải)
const selectedItems = computed(() => {
  const byCode = new Map(catalog.value.map((item) => [item.code, item]));
  return (props.modelValue || []).map((code) => {
    const found = byCode.get(code);
    return {
      code,
      label: found?.label || code,
      iconUrl: found?.image_url || null,
    };
  });
});

// Trạng thái tải ảnh minh chứng riêng cho từng chứng chỉ của quán
const proofUploadingCode = ref<string | null>(null);
const pendingPreviewUrls = ref<Record<string, string>>({});

/** Đồng bộ object URL xem trước cho các tệp ảnh minh chứng đang chờ lưu và giải phóng URL cũ tránh rò rỉ bộ nhớ. */
function syncPendingPreviewUrls(filesMap: Record<string, File>) {
  const nextUrls: Record<string, string> = {};
  for (const [code, url] of Object.entries(pendingPreviewUrls.value)) {
    if (!filesMap[code]) {
      URL.revokeObjectURL(url);
    }
  }
  for (const [code, file] of Object.entries(filesMap || {})) {
    if (pendingPreviewUrls.value[code]) {
      URL.revokeObjectURL(pendingPreviewUrls.value[code]);
    }
    nextUrls[code] = URL.createObjectURL(file);
  }
  pendingPreviewUrls.value = nextUrls;
}

watch(
  () => props.pendingProofFiles,
  (filesMap) => {
    syncPendingPreviewUrls(filesMap || {});
  },
  { immediate: true },
);

/** Trả về URL hiển thị ảnh minh chứng (ưu tiên tệp mới chọn chờ lưu, sau đó tới URL đã lưu trên server). */
function getProofPreviewUrl(code: string): string | null {
  return pendingPreviewUrls.value[code] || props.proofImages?.[code] || null;
}

function hasProof(code: string): boolean {
  return Boolean(props.pendingProofFiles?.[code] || props.proofImages?.[code]);
}

/** Xử lý chọn ảnh minh chứng giấy phép từ thiết bị cho 1 chứng chỉ cụ thể của quán (tự upload ngay nếu đã lưu hoặc giữ chờ khi bấm Lưu). */
async function handleProofFileChange(code: string, label: string, event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = '';
  if (!file) return;

  if (!['image/jpeg', 'image/jpg', 'image/png', 'image/webp'].includes(file.type.toLowerCase())) {
    showToast(`Ảnh minh chứng ${label} chỉ hỗ trợ JPG, PNG hoặc WEBP.`);
    return;
  }
  if (file.size > 10 * 1024 * 1024) {
    showToast(`Ảnh minh chứng ${label} vượt quá giới hạn 10MB.`);
    return;
  }

  // Nếu quán đã tồn tại VÀ chứng chỉ đã được lưu trên server -> tải lên ngay lập tức
  if (props.restaurantId && savedSet.value.has(code)) {
    proofUploadingCode.value = code;
    try {
      const updated = await api.uploadRestaurantLicenseProof(props.restaurantId, code, file);
      // Xoá bản pending cũ nếu có
      if (props.pendingProofFiles?.[code]) {
        const nextPending = { ...(props.pendingProofFiles || {}) };
        delete nextPending[code];
        emit('update:pendingProofFiles', nextPending);
      }
      emit('proofUpdated', updated);
      showToast(`Đã tải ảnh minh chứng ${label} thành công!`);
    } catch (err: unknown) {
      showToast(getErrorMessage(err, `Không thể tải ảnh minh chứng ${label}.`));
    } finally {
      proofUploadingCode.value = null;
    }
    return;
  }

  // Chế độ tạo quán mới hoặc chứng chỉ vừa tích chọn chưa bấm Lưu -> giữ file cục bộ để tự upload khi Lưu
  const nextPending = { ...(props.pendingProofFiles || {}), [code]: file };
  emit('update:pendingProofFiles', nextPending);
  showToast(`Đã chọn ảnh minh chứng ${label}. Bấm "Lưu" để tải lên hệ thống.`);
}

/** Gỡ ảnh minh chứng (xoá bản chờ lưu cục bộ hoặc gọi API xoá trên server). */
async function handleRemoveProof(code: string, label: string) {
  if (props.pendingProofFiles?.[code]) {
    const nextPending = { ...(props.pendingProofFiles || {}) };
    delete nextPending[code];
    emit('update:pendingProofFiles', nextPending);
    showToast(`Đã bỏ ảnh minh chứng ${label} đang chờ.`);
    return;
  }
  if (!props.restaurantId || !props.proofImages?.[code]) return;

  proofUploadingCode.value = code;
  try {
    const updated = await api.deleteRestaurantLicenseProof(props.restaurantId, code);
    emit('proofUpdated', updated);
    showToast(`Đã gỡ ảnh minh chứng ${label}.`);
  } catch (err: unknown) {
    showToast(getErrorMessage(err, `Không thể gỡ ảnh minh chứng ${label}.`));
  } finally {
    proofUploadingCode.value = null;
  }
}

/** Fixed 3 standard service license types per Table 3.22 (ATTP, PCCC, GPKD). */
async function fetchCatalog() {
  loading.value = false;
  loadError.value = null;
  const nowIso = new Date().toISOString();
  catalog.value = [
    { id: 1, code: 'ATTP', label: 'An toàn thực phẩm (ATTP)', image_url: null, sort_order: 1, is_active: true, usage_count: 0, created_at: nowIso, updated_at: nowIso },
    { id: 2, code: 'PCCC', label: 'Phòng cháy chữa cháy (PCCC)', image_url: null, sort_order: 2, is_active: true, usage_count: 0, created_at: nowIso, updated_at: nowIso },
    { id: 3, code: 'GPKD', label: 'Giấy phép kinh doanh (GPKD)', image_url: null, sort_order: 3, is_active: true, usage_count: 0, created_at: nowIso, updated_at: nowIso },
  ];
}

/** Bật/tắt chọn một nhãn cho quán ăn hiện tại (tối đa 8 nhãn). */
function toggleCode(code: string) {
  const current = [...(props.modelValue || [])];
  const idx = current.indexOf(code);
  if (idx >= 0) {
    current.splice(idx, 1);
    emit('update:modelValue', current);
    if (props.pendingProofFiles?.[code]) {
      const nextPending = { ...(props.pendingProofFiles || {}) };
      delete nextPending[code];
      emit('update:pendingProofFiles', nextPending);
    }
    return;
  }
  if (current.length >= MAX_SELECTABLE) {
    showToast(`Mỗi quán chỉ được gắn tối đa ${MAX_SELECTABLE} nhãn chứng nhận.`);
    return;
  }
  current.push(code);
  emit('update:modelValue', current);
}

/** Chọn tệp ảnh biểu tượng từ thiết bị cho nhãn mới (giống tải avatar). */
function handleQuickFileChange(event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0] || null;
  clearNewImagePreview();
  if (!file) return;
  if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
    createError.value = 'Chỉ hỗ trợ ảnh JPG, PNG hoặc WEBP.';
    input.value = '';
    return;
  }
  if (file.size > 10 * 1024 * 1024) {
    createError.value = 'Ảnh vượt quá giới hạn 10MB.';
    input.value = '';
    return;
  }
  createError.value = null;
  newImageFile.value = file;
  newImagePreview.value = URL.createObjectURL(file);
}

function clearNewImagePreview() {
  if (newImagePreview.value) {
    URL.revokeObjectURL(newImagePreview.value);
    newImagePreview.value = null;
  }
  newImageFile.value = null;
  if (quickFileInput.value) {
    quickFileInput.value.value = '';
  }
}

/** Tạo mới một nhãn chứng nhận ngay trên Web (kèm tải ảnh nếu có) và tự chọn cho quán hiện tại. */
async function submitQuickCreate() {
  const trimmed = newLabel.value.trim();
  if (trimmed.length < 2 || trimmed.length > 24) {
    createError.value = 'Tên nhãn phải từ 2 đến 24 ký tự.';
    return;
  }
  creating.value = true;
  createError.value = null;
  try {
    let created = await api.createServiceLicense({ label: trimmed });
    if (newImageFile.value) {
      try {
        created = await api.uploadServiceLicenseImage(created.id, newImageFile.value);
      } catch (uploadErr: unknown) {
        showToast(
          `Đã tạo nhãn "${created.label}" nhưng tải ảnh thất bại: ${getErrorMessage(uploadErr, 'Lỗi tải ảnh')}`,
        );
      }
    }
    await fetchCatalog();
    // Tự động chọn nhãn vừa tạo cho quán đang chỉnh sửa
    if (!selectedSet.value.has(created.code) && (props.modelValue?.length || 0) < MAX_SELECTABLE) {
      emit('update:modelValue', [...(props.modelValue || []), created.code]);
    }
    emit('catalogChanged');
    showToast(`Đã thêm nhãn "${created.label}" thành công!`);
    newLabel.value = '';
    clearNewImagePreview();
    showQuickAdd.value = false;
  } catch (err: unknown) {
    const msg = getErrorMessage(err, 'Không thể tạo nhãn mới.');
    // Nếu trùng nhãn đã tồn tại (409), tự chọn lại nhãn đó cho tiện thao tác
    const matched = catalog.value.find(
      (item) => item.label.trim().toLowerCase() === trimmed.toLowerCase(),
    );
    if (matched && matched.is_active) {
      if (!selectedSet.value.has(matched.code) && (props.modelValue?.length || 0) < MAX_SELECTABLE) {
        emit('update:modelValue', [...(props.modelValue || []), matched.code]);
      }
      showToast(`Nhãn "${matched.label}" đã tồn tại — đã tự chọn cho quán.`);
      newLabel.value = '';
      clearNewImagePreview();
      showQuickAdd.value = false;
      return;
    }
    createError.value = msg;
  } finally {
    creating.value = false;
  }
}

function startRename(item: ServiceLicenseType) {
  editingId.value = item.id;
  editingLabel.value = item.label;
  manageError.value = null;
}

function cancelRename() {
  editingId.value = null;
  editingLabel.value = '';
}

async function saveRename(item: ServiceLicenseType) {
  const trimmed = editingLabel.value.trim();
  if (trimmed.length < 2 || trimmed.length > 24) {
    manageError.value = 'Tên nhãn phải từ 2 đến 24 ký tự.';
    return;
  }
  busyId.value = item.id;
  manageError.value = null;
  try {
    await api.updateServiceLicense(item.id, { label: trimmed });
    await fetchCatalog();
    emit('catalogChanged');
    showToast(`Đã đổi tên nhãn thành "${trimmed}".`);
    cancelRename();
  } catch (err: unknown) {
    manageError.value = getErrorMessage(err, 'Không thể đổi tên nhãn.');
  } finally {
    busyId.value = null;
  }
}

/** Tải ảnh từ thiết bị cho một nhãn đã có trong danh mục (như đổi avatar). */
async function handleRowImageUpload(item: ServiceLicenseType, event: Event) {
  const input = event.target as HTMLInputElement;
  const file = input.files?.[0];
  input.value = '';
  if (!file) return;
  busyId.value = item.id;
  manageError.value = null;
  try {
    await api.uploadServiceLicenseImage(item.id, file);
    await fetchCatalog();
    emit('catalogChanged');
    showToast(`Đã cập nhật ảnh cho nhãn "${item.label}".`);
  } catch (err: unknown) {
    manageError.value = getErrorMessage(err, 'Không thể tải ảnh cho nhãn.');
  } finally {
    busyId.value = null;
  }
}

async function handleRemoveRowImage(item: ServiceLicenseType) {
  busyId.value = item.id;
  manageError.value = null;
  try {
    await api.deleteServiceLicenseImage(item.id);
    await fetchCatalog();
    emit('catalogChanged');
    showToast(`Đã gỡ ảnh khỏi nhãn "${item.label}".`);
  } catch (err: unknown) {
    manageError.value = getErrorMessage(err, 'Không thể gỡ ảnh.');
  } finally {
    busyId.value = null;
  }
}

async function toggleActive(item: ServiceLicenseType) {
  busyId.value = item.id;
  manageError.value = null;
  try {
    await api.updateServiceLicense(item.id, { is_active: !item.is_active });
    await fetchCatalog();
    if (item.is_active && selectedSet.value.has(item.code)) {
      emit(
        'update:modelValue',
        (props.modelValue || []).filter((c) => c !== item.code),
      );
    }
    emit('catalogChanged');
    showToast(item.is_active ? `Đã tạm ẩn nhãn "${item.label}".` : `Đã bật lại nhãn "${item.label}".`);
  } catch (err: unknown) {
    manageError.value = getErrorMessage(err, 'Không thể thay đổi trạng thái nhãn.');
  } finally {
    busyId.value = null;
  }
}

async function confirmHardDelete() {
  const item = confirmHardDeleteItem.value;
  if (!item) return;
  busyId.value = item.id;
  manageError.value = null;
  try {
    const res = await api.deleteServiceLicense(item.id, true);
    confirmHardDeleteItem.value = null;
    await fetchCatalog();
    if (selectedSet.value.has(item.code)) {
      emit(
        'update:modelValue',
        (props.modelValue || []).filter((c) => c !== item.code),
      );
    }
    emit('catalogChanged');
    showToast(res.message);
  } catch (err: unknown) {
    manageError.value = getErrorMessage(err, 'Không thể xoá nhãn.');
  } finally {
    busyId.value = null;
  }
}

onMounted(fetchCatalog);
onUnmounted(() => {
  clearNewImagePreview();
  for (const url of Object.values(pendingPreviewUrls.value)) {
    URL.revokeObjectURL(url);
  }
});

defineExpose({ fetchCatalog, openManageModal: () => { showManageModal.value = true; } });
</script>

<template>
  <div class="license-picker" :class="{ 'is-dirty-box': dirty }">
    <div class="license-picker-header">
      <span class="license-picker-hint">
        Chọn nhãn chứng nhận ({{ (modelValue || []).length }}/{{ MAX_SELECTABLE }})
      </span>
    </div>

    <!-- Trạng thái lỗi tải danh mục -->
    <div v-if="loadError" class="lic-error-row" role="alert">
      <span>{{ loadError }}</span>
      <button type="button" class="lic-retry-btn" @click="fetchCatalog">
        <RefreshCw :size="12" /> Thử lại
      </button>
    </div>

    <!-- Danh sách chip để chọn -->
    <div v-else class="license-chips-wrap">
      <span v-if="loading && activeCatalog.length === 0" class="lic-muted">
        Đang tải danh mục nhãn...
      </span>
      <button
        v-for="item in activeCatalog"
        :key="item.code"
        type="button"
        class="lic-chip"
        :class="{ 'lic-chip--selected': selectedSet.has(item.code) }"
        :title="`Mã: ${item.code}${selectedSet.has(item.code) ? (hasProof(item.code) ? ' · Đã có minh chứng' : ' · Chưa có minh chứng') : ''}`"
        @click="toggleCode(item.code)"
      >
        <img
          v-if="item.image_url"
          :src="item.image_url"
          :alt="item.label"
          class="lic-chip-img"
        />
        <Check v-if="selectedSet.has(item.code)" :size="13" />
        <span>{{ item.label }}</span>
        <span
          v-if="selectedSet.has(item.code) && hasProof(item.code)"
          class="lic-proof-indicator"
          aria-label="Đã có ảnh minh chứng"
        />
      </button>
      <span v-if="!loading && activeCatalog.length === 0" class="lic-muted">
        Chưa có nhãn nào. Bấm "Thêm nhãn" để tạo mới.
      </span>
    </div>

    <!-- Khu vực tải ảnh minh chứng riêng của quán cho từng chứng chỉ đã chọn (ATTP, PCCC, chứng chỉ mới...) -->
    <div v-if="selectedItems.length > 0" class="lic-proofs-box">
      <button
        type="button"
        class="lic-proofs-toggle"
        @click="showProofsModal = true"
      >
        <span class="lic-proofs-title">Ảnh minh chứng · {{ proofCount }}/{{ selectedItems.length }}</span>
        <ChevronRight :size="15" />
      </button>
    </div>

    <BaseModal v-model="showProofsModal" title="Ảnh minh chứng của quán" size="md">
      <div class="lic-proofs-modal">
        <span class="lic-proofs-hint">PNG, JPG, WEBP (tối đa 10MB cho mỗi ảnh)</span>
        <div class="lic-proofs-list">
          <div v-for="item in selectedItems" :key="item.code" class="lic-proof-row">
            <div class="lic-proof-thumb-wrap">
              <a
                v-if="proofImages?.[item.code] && !pendingPreviewUrls[item.code]"
                :href="proofImages[item.code]"
                target="_blank"
                rel="noopener noreferrer"
                class="lic-proof-thumb-link"
                :title="`Xem ảnh ${item.label} kích thước gốc`"
              >
                <img :src="proofImages[item.code]" :alt="`Ảnh ${item.label}`" class="lic-proof-thumb" />
              </a>
              <img
                v-else-if="getProofPreviewUrl(item.code)"
                :src="getProofPreviewUrl(item.code)!"
                :alt="`Xem trước ${item.label}`"
                class="lic-proof-thumb"
              />
              <div v-else class="lic-proof-thumb-empty">
                <ImageIcon :size="15" />
              </div>
            </div>

            <div class="lic-proof-info">
              <div class="lic-proof-label">{{ item.label }}</div>
              <div class="lic-proof-status">
                <span v-if="proofUploadingCode === item.code" class="lic-proof-badge lic-proof-badge--busy">
                  Đang tải ảnh lên...
                </span>
                <span v-else-if="pendingPreviewUrls[item.code]" class="lic-proof-badge lic-proof-badge--pending">
                  Đã chọn ảnh · Chờ bấm Lưu
                </span>
                <span v-else-if="proofImages?.[item.code]" class="lic-proof-badge lic-proof-badge--saved">
                  Đã có ảnh minh chứng
                </span>
                <span v-else class="lic-proof-muted">Chưa tải ảnh minh chứng</span>
              </div>
            </div>

            <div class="lic-proof-actions">
              <a
                v-if="proofImages?.[item.code] && !pendingPreviewUrls[item.code]"
                :href="proofImages[item.code]"
                target="_blank"
                rel="noopener noreferrer"
                class="lic-icon-btn"
                title="Mở ảnh trong tab mới"
              >
                <ExternalLink :size="13" />
              </a>
              <label
                class="lic-action-btn"
                :class="{ 'is-disabled': proofUploadingCode === item.code }"
                :title="`Tải ảnh minh chứng ${item.label} từ thiết bị`"
              >
                <Loader2 v-if="proofUploadingCode === item.code" :size="12" class="lic-spin" />
                <Upload v-else :size="12" />
                <span>{{ getProofPreviewUrl(item.code) ? 'Đổi ảnh' : 'Tải ảnh' }}</span>
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  class="sr-only"
                  :disabled="proofUploadingCode === item.code"
                  @change="(e) => handleProofFileChange(item.code, item.label, e)"
                />
              </label>
              <button
                v-if="getProofPreviewUrl(item.code)"
                type="button"
                class="lic-icon-btn lic-icon-btn--danger"
                :title="`Gỡ ảnh ${item.label}`"
                :disabled="proofUploadingCode === item.code"
                @click="handleRemoveProof(item.code, item.label)"
              >
                <Trash2 :size="13" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </BaseModal>

    <!-- Modal quản lý danh mục nhãn (đổi tên, tải ảnh từ thiết bị, tạm ẩn, xoá vĩnh viễn) -->
    <BaseModal
      v-model="showManageModal"
      title="Quản lý nhãn chứng nhận & giấy phép"
      @close="showManageModal = false; confirmHardDeleteItem = null"
    >
      <div class="lic-modal-body">
        <p class="lic-modal-desc">
          Đây là danh mục dùng chung cho mọi quán ăn. Các nhãn đang bật sẽ hiển thị cho Admin chọn và tự động hiển thị trên mục
          <strong>Thẩm Định Viên Khuyên Thử</strong> ở ứng dụng Mobile. Bấm vào ô ảnh để tải ảnh từ thiết bị.
        </p>

        <div class="lic-quick-add">
          <div class="lic-quick-add-row">
            <label class="lic-avatar-upload" title="Tải ảnh biểu tượng từ thiết bị (tuỳ chọn)">
              <img v-if="newImagePreview" :src="newImagePreview" alt="Xem trước" class="lic-avatar-preview" />
              <Upload v-else :size="15" />
              <input ref="quickFileInput" type="file" accept="image/jpeg,image/png,image/webp" class="sr-only" @change="handleQuickFileChange" />
            </label>
            <input v-model="newLabel" type="text" maxlength="24" class="form-input lic-quick-input" placeholder="VD: ATTP, PCCC, Quán sạch..." @keydown.enter.prevent="submitQuickCreate" />
            <button type="button" class="lic-save-btn" :disabled="creating" @click="submitQuickCreate">
              {{ creating ? 'Đang lưu...' : 'Thêm nhãn' }}
            </button>
          </div>
          <div v-if="newImagePreview" class="lic-quick-sub">
            <span>Đã chọn ảnh từ thiết bị</span>
            <button type="button" class="lic-link-btn" @click="clearNewImagePreview">Bỏ ảnh</button>
          </div>
          <p v-if="createError" class="lic-field-error" role="alert">{{ createError }}</p>
        </div>

        <p v-if="manageError" class="lic-field-error" role="alert">{{ manageError }}</p>

        <!-- Xác nhận xoá vĩnh viễn -->
        <div v-if="confirmHardDeleteItem" class="lic-confirm-box" role="alert">
          <p>
            Xoá vĩnh viễn nhãn <strong>{{ confirmHardDeleteItem.label }}</strong>
            (đang gắn ở <strong>{{ confirmHardDeleteItem.usage_count }}</strong> quán)?
            Hành động này sẽ gỡ nhãn khỏi toàn bộ quán và không thể hoàn tác.
          </p>
          <div class="lic-confirm-actions">
            <button
              type="button"
              class="lic-action-btn"
              @click="confirmHardDeleteItem = null"
            >
              Hủy
            </button>
            <button
              type="button"
              class="lic-danger-btn"
              :disabled="busyId === confirmHardDeleteItem.id"
              @click="confirmHardDelete"
            >
              Xoá vĩnh viễn
            </button>
          </div>
        </div>

        <div class="lic-manage-list">
          <div
            v-for="item in catalog"
            :key="item.id"
            class="lic-manage-row"
            :class="{ 'lic-manage-row--inactive': !item.is_active }"
          >
            <!-- Nút tải ảnh từ thiết bị giống avatar -->
            <div class="lic-row-avatar-col">
              <label
                class="lic-row-avatar"
                :title="item.image_url ? 'Bấm để đổi ảnh từ thiết bị' : 'Tải ảnh từ thiết bị'"
              >
                <img
                  v-if="item.image_url"
                  :src="item.image_url"
                  :alt="item.label"
                  class="lic-avatar-preview"
                />
                <ImageIcon v-else :size="16" />
                <input
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  class="sr-only"
                  :disabled="busyId === item.id"
                  @change="handleRowImageUpload(item, $event)"
                />
              </label>
              <button
                v-if="item.image_url"
                type="button"
                class="lic-img-remove"
                title="Gỡ ảnh"
                :disabled="busyId === item.id"
                @click="handleRemoveRowImage(item)"
              >
                <X :size="10" />
              </button>
            </div>

            <!-- Tên nhãn & mã code -->
            <div class="lic-row-info">
              <template v-if="editingId === item.id">
                <div class="lic-rename-inline">
                  <input
                    v-model="editingLabel"
                    type="text"
                    maxlength="24"
                    class="form-input lic-rename-input"
                    @keydown.enter.prevent="saveRename(item)"
                    @keydown.esc="cancelRename"
                  />
                  <button
                    type="button"
                    class="lic-icon-btn"
                    title="Lưu"
                    :disabled="busyId === item.id"
                    @click="saveRename(item)"
                  >
                    <Check :size="14" />
                  </button>
                  <button type="button" class="lic-icon-btn" title="Hủy" @click="cancelRename">
                    <X :size="14" />
                  </button>
                </div>
              </template>
              <template v-else>
                <div class="lic-row-title">
                  <strong>{{ item.label }}</strong>
                  <span class="lic-code-tag">{{ item.code }}</span>
                  <span v-if="!item.is_active" class="lic-inactive-tag">Đang ẩn</span>
                </div>
                <div class="lic-row-meta">{{ item.usage_count }} quán đang sử dụng</div>
              </template>
            </div>

            <!-- Thao tác -->
            <div class="lic-row-actions">
              <button
                v-if="editingId !== item.id"
                type="button"
                class="lic-action-btn"
                :disabled="busyId === item.id"
                @click="startRename(item)"
              >
                Đổi tên
              </button>
              <button
                type="button"
                class="lic-icon-btn"
                :title="item.is_active ? 'Tạm ẩn nhãn' : 'Bật lại nhãn'"
                :disabled="busyId === item.id"
                @click="toggleActive(item)"
              >
                <EyeOff v-if="item.is_active" :size="14" />
                <Eye v-else :size="14" />
              </button>
              <button
                type="button"
                class="lic-icon-btn lic-icon-btn--danger"
                title="Xoá vĩnh viễn"
                :disabled="busyId === item.id"
                @click="confirmHardDeleteItem = item"
              >
                <Trash2 :size="14" />
              </button>
            </div>
          </div>
        </div>
      </div>
    </BaseModal>
  </div>
</template>

<style scoped>
.license-picker {
  border: 1px solid var(--border-color, #e5e2dc);
  border-radius: 10px;
  padding: 10px 12px;
  background: var(--surface-white, #ffffff);
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.license-picker.is-dirty-box {
  border-color: #d97706;
  box-shadow: 0 0 0 2px rgba(217, 119, 6, 0.14);
}
.license-picker-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}
.lic-proofs-box {
  margin-top: 4px;
  padding-top: 8px;
  border-top: 1px dashed var(--border-color, #e5e2dc);
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.lic-proofs-toggle {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 2px 0;
  border: 0;
  background: transparent;
  color: var(--text-primary, #1f2937);
  cursor: pointer;
  text-align: left;
}
.lic-proofs-modal { display: flex; flex-direction: column; gap: 8px; }
.lic-proof-indicator {
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: #16a34a;
  flex-shrink: 0;
}
.lic-proofs-title {
  font-size: 12px;
  font-weight: 600;
  color: var(--text-primary, #1f2937);
}
.lic-proofs-hint {
  font-size: 11px;
  color: var(--text-muted, #6b7280);
}
.lic-proofs-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.lic-proof-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 6px 8px;
  border: 1px solid #ece8e1;
  border-radius: 8px;
  background: #faf9f6;
}
.lic-proof-thumb-wrap {
  flex-shrink: 0;
}
.lic-proof-thumb-link {
  display: block;
}
.lic-proof-thumb {
  width: 42px;
  height: 42px;
  border-radius: 6px;
  object-fit: cover;
  border: 1px solid #dfd9ce;
  display: block;
  background: #ffffff;
}
.lic-proof-thumb-empty {
  width: 42px;
  height: 42px;
  border-radius: 6px;
  border: 1px dashed #d5cfc4;
  background: #ffffff;
  color: #9ca3af;
  display: flex;
  align-items: center;
  justify-content: center;
}
.lic-proof-info {
  flex: 1;
  min-width: 0;
}
.lic-proof-label {
  font-size: 12.5px;
  font-weight: 600;
  color: #1f2937;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.lic-proof-status {
  margin-top: 2px;
  font-size: 11px;
}
.lic-proof-muted {
  color: #6b7280;
}
.lic-proof-badge {
  display: inline-block;
  padding: 1px 6px;
  border-radius: 999px;
  font-weight: 600;
  font-size: 10.5px;
}
.lic-proof-badge--saved {
  background: #e6f4f1;
  color: #0e6a69;
}
.lic-proof-badge--pending {
  background: #fef3c7;
  color: #92400e;
}
.lic-proof-badge--busy {
  background: #e0f2fe;
  color: #075985;
}
.lic-proof-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}
.lic-action-btn.is-disabled {
  opacity: 0.6;
  pointer-events: none;
}
.lic-spin {
  animation: lic-spin-kf 0.9s linear infinite;
}
@keyframes lic-spin-kf {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}
.license-picker-hint {
  font-size: 12px;
  color: var(--text-secondary, #6b6860);
}
.lic-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 9px;
  border-radius: 7px;
  border: 1px solid var(--border-color, #d8d4cc);
  background: var(--surface-muted, #f6f4ef);
  color: var(--text-dark, #1a1a1a);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}
.lic-action-btn:hover {
  background: #ece8df;
}
.license-chips-wrap {
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}
.lic-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 5px 10px;
  border-radius: 999px;
  border: 1px solid var(--border-color, #d8d4cc);
  background: #faf9f6;
  color: var(--text-dark, #1a1a1a);
  font-size: 12.5px;
  font-weight: 500;
  cursor: pointer;
  transition: all 0.15s ease;
}
.lic-chip:hover {
  border-color: #1a1a1a;
}
.lic-chip--selected {
  background: #1a1a1a;
  color: #ffffff;
  border-color: #1a1a1a;
}
.lic-chip-img {
  width: 18px;
  height: 18px;
  border-radius: 50%;
  object-fit: cover;
  flex-shrink: 0;
  background: #ffffff;
}
.lic-muted {
  font-size: 12.5px;
  color: #7c7870;
}
.lic-error-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  font-size: 12.5px;
  color: #b91c1c;
}
.lic-retry-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  border-radius: 6px;
  border: 1px solid #fca5a5;
  background: #fef2f2;
  color: #b91c1c;
  font-size: 12px;
  cursor: pointer;
}
.lic-quick-add {
  border-top: 1px dashed #e5e2dc;
  padding-top: 8px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.lic-quick-add-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.lic-avatar-upload,
.lic-row-avatar {
  width: 36px;
  height: 36px;
  border-radius: 50%;
  border: 1.5px dashed #b8b3a8;
  background: #faf9f6;
  color: #55524b;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  overflow: hidden;
  flex-shrink: 0;
}
.lic-avatar-upload:hover,
.lic-row-avatar:hover {
  border-color: #1a1a1a;
  color: #1a1a1a;
}
.lic-avatar-preview {
  width: 100%;
  height: 100%;
  object-fit: cover;
}
.lic-quick-input {
  flex: 1;
  min-width: 0;
}
.lic-save-btn {
  padding: 7px 14px;
  border-radius: 8px;
  border: none;
  background: #1a1a1a;
  color: #ffffff;
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}
.lic-save-btn:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}
.lic-quick-sub {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12px;
  color: #55524b;
}
.lic-link-btn {
  background: none;
  border: none;
  color: #b91c1c;
  font-size: 12px;
  text-decoration: underline;
  cursor: pointer;
  padding: 0;
}
.lic-field-error {
  margin: 0;
  font-size: 12px;
  color: #b91c1c;
}
.lic-modal-body {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.lic-modal-desc {
  margin: 0;
  font-size: 13px;
  color: #55524b;
  line-height: 1.45;
}
.lic-confirm-box {
  background: #fef2f2;
  border: 1px solid #fecaca;
  border-radius: 8px;
  padding: 10px 12px;
  font-size: 13px;
  color: #7f1d1d;
}
.lic-confirm-box p {
  margin: 0 0 8px 0;
}
.lic-confirm-actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}
.lic-danger-btn {
  padding: 5px 12px;
  border-radius: 7px;
  border: none;
  background: #b91c1c;
  color: #ffffff;
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}
.lic-manage-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 360px;
  overflow-y: auto;
}
.lic-manage-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  border: 1px solid #e5e2dc;
  border-radius: 10px;
  background: #ffffff;
}
.lic-manage-row--inactive {
  opacity: 0.65;
  background: #f6f4ef;
}
.lic-row-avatar-col {
  position: relative;
  flex-shrink: 0;
}
.lic-img-remove {
  position: absolute;
  top: -4px;
  right: -4px;
  width: 16px;
  height: 16px;
  border-radius: 50%;
  border: 1px solid #ffffff;
  background: #1a1a1a;
  color: #ffffff;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  padding: 0;
}
.lic-row-info {
  flex: 1;
  min-width: 0;
}
.lic-row-title {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
  font-size: 13.5px;
}
.lic-code-tag {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 4px;
  background: #f3f1ec;
  color: #55524b;
  font-family: monospace;
}
.lic-inactive-tag {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 4px;
  background: #fee2e2;
  color: #991b1b;
}
.lic-row-meta {
  font-size: 12px;
  color: #7c7870;
  margin-top: 2px;
}
.lic-rename-inline {
  display: flex;
  align-items: center;
  gap: 6px;
}
.lic-rename-input {
  flex: 1;
  padding: 4px 8px;
  font-size: 13px;
}
.lic-row-actions {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-shrink: 0;
}
.lic-icon-btn {
  width: 28px;
  height: 28px;
  border-radius: 7px;
  border: 1px solid #d8d4cc;
  background: #faf9f6;
  color: #1a1a1a;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
}
.lic-icon-btn--danger {
  color: #b91c1c;
  border-color: #fecaca;
  background: #fef2f2;
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  padding: 0;
  margin: -1px;
  overflow: hidden;
  clip: rect(0, 0, 0, 0);
  white-space: nowrap;
  border: 0;
}
</style>
