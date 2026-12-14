<script setup lang="ts">
import { ref, computed, onBeforeUnmount } from 'vue';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import type { Restaurant } from '../../types';
import { getErrorMessage } from '../../types/errors';
import {
  Upload,
  Loader2,
  Trash2,
  ExternalLink,
  AlertCircle,
  CheckCircle2,
} from 'lucide-vue-next';

const props = withDefaults(
  defineProps<{
    modelValue?: string | null;
    label?: string;
    placeholder?: string;
    disabled?: boolean;
    required?: boolean;
    uploadMode?: 'generic' | 'restaurant';
    restaurantId?: number | null;
  }>(),
  {
    modelValue: '',
    label: 'Đường dẫn ảnh món (Image URL)',
    placeholder: 'https://... hoặc tải ảnh từ thiết bị',
    disabled: false,
    required: false,
    uploadMode: 'generic',
    restaurantId: null,
  }
);

const emit = defineEmits<{
  (e: 'update:modelValue', value: string): void;
  (e: 'pendingFileChange', file: File | null): void;
  (e: 'uploadedRestaurant', restaurant: Restaurant): void;
}>();

const { showToast } = useToast();

const fileInputRef = ref<HTMLInputElement | null>(null);
const isUploading = ref(false);
const imageError = ref(false);
const isDragging = ref(false);
const localPreviewUrl = ref<string | null>(null);

const currentValue = computed(() => props.modelValue || '');

const isCloudinary = computed(() => {
  return currentValue.value.includes('cloudinary.com') || currentValue.value.includes('res.cloudinary');
});

const isLocalUpload = computed(() => {
  return currentValue.value.includes('/uploads/');
});

const isPendingBlob = computed(() => {
  return currentValue.value.startsWith('blob:');
});

const acceptMimeTypes = computed(() =>
  props.uploadMode === 'restaurant'
    ? 'image/png,image/jpeg,image/jpg,image/webp'
    : 'image/png,image/jpeg,image/jpg,image/webp,image/gif,image/bmp,image/svg+xml'
);

const hintLabel = computed(() =>
  props.uploadMode === 'restaurant'
    ? 'PNG, JPG, WEBP (tối đa 10MB)'
    : 'PNG, JPG, WEBP, GIF (tối đa 10MB)'
);

function revokeLocalPreview() {
  if (localPreviewUrl.value) {
    URL.revokeObjectURL(localPreviewUrl.value);
    localPreviewUrl.value = null;
  }
}

onBeforeUnmount(() => {
  revokeLocalPreview();
});

function handleTextInput(event: Event) {
  const target = event.target as HTMLInputElement;
  imageError.value = false;
  revokeLocalPreview();
  emit('pendingFileChange', null);
  emit('update:modelValue', target.value);
}

function triggerFileSelect() {
  if (props.disabled || isUploading.value) return;
  fileInputRef.value?.click();
}

async function handleFile(file: File) {
  if (!file) return;

  if (props.uploadMode === 'restaurant') {
    const allowedStrict = ['image/jpeg', 'image/jpg', 'image/png', 'image/webp'];
    if (!allowedStrict.includes(file.type.toLowerCase())) {
      showToast('Ảnh cửa hàng chỉ hỗ trợ định dạng JPG, PNG hoặc WEBP.');
      return;
    }
  } else if (!file.type.startsWith('image/')) {
    showToast('Tập tin được chọn không phải là hình ảnh hợp lệ.');
    return;
  }

  // Giới hạn 10MB
  if (file.size > 10 * 1024 * 1024) {
    showToast('Dung lượng ảnh vượt quá 10MB. Vui lòng chọn ảnh nhỏ hơn.');
    return;
  }

  // Chế độ tạo mới quán ăn (chưa có restaurantId): giữ file để upload sau khi tạo quán
  if (props.uploadMode === 'restaurant' && !props.restaurantId) {
    revokeLocalPreview();
    const preview = URL.createObjectURL(file);
    localPreviewUrl.value = preview;
    imageError.value = false;
    emit('pendingFileChange', file);
    emit('update:modelValue', preview);
    showToast('Đã chọn ảnh cửa hàng. Ảnh sẽ được tải lên khi bấm Lưu.');
    if (fileInputRef.value) {
      fileInputRef.value.value = '';
    }
    return;
  }

  isUploading.value = true;
  imageError.value = false;

  try {
    if (props.uploadMode === 'restaurant' && props.restaurantId) {
      const updated = await api.uploadRestaurantImage(props.restaurantId, file);
      revokeLocalPreview();
      emit('pendingFileChange', null);
      emit('update:modelValue', updated.image_url || '');
      emit('uploadedRestaurant', updated);
      const storageDesc = (updated.image_url || '').includes('cloudinary.com')
        ? 'Cloudinary CDN'
        : 'Máy chủ cục bộ';
      showToast(`Đã cập nhật ảnh cửa hàng thành công (${storageDesc})!`);
    } else {
      const res = await api.uploadImage(file);
      if (res && res.url) {
        emit('update:modelValue', res.url);
        const storageDesc = res.storage === 'cloudinary' ? 'Cloudinary CDN' : 'Máy chủ cục bộ';
        showToast(`Đã tải ảnh lên thành công (${storageDesc})!`);
      } else {
        throw new Error('Không nhận được URL ảnh từ máy chủ');
      }
    }
  } catch (err: unknown) {
    const errorMsg = getErrorMessage(err, 'Lỗi không xác định khi tải ảnh lên');
    showToast(`Không thể tải ảnh: ${errorMsg}`);
  } finally {
    isUploading.value = false;
    if (fileInputRef.value) {
      fileInputRef.value.value = '';
    }
  }
}

