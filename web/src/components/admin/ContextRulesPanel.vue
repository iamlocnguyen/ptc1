<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue';
import type { Category, ContextRule } from '../../types';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { splitCommaList } from '../../utils/text';
import BaseModal from '../common/BaseModal.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import DataTable from '../common/DataTable.vue';
import SwitchToggle from '../common/SwitchToggle.vue';
import TagInput from '../common/TagInput.vue';
import Chip from '../common/Chip.vue';
import { Plus, Search, Edit, Trash2 } from 'lucide-vue-next';

const { showToast } = useToast();

const rules = ref<ContextRule[]>([]);
const mealTypes = ref<Array<{ id: number; code: string; name: string }>>([]);
const categories = ref<Category[]>([]);
const contextTags = ref<string[]>([]);
const customTags = ref<string[]>([]);
const loading = ref(false);
const searchQuery = ref('');
const statusFilter = ref<'all' | 'active' | 'inactive'>('all');
const currentPage = ref(1);
const pageSize = 8;

const showModal = ref(false);
const saving = ref(false);
const editingRule = ref<ContextRule | null>(null);

const formCode = ref('');
const formName = ref('');
const formCondition = ref('CLEAR');
const formMinTemp = ref(20);
const formMaxTemp = ref(32);
const formMealTypeId = ref<number | null>(null);
const formTags = ref('');
const formSelectedCategories = ref<string[]>([]);
const formUserIntent = ref('');
const formIsActive = ref(true);

const showDeleteDialog = ref(false);
const deletingRule = ref<ContextRule | null>(null);
const deleting = ref(false);

const CONDITION_OPTIONS = [
  { value: 'CLEAR', label: 'Trời quang / Nắng (CLEAR)' },
  { value: 'SUNNY', label: 'Nắng nóng (SUNNY)' },
  { value: 'CLOUDY', label: 'Có mây (CLOUDY)' },
  { value: 'RAIN', label: 'Mưa (RAIN)' },
  { value: 'ANY', label: 'Mọi thời tiết (ANY)' },
];

const availableConditionOptions = computed(() => {
  const cur = formCondition.value.trim();
  if (cur && !CONDITION_OPTIONS.some((o) => o.value === cur)) {
    return [{ value: cur, label: cur }, ...CONDITION_OPTIONS];
  }
  return CONDITION_OPTIONS;
});

function parseSuggestedCategories(raw?: string | null): string[] {
  if (!raw || !raw.trim()) return [];
  let remaining = raw.trim();
  const matched: string[] = [];
  const sortedCats = [...categories.value].sort((a, b) => b.name.length - a.name.length);
  for (const cat of sortedCats) {
    const idx = remaining.toLowerCase().indexOf(cat.name.toLowerCase());
    if (idx !== -1) {
      matched.push(cat.name);
      remaining = remaining.slice(0, idx) + ' ' + remaining.slice(idx + cat.name.length);
    }
  }
  for (const tok of remaining.split(',')) {
    const t = tok.trim();
    if (t && !matched.some((m) => m.toLowerCase() === t.toLowerCase())) {
      matched.push(t);
    }
  }
  return matched;
}

function toggleCategorySelection(catName: string) {
  const idx = formSelectedCategories.value.indexOf(catName);
  if (idx !== -1) {
    formSelectedCategories.value.splice(idx, 1);
  } else {
    formSelectedCategories.value.push(catName);
  }
}

const filteredRules = computed(() => {
  const q = searchQuery.value.trim().toLowerCase();
  return rules.value.filter((r) => {
    if (statusFilter.value === 'active' && !r.is_active) return false;
    if (statusFilter.value === 'inactive' && r.is_active) return false;
    if (!q) return true;
    return `${r.rule_code} ${r.rule_name} ${r.weather_condition} ${r.meal_period} ${r.suggested_tags.join(' ')} ${r.suggested_categories || ''}`
      .toLowerCase()
      .includes(q);
  });
});

watch([searchQuery, statusFilter], () => {
  currentPage.value = 1;
});

const paginatedRules = computed(() => {
  const start = (currentPage.value - 1) * pageSize;
  return filteredRules.value.slice(start, start + pageSize);
});

async function loadTagSuggestions() {
  try {
    const res = await api.getDishTags();
    contextTags.value = res.context_tags || [];
    customTags.value = res.custom_tags || [];
  } catch {
    // ignore
  }
}

async function fetchData() {
  loading.value = true;
  try {
    const [rulesRes, mealsRes, catsRes] = await Promise.all([
      api.getContextRules(),
      api.getMealTypes(true),
      api.getAllCategories(false),
      loadTagSuggestions(),
    ]);
    rules.value = rulesRes;
    mealTypes.value = mealsRes;
    categories.value = catsRes;
  } catch (err: any) {
    showToast(err?.message || 'Không thể tải danh sách luật ngữ cảnh');
  } finally {
    loading.value = false;
  }
}

