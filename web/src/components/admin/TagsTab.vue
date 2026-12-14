<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue';
import type { AdminTagItem } from '../../types';
import { getErrorMessage } from '../../types/errors';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { useDirtyFields } from '../../composables/useDirtyFields';
import { normalizeText, splitCommaList } from '../../utils/text';
import PageHeader from '../common/PageHeader.vue';
import DataTable from '../common/DataTable.vue';
import Chip from '../common/Chip.vue';
import BaseModal from '../common/BaseModal.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import { Plus, Search, Edit, Trash2, RefreshCw } from 'lucide-vue-next';

const emit = defineEmits<{
  (e: 'tagCountChanged', count: number): void;
}>();

const { showToast } = useToast();

const tags = ref<AdminTagItem[]>([]);
const loading = ref(false);
const error = ref<string | null>(null);
const searchQuery = ref('');
const filterMode = ref<'all' | 'dishes' | 'rules' | 'unused'>('all');
const currentPage = ref(1);
const pageSize = 10;

// Modal Thêm / Sửa / Gộp Tag
const showModal = ref(false);
const isEditing = ref(false);
const originalName = ref('');
const formName = ref('');
const formKeywords = ref('');
const saving = ref(false);
const formError = ref<string | null>(null);

// Xác nhận Xóa Tag
const showDeleteConfirm = ref(false);
const deletingTag = ref<AdminTagItem | null>(null);
const deleting = ref(false);

const stats = computed(() => {
  const total = tags.value.length;
  const withDishes = tags.value.filter((t) => t.dish_count > 0).length;
  const inRules = tags.value.filter((t) => t.rule_count > 0).length;
  const withKeywords = tags.value.filter((t) => t.keywords.length > 0).length;
  return { total, withDishes, inRules, withKeywords };
});

const filteredTags = computed(() => {
  const q = normalizeText(searchQuery.value);
  return tags.value.filter((t) => {
    if (filterMode.value === 'dishes' && t.dish_count === 0) return false;
    if (filterMode.value === 'rules' && t.rule_count === 0) return false;
    if (filterMode.value === 'unused' && (t.dish_count > 0 || t.rule_count > 0)) return false;
    if (!q) return true;
    return normalizeText(`${t.name} ${t.keywords.join(' ')}`).includes(q);
  });
});

watch([searchQuery, filterMode], () => {
  currentPage.value = 1;
});

const paginatedTags = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredTags.value.slice(start, start + pageSize);
});

const mergeTargets = computed(() => {
  const cur = originalName.value.trim().toLowerCase();
  return tags.value.filter((t) => t.name.toLowerCase() !== cur);
});

async function fetchTags() {
  loading.value = true;
  error.value = null;
  try {
    tags.value = await api.getAdminTags();
    emit('tagCountChanged', tags.value.length);
  } catch (err: unknown) {
    const msg = getErrorMessage(err, 'Không thể tải danh sách Tag');
    error.value = msg;
    showToast(msg);
  } finally {
    loading.value = false;
  }
}

onMounted(fetchTags);

function resetFilters() {
  searchQuery.value = '';
  filterMode.value = 'all';
}

const modalSnapshot = ref('');

const {
  capture: captureTagDirty,
  dirtyMap: tagDirtyMap,
  changedLabels: tagChangedLabels,
} = useDirtyFields(
  () => ({
    name: { label: 'Tên Tag', value: formName.value },
    keywords: { label: 'Từ khóa nhận diện', value: formKeywords.value },
  }),
  () => showModal.value && isEditing.value,
);

const isModalDirty = computed(
  () => showModal.value && JSON.stringify([formName.value, formKeywords.value]) !== modalSnapshot.value
);

function openCreate() {
  isEditing.value = false;
  formError.value = null;
  originalName.value = '';
  formName.value = '';
  formKeywords.value = '';
  modalSnapshot.value = JSON.stringify([formName.value, formKeywords.value]);
  captureTagDirty();
  showModal.value = true;
}

function openEdit(item: AdminTagItem) {
  isEditing.value = true;
  formError.value = null;
  originalName.value = item.name;
  formName.value = item.name;
  formKeywords.value = (item.keywords || []).join(', ');
  modalSnapshot.value = JSON.stringify([formName.value, formKeywords.value]);
  captureTagDirty();
  showModal.value = true;
}

