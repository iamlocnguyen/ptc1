<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import type { ContextRule } from '../../types';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import BaseModal from '../common/BaseModal.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import SwitchToggle from '../common/SwitchToggle.vue';
import TagInput from '../common/TagInput.vue';
import Chip from '../common/Chip.vue';
import { Plus, Search, Edit, Trash2 } from 'lucide-vue-next';

const { showToast } = useToast();

const rules = ref<ContextRule[]>([]);
const mealTypes = ref<Array<{ id: number; code: string; name: string }>>([]);
const loading = ref(false);
const searchQuery = ref('');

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

const filteredRules = computed(() => {
  const q = searchQuery.value.trim().toLowerCase();
  if (!q) return rules.value;
  return rules.value.filter((r) =>
    `${r.rule_code} ${r.rule_name} ${r.weather_condition} ${r.meal_period} ${r.suggested_tags.join(' ')}`
      .toLowerCase()
      .includes(q)
  );
});

async function fetchData() {
  loading.value = true;
  try {
    const [rulesRes, mealsRes] = await Promise.all([
      api.getContextRules(),
      api.getMealTypes(true),
    ]);
    rules.value = rulesRes;
    mealTypes.value = mealsRes;
  } catch (err: any) {
    showToast(err?.message || 'Không thể tải danh sách luật ngữ cảnh');
  } finally {
    loading.value = false;
  }
}

onMounted(fetchData);

function openCreate() {
  editingRule.value = null;
  formCode.value = `RULE_${Date.now().toString().slice(-4)}`;
  formName.value = '';
  formCondition.value = 'SUNNY';
  formMinTemp.value = 32;
  formMaxTemp.value = 40;
  formMealTypeId.value = mealTypes.value[0]?.id ?? null;
  formTags.value = '';
  formUserIntent.value = '';
  formIsActive.value = true;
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
  formUserIntent.value = rule.user_intent || '';
  formIsActive.value = rule.is_active;
  showModal.value = true;
}

async function handleSave() {
  if (!formCode.value.trim() || !formName.value.trim()) {
    showToast('Vui lòng nhập mã luật và tên luật');
    return;
  }
  if (formMinTemp.value > formMaxTemp.value) {
    showToast('Nhiệt độ tối thiểu phải nhỏ hơn hoặc bằng tối đa');
    return;
  }
  const tags = formTags.value
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);

  const payload = {
    rule_code: formCode.value.trim(),
    rule_name: formName.value.trim(),
    weather_condition: formCondition.value.trim(),
    min_temp: Number(formMinTemp.value),
    max_temp: Number(formMaxTemp.value),
    meal_type_id: formMealTypeId.value,
    suggested_tags: tags,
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
  <div class="card" style="padding: 18px;">
    <div style="display: flex; flex-wrap: wrap; gap: 12px; justify-content: space-between; align-items: center; margin-bottom: 14px;">
      <label class="srch" style="max-width: 360px; flex: 1;" aria-label="Tìm luật ngữ cảnh">
        <Search class="srch-icon" />
        <input v-model="searchQuery" type="text" placeholder="Tìm theo mã, tên, tag, điều kiện..." />
      </label>
      <button type="button" class="btn btn-primary" @click="openCreate">
        <Plus class="btn-icon" />
        <span>Thêm luật ngữ cảnh</span>
      </button>
    </div>

    <div v-if="loading" style="padding: 24px; text-align: center; color: #64748b;">
      Đang tải ma trận luật ngữ cảnh...
    </div>

    <div v-else style="overflow-x: auto;">
      <table style="width: 100%; border-collapse: collapse; font-size: 13px;">
        <thead>
          <tr style="text-align: left; border-bottom: 1px solid #e2e8f0; color: #64748b;">
            <th style="padding: 10px 8px;">Mã / Tên luật</th>
            <th style="padding: 10px 8px;">Thời tiết</th>
            <th style="padding: 10px 8px;">Nhiệt độ</th>
            <th style="padding: 10px 8px;">Buổi ăn</th>
            <th style="padding: 10px 8px;">Tags gợi ý</th>
            <th style="padding: 10px 8px;">Kích hoạt</th>
            <th style="padding: 10px 8px; text-align: right;">Thao tác</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="rule in filteredRules" :key="rule.id" style="border-bottom: 1px solid #f1f5f9;">
            <td style="padding: 10px 8px;">
              <div style="font-weight: 600; color: #0f172a;">{{ rule.rule_name }}</div>
              <div style="font-size: 11px; color: #64748b;">{{ rule.rule_code }}</div>
            </td>
            <td style="padding: 10px 8px;">
              <Chip variant="default">{{ rule.weather_condition }}</Chip>
            </td>
            <td style="padding: 10px 8px; white-space: nowrap;">
              {{ rule.min_temp }}°C – {{ rule.max_temp }}°C
            </td>
            <td style="padding: 10px 8px;">
              {{ rule.meal_period || 'Cả ngày' }}
            </td>
            <td style="padding: 10px 8px;">
              <div style="display: flex; flex-wrap: wrap; gap: 4px;">
                <Chip v-for="tag in rule.suggested_tags" :key="tag" variant="ok">{{ tag }}</Chip>
              </div>
            </td>
            <td style="padding: 10px 8px;">
              <SwitchToggle :model-value="rule.is_active" @update:model-value="toggleActive(rule)" />
            </td>
            <td style="padding: 10px 8px; text-align: right; white-space: nowrap;">
              <button type="button" class="btn btn-sm btn-secondary" style="margin-right: 6px;" @click="openEdit(rule)">
                <Edit class="btn-icon" />
              </button>
              <button type="button" class="btn btn-sm btn-secondary" @click="confirmDelete(rule)">
                <Trash2 class="btn-icon" />
              </button>
            </td>
          </tr>
          <tr v-if="filteredRules.length === 0">
            <td colspan="7" style="padding: 24px; text-align: center; color: #64748b;">
              Không có luật ngữ cảnh phù hợp.
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <BaseModal
      v-model="showModal"
      :title="editingRule ? 'Sửa luật ngữ cảnh' : 'Thêm luật ngữ cảnh mới'"
      subtitle="Hệ thống gợi ý áp dụng ngay lập tức sau khi lưu"
      max-width="560px"
      :prevent-close="saving"
    >
      <form id="contextRuleForm" @submit.prevent="handleSave">
        <div class="form-row">
          <div class="form-group">
            <label class="form-label">Mã luật *</label>
            <input v-model="formCode" type="text" class="form-input" required />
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
          <label class="form-label">Tags gợi ý (nhấn Enter hoặc dấu phẩy để thêm)</label>
          <TagInput v-model="formTags" placeholder="VD: đồ uống, thanh mát, nước ép" />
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

      <template #footer>
        <button type="button" class="btn btn-secondary" :disabled="saving" @click="showModal = false">Huỷ</button>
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
      :loading="deleting"
      @confirm="handleDelete"
    />
  </div>
</template>