onMounted(fetchData);

const modalSnapshot = ref('');

function currentModalState(): string {
  return JSON.stringify([
    formCode.value,
    formName.value,
    formCondition.value,
    formMinTemp.value,
    formMaxTemp.value,
    formMealTypeId.value,
    formTags.value,
    formSelectedCategories.value,
    formUserIntent.value,
    formIsActive.value,
  ]);
}

const isModalDirty = computed(() => showModal.value && currentModalState() !== modalSnapshot.value);

function openCreate() {
  editingRule.value = null;
  formCode.value = `RULE_${Date.now().toString().slice(-4)}`;
  formName.value = '';
  formCondition.value = 'SUNNY';
  formMinTemp.value = 32;
  formMaxTemp.value = 40;
  formMealTypeId.value = mealTypes.value[0]?.id ?? null;
  formTags.value = '';
  formSelectedCategories.value = [];
  formUserIntent.value = '';
  formIsActive.value = true;
  modalSnapshot.value = currentModalState();
  showModal.value = true;
}

function openEdit(rule: ContextRule) {
  editingRule.value = rule;
  formCode.value = rule.rule_code;
  formName.value = rule.rule_name;
  formCondition.value = rule.weather_condition;
  formMinTemp.value = rule.min_temp;
  formMaxTemp.value = rule.max_temp;
  formMealTypeId.value = rule.meal_type_id ?? null;
  formTags.value = (rule.suggested_tags || []).join(', ');
  formSelectedCategories.value = parseSuggestedCategories(rule.suggested_categories);
  formUserIntent.value = rule.user_intent || '';
  formIsActive.value = rule.is_active;
  modalSnapshot.value = currentModalState();
  showModal.value = true;
}

async function handleSave() {
  if (!formCode.value.trim() || !formName.value.trim()) {
    showToast('Vui lòng nhập mã luật và tên luật');
    return;
  }
  const minTempRaw = String(formMinTemp.value ?? '').trim();
  const maxTempRaw = String(formMaxTemp.value ?? '').trim();
  const minTemp = Number(minTempRaw);
  const maxTemp = Number(maxTempRaw);
  if (!minTempRaw || !maxTempRaw || isNaN(minTemp) || isNaN(maxTemp)) {
    showToast('Vui lòng nhập đầy đủ nhiệt độ tối thiểu và tối đa hợp lệ');
    return;
  }
  if (minTemp > maxTemp) {
    showToast('Nhiệt độ tối thiểu phải nhỏ hơn hoặc bằng tối đa');
    return;
  }
  const tags = splitCommaList(formTags.value);

  const payload = {
    rule_code: formCode.value.trim(),
    rule_name: formName.value.trim(),
    weather_condition: formCondition.value.trim(),
    min_temp: minTemp,
    max_temp: maxTemp,
    meal_type_id: formMealTypeId.value,
    suggested_tags: tags,
    suggested_categories: formSelectedCategories.value.length > 0 ? formSelectedCategories.value.join(', ') : null,
    user_intent: formUserIntent.value.trim() || null,
    is_active: formIsActive.value,
  };

  saving.value = true;
  try {
    if (editingRule.value) {
      const updated = await api.updateContextRule(editingRule.value.id, payload);
      const idx = rules.value.findIndex((r) => r.id === updated.id);
      if (idx !== -1) rules.value[idx] = updated;
      showToast('Đã cập nhật luật ngữ cảnh');
    } else {
      const created = await api.createContextRule(payload);
      rules.value.push(created);
      showToast('Đã thêm luật ngữ cảnh mới');
    }
    showModal.value = false;
    loadTagSuggestions();
  } catch (err: any) {
    showToast(err?.message || 'Lưu luật ngữ cảnh thất bại');
  } finally {
    saving.value = false;
  }
}

async function toggleActive(rule: ContextRule) {
  try {
    const updated = await api.updateContextRule(rule.id, { is_active: !rule.is_active });
    const idx = rules.value.findIndex((r) => r.id === updated.id);
    if (idx !== -1) rules.value[idx] = updated;
  } catch (err: any) {
    showToast(err?.message || 'Không thể đổi trạng thái luật');
  }
}

function confirmDelete(rule: ContextRule) {
  deletingRule.value = rule;
  showDeleteDialog.value = true;
}