function onFileChange(event: Event) {
  const target = event.target as HTMLInputElement;
  const files = target.files;
  if (files && files.length > 0) {
    handleFile(files[0]);
  }
}

function clearImage() {
  if (props.disabled) return;
  imageError.value = false;
  revokeLocalPreview();
  emit('pendingFileChange', null);
  emit('update:modelValue', '');
  if (fileInputRef.value) {
    fileInputRef.value.value = '';
  }
}

function onDrop(event: DragEvent) {
  isDragging.value = false;
  if (props.disabled || isUploading.value) return;
  const files = event.dataTransfer?.files;
  if (files && files.length > 0) {
    handleFile(files[0]);
  }
}

function onImgError() {
  imageError.value = true;
}

function onImgLoad() {
  imageError.value = false;
}
</script>

<template>
  <div class="image-upload-wrapper" :class="{ 'is-dragging': isDragging }">
    <!-- Header nhãn & gợi ý -->
    <div class="label-header">
      <label class="form-label mb-0">
        {{ label }}
        <span v-if="required" class="text-danger">*</span>
      </label>
      <span class="upload-hint">{{ hintLabel }}</span>
    </div>

    <!-- Thanh nhập URL và nút bấm tải ảnh -->
    <div
      class="input-actions-bar"
      @dragover.prevent="isDragging = true"
      @dragleave.prevent="isDragging = false"
      @drop.prevent="onDrop"
    >
      <div class="url-input-box">
        <input
          :value="isPendingBlob ? '' : modelValue"
          type="url"
          class="form-input url-field"
          :placeholder="isPendingBlob ? 'Ảnh đã chọn sẵn sàng tải lên...' : placeholder"
          :disabled="disabled || isUploading"
          :required="required"
          @input="handleTextInput"
        />
        <button
          v-if="currentValue"
          type="button"
          class="clear-input-btn"
          title="Xóa link ảnh"
          :disabled="disabled || isUploading"
          @click="clearImage"
        >
          ✕
        </button>
      </div>

      <!-- Nút mở cửa sổ chọn file từ thiết bị -->
      <button
        type="button"
        class="btn btn-upload-trigger"
        :class="{ 'btn-loading': isUploading }"
        :disabled="disabled || isUploading"
        @click="triggerFileSelect"
        title="Chọn tệp ảnh từ máy tính hoặc thiết bị của bạn"
      >
        <Loader2 v-if="isUploading" class="spin-icon" :size="16" />
        <Upload v-else :size="16" />
        <span>{{ isUploading ? 'Đang tải lên...' : 'Tải từ thiết bị' }}</span>
      </button>

      <!-- Input file ẩn -->
      <input
        ref="fileInputRef"
        type="file"
        :accept="acceptMimeTypes"
        class="hidden-file-input"
        @change="onFileChange"
      />
    </div>

    <!-- Khung xem trước ảnh (Preview Card) khi đã có URL -->
    <div v-if="currentValue" class="image-preview-card">
      <div class="thumb-container">
        <img
          v-if="!imageError"
          :src="currentValue"
          :alt="uploadMode === 'restaurant' ? 'Xem trước ảnh cửa hàng' : 'Xem trước ảnh món'"
          class="thumb-img"
          @error="onImgError"
          @load="onImgLoad"
        />
        <div v-else class="thumb-placeholder-error">
          <AlertCircle :size="20" class="text-bad" />
        </div>
      </div>

      <div class="preview-info">
        <div class="preview-meta">
          <span v-if="!imageError" class="status-badge ok">
            <CheckCircle2 :size="13" />
            <span>Ảnh sẵn sàng</span>
          </span>
          <span v-else class="status-badge bad">
            <AlertCircle :size="13" />
            <span>Không tải được ảnh</span>
          </span>

          <span v-if="isPendingBlob" class="badge-source local">Chờ lưu quán để tải lên</span>
          <span v-else-if="isCloudinary" class="badge-source cld">Cloudinary CDN</span>
          <span v-else-if="isLocalUpload" class="badge-source local">Máy chủ cục bộ</span>
          <span v-else class="badge-source ext">Link liên kết ngoài</span>
        </div>

        <p class="preview-url-text" :title="currentValue">
          {{ currentValue }}
        </p>

        <div class="preview-actions">
          <a
            :href="currentValue"
            target="_blank"
            rel="noopener noreferrer"
            class="action-link"
            title="Mở ảnh gốc trong tab mới"
          >
            <ExternalLink :size="14" />
            <span>Xem ảnh gốc</span>
          </a>

          <button
            type="button"
            class="action-btn-text"
            :disabled="disabled || isUploading"
            @click="triggerFileSelect"
          >
            <Upload :size="14" />
            <span>Đổi ảnh khác</span>
          </button>

          <button
            type="button"
            class="action-btn-text danger"
            :disabled="disabled || isUploading"
            @click="clearImage"
          >
            <Trash2 :size="14" />
            <span>Gỡ ảnh</span>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.image-upload-wrapper {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

.label-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
}