async function handleSave() {
  formError.value = null;
  const cleanName = formName.value.trim();
  if (!cleanName) {
    const msg = 'Vui lòng nhập tên Tag';
    formError.value = msg;
    showToast(msg);
    return;
  }
  const kws = splitCommaList(formKeywords.value);
  saving.value = true;
  try {
    if (isEditing.value) {
      const res = await api.updateAdminTag({
        old_name: originalName.value,
        new_name: cleanName,
        keywords: kws,
      });
      showToast(res.message);
    } else {
      await api.createAdminTag({ name: cleanName, keywords: kws });
      showToast(`Đã tạo Tag "${cleanName}"`);
    }
    showModal.value = false;
    await fetchTags();
  } catch (err: unknown) {
    const msg = getErrorMessage(err, 'Không thể lưu Tag');
    formError.value = msg;
    showToast(msg);
  } finally {
    saving.value = false;
  }
}

function askDelete(item: AdminTagItem) {
  deletingTag.value = item;
  showDeleteConfirm.value = true;
}

async function confirmDelete() {
  if (!deletingTag.value) return;
  deleting.value = true;
  try {
    const res = await api.deleteAdminTag(deletingTag.value.name);
    showToast(res.message);
    showDeleteConfirm.value = false;
    deletingTag.value = null;
    await fetchTags();
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể xóa Tag'));
  } finally {
    deleting.value = false;
  }
}
</script>

