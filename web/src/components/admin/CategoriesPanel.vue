<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import type { Category } from '../../types';
import { getErrorMessage } from '../../types/errors';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import BaseModal from '../common/BaseModal.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import SwitchToggle from '../common/SwitchToggle.vue';
import { Plus, Edit, Trash2, RefreshCw } from 'lucide-vue-next';

const emit = defineEmits<{
  (e: 'updated'): void;
}>();

const { showToast } = useToast();

const categories = ref<Category[]>([]);
const loading = ref(false);
const error = ref<string | null>(null);
const togglingId = ref<number | null>(null);

const showModal = ref(false);
const isEditing = ref(false);
const editId = ref<number | null>(null);
const formName = ref('');
const formDescription = ref('');
const formDisplayOrder = ref(0);
const formIsActive = ref(true);
const formSaving = ref(false);
const formError = ref<string | null>(null);

const showDeleteConfirm = ref(false);
const categoryToDelete = ref<Category | null>(null);
const deleting = ref(false);

const sortedCategories = computed(() =>
  [...categories.value].sort(
    (a, b) => (a.display_order ?? 0) - (b.display_order ?? 0) || a.name.localeCompare(b.name),
  ),
);

async function fetchCategories() {
  loading.value = true;
  error.value = null;
  try {
    categories.value = await api.getAllCategories(false);
  } catch (err: unknown) {
    error.value = getErrorMessage(err, 'Không thể tải danh mục món ăn.');
  } finally {
    loading.value = false;
  }
}

function openCreateModal() {
  isEditing.value = false;
  editId.value = null;
  formName.value = '';
  formDescription.value = '';
  const maxOrder = categories.value.reduce((m, c) => Math.max(m, c.display_order ?? 0), 0);
  formDisplayOrder.value = maxOrder + 1;
  formIsActive.value = true;
  formError.value = null;
  showModal.value = true;
}

function openEditModal(cat: Category) {
  isEditing.value = true;
  editId.value = cat.id;
  formName.value = cat.name;
  formDescription.value = cat.description || '';
  formDisplayOrder.value = cat.display_order ?? 0;
  formIsActive.value = Boolean(cat.is_active);
  formError.value = null;
  showModal.value = true;
}

async function handleSave() {
  const cleanName = formName.value.trim();
  if (!cleanName) {
    formError.value = 'Vui lòng nhập tên danh mục.';
    return;
  }
  formSaving.value = true;
  formError.value = null;
  try {
    const payload = {
      name: cleanName,
      description: formDescription.value.trim() || undefined,
      display_order: Number(formDisplayOrder.value) || 0,
      is_active: formIsActive.value,
    };
    if (isEditing.value && editId.value !== null) {
      await api.updateCategory(editId.value, {
        ...payload,
        description: formDescription.value.trim() || null,
      });
      showToast(`Đã cập nhật danh mục "${cleanName}".`);
    } else {
      await api.createGlobalCategory(payload);
      showToast(`Đã thêm danh mục "${cleanName}".`);
    }
    showModal.value = false;
    await fetchCategories();
    emit('updated');
  } catch (err: unknown) {
    formError.value = getErrorMessage(err, 'Không thể lưu danh mục.');
  } finally {
    formSaving.value = false;
  }
}

async function handleToggleActive(cat: Category) {
  togglingId.value = cat.id;
  try {
    await api.updateCategory(cat.id, { is_active: !cat.is_active });
    cat.is_active = !cat.is_active;
    showToast(`${cat.is_active ? 'Đã bật' : 'Đã tạm ẩn'} danh mục "${cat.name}".`);
    emit('updated');
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể cập nhật trạng thái danh mục.'));
  } finally {
    togglingId.value = null;
  }
}

function askDelete(cat: Category) {
  categoryToDelete.value = cat;
  showDeleteConfirm.value = true;
}

async function confirmDelete() {
  if (!categoryToDelete.value) return;
  deleting.value = true;
  try {
    const target = categoryToDelete.value;
    await api.deleteCategory(target.id);
    showToast(`Đã xóa danh mục "${target.name}".`);
    showDeleteConfirm.value = false;
    categoryToDelete.value = null;
    await fetchCategories();
    emit('updated');
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể xóa danh mục.'));
  } finally {
    deleting.value = false;
  }
}

onMounted(fetchCategories);
</script>