.mb-0 {
  margin-bottom: 0 !important;
}

.upload-hint {
  font-size: 11px;
  color: var(--mut, #64748b);
  font-weight: 400;
}

.text-danger {
  color: var(--bad, #b42318);
}

.input-actions-bar {
  display: flex;
  gap: 8px;
  align-items: center;
}

.url-input-box {
  position: relative;
  flex: 1;
  display: flex;
  align-items: center;
}

.url-field {
  width: 100%;
  padding-right: 32px;
}

.clear-input-btn {
  position: absolute;
  right: 8px;
  top: 50%;
  transform: translateY(-50%);
  background: transparent;
  border: none;
  color: var(--mut, #94a3b8);
  font-size: 12px;
  cursor: pointer;
  padding: 4px;
  border-radius: 4px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: color 0.15s, background-color 0.15s;
}

.clear-input-btn:hover {
  color: var(--ink, #0f172a);
  background-color: var(--line, #e2e8f0);
}

.btn-upload-trigger {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  font-size: 13px;
  font-weight: 500;
  white-space: nowrap;
  background-color: var(--color-primary-soft, #e8f6f4);
  color: var(--color-primary, #0e6a69);
  border: 1px solid var(--color-primary, #0e6a69);
  border-radius: var(--radius-md, 8px);
  cursor: pointer;
  transition: all 0.2s ease;
  height: 38px;
}

.btn-upload-trigger:hover:not(:disabled) {
  background-color: var(--color-primary, #0e6a69);
  color: #ffffff;
  box-shadow: 0 2px 6px rgba(14, 106, 105, 0.2);
}

.btn-upload-trigger:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.spin-icon {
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

.hidden-file-input {
  display: none !important;
}

/* Image Preview Card */
.image-preview-card {
  display: flex;
  align-items: center;
  gap: 12px;
  padding: 8px 12px;
  background-color: #f8fafc;
  border: 1px solid var(--line, #e2e8f0);
  border-radius: var(--radius-md, 8px);
  transition: all 0.2s ease;
}

.thumb-container {
  width: 58px;
  height: 58px;
  min-width: 58px;
  border-radius: 6px;
  overflow: hidden;
  background-color: #e2e8f0;
  display: flex;
  align-items: center;
  justify-content: center;
  border: 1px solid #cbd5e1;
}

.thumb-img {
  width: 100%;
  height: 100%;
  object-fit: cover;
  display: block;
}

.thumb-placeholder-error {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 100%;
  height: 100%;
  background-color: #fee2e2;
}

.text-bad {
  color: #dc2626;
}

.preview-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.preview-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

.status-badge {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  font-weight: 600;
  padding: 1px 6px;
  border-radius: 4px;
}

.status-badge.ok {
  background-color: #dcfce7;
  color: #15803d;
}

.status-badge.bad {
  background-color: #fee2e2;
  color: #b91c1c;
}

.badge-source {
  font-size: 10.5px;
  padding: 1px 6px;
  border-radius: 4px;
  font-weight: 500;
}

.badge-source.cld {
  background-color: #e0e7ff;
  color: #4338ca;
}

.badge-source.local {
  background-color: #fef3c7;
  color: #92400e;
}

.badge-source.ext {
  background-color: #f1f5f9;
  color: #475569;
}

.preview-url-text {
  font-size: 11.5px;
  color: var(--mut, #64748b);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
  margin: 0;
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}

.preview-actions {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-top: 2px;
}

.action-link,
.action-btn-text {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 11.5px;
  font-weight: 500;
  color: var(--color-primary, #0e6a69);
  background: none;
  border: none;
  padding: 0;
  cursor: pointer;
  text-decoration: none;
  transition: opacity 0.15s;
}

.action-link:hover,
.action-btn-text:hover:not(:disabled) {
  text-decoration: underline;
  opacity: 0.85;
}

.action-btn-text.danger {
  color: var(--bad, #b42318);
}

.action-btn-text:disabled {
  opacity: 0.5;
  cursor: not-allowed;
}

@media (max-width: 480px) {
  .input-actions-bar {
    flex-direction: column;
    align-items: stretch;
  }
  .btn-upload-trigger {
    justify-content: center;
  }
}
</style>