async function handleDelete() {
  if (!deletingRule.value) return;
  deleting.value = true;
  try {
    await api.deleteContextRule(deletingRule.value.id);
    rules.value = rules.value.filter((r) => r.id !== deletingRule.value!.id);
    showToast('Đã xoá luật ngữ cảnh');
    showDeleteDialog.value = false;
  } catch (err: any) {
    showToast(err?.message || 'Không thể xoá luật ngữ cảnh');
  } finally {
    deleting.value = false;
  }
}
</script>

<template>
  <div class="context-rules-wrap">
    <div class="card context-guide-card">
      <b>Luật ngữ cảnh nâng cao:</b> Dùng để ưu tiên thêm nhóm món và Tag theo tổ hợp <b>Thời tiết + Nhiệt độ + Khung giờ</b> (VD: Trưa nắng nóng → gợi ý đồ mát). Các luật đang bật sẽ kết hợp cùng 15 nhãn thời tiết.
    </div>

    <DataTable
    v-model:current-page="currentPage"
    :total-items="filteredRules.length"
    :page-size="pageSize"
    item-name="luật ngữ cảnh"
    :loading="loading"
    :empty="filteredRules.length === 0"
    empty-message="Không có luật ngữ cảnh phù hợp."
    empty-action="Đặt lại bộ lọc"
    @empty-action-click="searchQuery = ''; statusFilter = 'all'"
  >
    <template #toolbar>
      <label class="srch" aria-label="Tìm luật ngữ cảnh">
        <Search class="srch-icon" />
        <input v-model="searchQuery" type="text" placeholder="Tìm mã, tên, tag..." />
      </label>

      <div class="seg" role="group" aria-label="Lọc trạng thái luật">
        <button type="button" :class="{ on: statusFilter === 'all' }" @click="statusFilter = 'all'">
          Tất cả ({{ rules.length }})
        </button>
        <button type="button" :class="{ on: statusFilter === 'active' }" @click="statusFilter = 'active'">
          Đang bật
        </button>
        <button type="button" :class="{ on: statusFilter === 'inactive' }" @click="statusFilter = 'inactive'">
          Đang tắt
        </button>
      </div>

      <button type="button" class="btn btn-primary btn-sm" style="margin-left: auto;" @click="openCreate">
        <Plus class="btn-icon" />
        <span>Thêm luật</span>
      </button>
    </template>

    <thead>
      <tr>
        <th style="width: 170px;">Luật ngữ cảnh</th>
        <th style="width: 145px;">Ngữ cảnh</th>
        <th>Gợi ý nhóm món &amp; Tags</th>
        <th style="width: 58px; text-align: center;">Bật</th>
        <th style="width: 78px; text-align: right;">Thao tác</th>
      </tr>
    </thead>
    <tbody>
      <tr v-for="rule in paginatedRules" :key="rule.id">
        <td>
          <div style="font-weight: 600; color: #0f172a; line-height: 1.35;">{{ rule.rule_name }}</div>
          <div style="font-size: 11.5px; color: #64748b; margin-top: 2px;">{{ rule.rule_code }}</div>
        </td>
        <td>
          <div style="display: flex; flex-wrap: wrap; gap: 6px; align-items: center;">
            <Chip variant="default" style="white-space: nowrap;">{{ rule.weather_condition }}</Chip>
            <span style="font-size: 12.5px; font-weight: 600; white-space: nowrap; color: #334155;">
              {{ rule.min_temp }}°–{{ rule.max_temp }}°C
            </span>
          </div>
          <div style="font-size: 12px; color: #64748b; margin-top: 4px;">
            {{ rule.meal_period || 'Cả ngày' }}
          </div>
        </td>
        <td>
          <div style="display: flex; flex-wrap: wrap; gap: 4px; align-items: center;">
            <Chip
              v-for="catName in parseSuggestedCategories(rule.suggested_categories)"
              :key="`c-${catName}`"
              variant="default"
              style="white-space: nowrap;"
            >
              {{ catName }}
            </Chip>
            <Chip
              v-for="tag in rule.suggested_tags"
              :key="`t-${tag}`"
              variant="ok"
              style="white-space: nowrap;"
            >
              #{{ tag }}
            </Chip>
            <span
              v-if="!rule.suggested_categories && (!rule.suggested_tags || rule.suggested_tags.length === 0)"
              style="color: #94a3b8; font-size: 12px;"
            >
              Dùng mặc định theo 15 nhãn
            </span>
          </div>
        </td>
        <td style="text-align: center;">
          <SwitchToggle :model-value="rule.is_active" @update:model-value="toggleActive(rule)" />
        </td>
        <td style="text-align: right;">
          <div style="display: inline-flex; gap: 6px;">
            <button type="button" class="btn btn-xs btn-secondary" title="Sửa luật" @click="openEdit(rule)">
              <Edit class="btn-icon" />
            </button>
            <button type="button" class="btn btn-xs btn-danger" title="Xóa luật" @click="confirmDelete(rule)">
              <Trash2 class="btn-icon" />
            </button>
          </div>
        </td>
      </tr>
    </tbody>
  </DataTable>

    <BaseModal
      v-model="showModal"
      :title="editingRule ? 'Sửa luật ngữ cảnh' : 'Thêm luật ngữ cảnh mới'"
      subtitle="Hệ thống gợi ý áp dụng ngay lập tức sau khi lưu"
      max-width="580px"
      :prevent-close="saving"
      :dirty="isModalDirty"
    >
      <form id="contextRuleForm" @submit.prevent="handleSave">
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Mã luật *</label>
            <input v-model="formCode" type="text" class="form-input" placeholder="VD: RAIN_EVENING_WARM" required />
          </div>
          <div class="form-group">
            <label class="form-label">Điều kiện thời tiết *</label>
            <select v-model="formCondition" class="form-input">
              <option v-for="opt in availableConditionOptions" :key="opt.value" :value="opt.value">
                {{ opt.label }}
              </option>
            </select>
          </div>
        </div>

        <div class="form-group">
          <label class="form-label">Tên luật *</label>
          <input v-model="formName" type="text" class="form-input" placeholder="VD: Trưa nắng nóng giải nhiệt" required />
        </div>

        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Nhiệt độ tối thiểu (°C)</label>
            <input v-model.number="formMinTemp" type="number" step="0.5" class="form-input" required />
          </div>
          <div class="form-group">
            <label class="form-label">Nhiệt độ tối đa (°C)</label>
            <input v-model.number="formMaxTemp" type="number" step="0.5" class="form-input" required />
          </div>
        </div>

        <div class="form-group">
          <label class="form-label">Buổi ăn áp dụng</label>
          <select v-model="formMealTypeId" class="form-input">
            <option :value="null">Mọi buổi / Cả ngày</option>
            <option v-for="m in mealTypes" :key="m.id" :value="m.id">{{ m.name }}</option>
          </select>
        </div>

        <div class="form-group">
          <label class="form-label">Nhóm món gợi ý kèm theo (bấm chọn)</label>
          <div style="display: flex; flex-wrap: wrap; gap: 6px; padding: 8px; border: 1px solid #e2e8f0; border-radius: 8px;">
            <button
              v-for="cat in categories"
              :key="cat.id"
              type="button"
              class="btn btn-sm"
              :class="formSelectedCategories.includes(cat.name) ? 'btn-primary' : 'btn-secondary'"
              @click="toggleCategorySelection(cat.name)"
            >
              {{ cat.name }}
            </button>
          </div>
        </div>

        <div class="form-group">
          <label class="form-label">Tags gợi ý (nhấn Enter hoặc dấu phẩy để thêm)</label>
          <TagInput
            v-model="formTags"
            :context-tags="contextTags"
            :custom-tags="customTags"
            placeholder="VD: đồ uống, thanh mát, nước ép"
          />
        </div>

        <div class="form-group">
          <label class="form-label">Ghi chú ý định người dùng</label>
          <input v-model="formUserIntent" type="text" class="form-input" placeholder="VD: Cần đồ uống giải nhiệt buổi trưa" />
        </div>

        <div class="form-group" style="display: flex; align-items: center; gap: 10px;">
          <SwitchToggle v-model="formIsActive" />
          <span style="font-size: 13px;">Kích hoạt luật này</span>
        </div>
      </form>

      <template #footer="{ close }">
        <button type="button" class="btn btn-secondary" :disabled="saving" @click="close">Huỷ</button>
        <button type="submit" form="contextRuleForm" class="btn btn-primary" :disabled="saving">
          {{ saving ? 'Đang lưu...' : 'Lưu luật' }}
        </button>
      </template>
    </BaseModal>

    <ConfirmDialog
      v-model="showDeleteDialog"
      title="Xoá luật ngữ cảnh"
      :message="`Bạn chắc chắn muốn xoá luật '${deletingRule?.rule_name || ''}'?`"
      confirm-text="Xoá"
      :danger="true"
      :loading="deleting"
      @confirm="handleDelete"
    />
  </div>
</template>

<style scoped>
.context-rules-wrap {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.context-guide-card {
  padding: 10px 14px;
  font-size: 13px;
  color: var(--mut);
  background: var(--card);
  line-height: 1.45;
}

.context-guide-card b {
  color: var(--ink);
}

:deep(.wrap table) {
  min-width: 100%;
}

.srch-icon {
  width: 15px;
  height: 15px;
  color: var(--mut);
  flex: none;
}
</style>