<template>
  <div class="card" style="padding: 16px; display: flex; flex-direction: column; gap: 12px;">
    <div style="display: flex; align-items: center; justify-content: space-between; flex-wrap: wrap; gap: 10px;">
      <div style="font-size: 13px; color: var(--mut);">
        Tổng <b style="color: var(--ink);">{{ categories.length }}</b> danh mục món ăn toàn cục (sắp xếp theo thứ tự hiển thị).
      </div>
      <div style="display: flex; gap: 8px;">
        <button type="button" class="btn btn-secondary" :disabled="loading" @click="fetchCategories">
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading }" />
          <span>Làm mới</span>
        </button>
        <button type="button" class="btn btn-primary" @click="openCreateModal">
          <Plus class="btn-icon" />
          <span>Thêm danh mục</span>
        </button>
      </div>
    </div>

    <div v-if="error" style="padding: 12px; border-radius: 8px; background: #fff5f5; color: #c92a2a; font-size: 13px;">
      {{ error }}
    </div>

    <div v-else-if="loading && categories.length === 0" style="padding: 20px; text-align: center; color: var(--mut); font-size: 13px;">
      Đang tải danh mục món ăn...
    </div>

    <div v-else-if="sortedCategories.length === 0" style="padding: 20px; text-align: center; color: var(--mut); font-size: 13px;">
      Chưa có danh mục món ăn nào.
    </div>

    <div v-else style="overflow-x: auto;">
      <table style="width: 100%; border-collapse: collapse; font-size: 13px;">
        <thead>
          <tr style="border-bottom: 1px solid var(--border); text-align: left; color: var(--mut);">
            <th style="padding: 10px 8px; width: 72px;">Thứ tự</th>
            <th style="padding: 10px 8px;">Tên danh mục</th>
            <th style="padding: 10px 8px;">Mô tả</th>
            <th style="padding: 10px 8px; width: 84px; text-align: center;">Số món</th>
            <th style="padding: 10px 8px; width: 110px; text-align: center;">Hoạt động</th>
            <th style="padding: 10px 8px; width: 110px; text-align: right;">Thao tác</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="cat in sortedCategories"
            :key="cat.id"
            style="border-bottom: 1px solid var(--border);"
          >
            <td style="padding: 10px 8px; font-weight: 700; color: var(--ink);">{{ cat.display_order }}</td>
            <td style="padding: 10px 8px; font-weight: 600; color: var(--ink);">{{ cat.name }}</td>
            <td style="padding: 10px 8px; color: var(--mut); max-width: 340px;">
              {{ cat.description || '—' }}
            </td>
            <td style="padding: 10px 8px; text-align: center; font-weight: 600;">
              {{ cat.dish_count ?? 0 }}
            </td>
            <td style="padding: 10px 8px; text-align: center;">
              <SwitchToggle
                :model-value="cat.is_active"
                :disabled="togglingId === cat.id"
                @update:model-value="handleToggleActive(cat)"
              />
            </td>
            <td style="padding: 10px 8px; text-align: right;">
              <div style="display: inline-flex; gap: 6px;">
                <button
                  type="button"
                  class="btn btn-secondary btn-sm"
                  title="Chỉnh sửa danh mục"
                  @click="openEditModal(cat)"
                >
                  <Edit class="btn-icon" />
                </button>
                <button
                  type="button"
                  class="btn btn-danger btn-sm"
                  title="Xóa danh mục"
                  @click="askDelete(cat)"
                >
                  <Trash2 class="btn-icon" />
                </button>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <BaseModal
      v-model="showModal"
      :title="isEditing ? 'Chỉnh sửa danh mục món ăn' : 'Thêm danh mục món ăn'"
      max-width="460px"
      @close="showModal = false"
    >
      <form style="display: flex; flex-direction: column; gap: 12px;" @submit.prevent="handleSave">
        <div v-if="formError" style="padding: 8px 10px; border-radius: 6px; background: #fff5f5; color: #c92a2a; font-size: 13px;">
          {{ formError }}
        </div>
        <div class="form-group">
          <label class="form-label">Tên danh mục *</label>
          <input v-model="formName" type="text" class="form-input" placeholder="Ví dụ: Phở, Bún & Món nước" required />
        </div>
        <div class="form-group">
          <label class="form-label">Mô tả</label>
          <textarea v-model="formDescription" class="form-input" rows="3" placeholder="Mô tả ngắn gọn về nhóm món..." />
        </div>
        <div style="display: flex; gap: 12px; align-items: center;">
          <div class="form-group" style="width: 140px;">
            <label class="form-label">Thứ tự hiển thị</label>
            <input v-model.number="formDisplayOrder" type="number" min="0" class="form-input" />
          </div>
          <label class="checkbox-label" style="margin-top: 20px;">
            <input v-model="formIsActive" type="checkbox" />
            <span>Đang hoạt động</span>
          </label>
        </div>
        <div style="display: flex; justify-content: flex-end; gap: 8px; margin-top: 6px;">
          <button type="button" class="btn btn-secondary" :disabled="formSaving" @click="showModal = false">
            Hủy
          </button>
          <button type="submit" class="btn btn-primary" :disabled="formSaving">
            {{ formSaving ? 'Đang lưu...' : (isEditing ? 'Lưu thay đổi' : 'Tạo danh mục') }}
          </button>
        </div>
      </form>
    </BaseModal>

    <ConfirmDialog
      v-model="showDeleteConfirm"
      title="Xóa danh mục món ăn"
      :message="`Bạn có chắc chắn muốn xóa danh mục '${categoryToDelete?.name}'? Các món thuộc danh mục này có thể bị bỏ liên kết.`"
      confirm-text="Xóa"
      :loading="deleting"
      @confirm="confirmDelete"
      @cancel="showDeleteConfirm = false"
    />
  </div>
</template>