<template>
  <div class="tags-tab">
    <PageHeader
      title="Quản lý Tag &amp; Từ khóa"
      subtitle="Quản lý thẻ món ăn và từ khóa nhận diện"
    >
      <template #actions>
        <button type="button" class="btn btn-secondary" :disabled="loading" @click="fetchTags">
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading }" />
          <span>Làm mới</span>
        </button>
        <button type="button" class="btn btn-primary" @click="openCreate">
          <Plus class="btn-icon" />
          <span>Thêm Tag</span>
        </button>
      </template>
    </PageHeader>

    <div class="summary-strip">
      <span><b>{{ stats.total }}</b> tag</span>
      <span class="dot-sep">·</span>
      <span><b>{{ stats.withDishes }}</b> đang gắn món</span>
      <span class="dot-sep">·</span>
      <span><b>{{ stats.inRules }}</b> trong luật gợi ý</span>
      <span class="dot-sep">·</span>
      <span><b>{{ stats.withKeywords }}</b> có từ khóa tự động</span>
    </div>

    <DataTable
      v-model:current-page="currentPage"
      :total-items="filteredTags.length"
      :page-size="pageSize"
      item-name="tag"
      :loading="loading"
      :error="error"
      :empty="filteredTags.length === 0"
      empty-message="Không tìm thấy Tag nào khớp bộ lọc."
      empty-action="Đặt lại bộ lọc"
      @empty-action-click="resetFilters"
      @retry="fetchTags"
    >
      <template #toolbar>
        <label class="srch" aria-label="Tìm kiếm Tag">
          <Search class="srch-icon" />
          <input
            v-model="searchQuery"
            type="text"
            placeholder="Tìm theo tên tag hoặc từ khóa..."
          />
        </label>

        <div class="seg" role="group" aria-label="Lọc nguồn Tag">
          <button type="button" :class="{ on: filterMode === 'all' }" @click="filterMode = 'all'">
            Tất cả
          </button>
          <button type="button" :class="{ on: filterMode === 'dishes' }" @click="filterMode = 'dishes'">
            Gắn món
          </button>
          <button type="button" :class="{ on: filterMode === 'rules' }" @click="filterMode = 'rules'">
            Luật gợi ý
          </button>
          <button type="button" :class="{ on: filterMode === 'unused' }" @click="filterMode = 'unused'">
            Chưa gắn
          </button>
        </div>
      </template>

      <thead>
        <tr>
          <th style="width: 130px;">Tên Tag</th>
          <th style="width: 68px; text-align: center;">Món</th>
          <th style="width: 90px; text-align: center;">Luật gợi ý</th>
          <th>Từ khóa nhận diện tên món</th>
          <th style="width: 82px; text-align: right;">Thao tác</th>
        </tr>
      </thead>

      <tbody>
        <tr v-for="item in paginatedTags" :key="item.name">
          <td>
            <Chip :variant="item.rule_count > 0 || item.in_config ? 'ok' : 'default'" class="nowrap-chip">
              {{ item.name }}
            </Chip>
          </td>
          <td style="text-align: center; font-weight: 600; font-variant-numeric: tabular-nums;">
            {{ item.dish_count }}
          </td>
          <td style="text-align: center; font-weight: 600; font-variant-numeric: tabular-nums;">
            {{ item.rule_count }}
          </td>
          <td>
            <div v-if="item.keywords.length > 0" class="kw-chip-list">
              <span v-for="kw in item.keywords.slice(0, 8)" :key="kw" class="kw-pill">{{ kw }}</span>
              <span v-if="item.keywords.length > 8" class="kw-more">+{{ item.keywords.length - 8 }}</span>
            </div>
            <span v-else class="text-mut">Chưa có từ khóa (chỉ gắn tay)</span>
          </td>
          <td style="text-align: right;">
            <div class="row-actions">
              <button
                type="button"
                class="btn btn-xs btn-secondary"
                title="Đổi tên / Gộp / Sửa từ khóa"
                @click="openEdit(item)"
              >
                <Edit class="btn-icon" />
              </button>
              <button
                type="button"
                class="btn btn-xs btn-danger"
                title="Xóa tag khỏi toàn bộ món & luật"
                @click="askDelete(item)"
              >
                <Trash2 class="btn-icon" />
              </button>
            </div>
          </td>
        </tr>
      </tbody>
    </DataTable>

    <BaseModal
      v-model="showModal"
      :title="isEditing ? `Sửa / Gộp Tag: ${originalName}` : 'Thêm Tag mới'"
      size="md"
      :prevent-close="saving"
      :dirty="isModalDirty"
    >
      <form id="adminTagForm" novalidate @submit.prevent="handleSave">
        <div v-if="formError" class="alert alert-error" role="alert">
          {{ formError }}
        </div>
        <div class="form-group">
          <label class="form-label">Tên Tag *</label>
          <input
            v-model="formName"
            type="text"
            class="form-input"
            :class="{ 'is-dirty-input': tagDirtyMap.name }"
            list="mergeTagSuggestions"
            placeholder="VD: thanh mát, giòn rụm, đặc sản..."
            required
          />
          <datalist v-if="isEditing" id="mergeTagSuggestions">
            <option v-for="t in mergeTargets" :key="t.name" :value="t.name" />
          </datalist>
          <p v-if="isEditing" class="field-hint">
            Nhập tên mới để đổi tên hàng loạt trên mọi món ăn &amp; luật CARS, hoặc chọn Tag đã có để gộp chung.
          </p>
        </div>

        <div class="form-group" style="margin-bottom: 0;">
          <label class="form-label">Từ khóa nhận diện tên món (cách nhau bởi dấu phẩy)</label>
          <textarea
            v-model="formKeywords"
            rows="3"
            class="form-input"
            :class="{ 'is-dirty-input': tagDirtyMap.keywords }"
            placeholder="VD: chè, trà, nước ép, giải nhiệt"
          />
          <p class="field-hint">
            Giúp gợi ý tự động nhận diện món phù hợp khi tên món chứa từ khóa trên, kể cả khi chưa gắn tag tay.
          </p>
        </div>

        <div v-if="tagChangedLabels.length > 0" class="dirty-summary-bar">
          <b>Chưa lưu ({{ tagChangedLabels.length }}):</b> {{ tagChangedLabels.join(', ') }}
        </div>
      </form>

      <template #footer="{ close }">
        <button type="button" class="btn btn-secondary" :disabled="saving" @click="close">Hủy</button>
        <button type="submit" form="adminTagForm" class="btn btn-primary" :disabled="saving">
          {{ saving ? 'Đang lưu...' : 'Lưu Tag' }}
        </button>
      </template>
    </BaseModal>

    <ConfirmDialog
      v-model="showDeleteConfirm"
      title="Xóa Tag khỏi hệ thống"
      :message="
        deletingTag
          ? `Xóa tag '${deletingTag.name}'? Tag sẽ bị gỡ khỏi ${deletingTag.dish_count} món ăn, ${deletingTag.rule_count} luật CARS và từ điển từ khóa.`
          : ''
      "
      confirm-text="Xóa Tag"
      :danger="true"
      :loading="deleting"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.tags-tab {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.tags-tab :deep(.wrap table) {
  min-width: 100%;
}

.summary-strip {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
  padding: 10px 14px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #f8fafc;
  font-size: 13px;
  color: var(--mut);
}

.summary-strip b {
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}

.dot-sep {
  opacity: 0.5;
}

.srch-icon {
  width: 15px;
  height: 15px;
  color: var(--mut);
  flex: none;
}

.nowrap-chip {
  white-space: nowrap;
}

.kw-chip-list {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  align-items: center;
}

.kw-pill {
  display: inline-block;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 999px;
  background: #f1f5f9;
  color: #334155;
  white-space: nowrap;
}

.kw-more {
  font-size: 11.5px;
  color: var(--mut);
  font-weight: 600;
}

.text-mut {
  font-size: 12px;
  color: #94a3b8;
}

.row-actions {
  display: inline-flex;
  gap: 6px;
  justify-content: flex-end;
}

.field-hint {
  margin: 5px 0 0;
  font-size: 12px;
  color: var(--mut);
  line-height: 1.4;
}
</style>
