<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import type { AlgorithmConfig, AllergenRule } from '../../types';
import { getErrorMessage } from '../../types/errors';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { splitCommaList } from '../../utils/text';
import BaseModal from '../common/BaseModal.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import Chip from '../common/Chip.vue';
import { Plus, Edit, Trash2, Search, FolderTree, ShieldAlert } from 'lucide-vue-next';

const emit = defineEmits<{
  (e: 'updated'): void;
}>();

const { showToast } = useToast();

const loading = ref(false);
const saving = ref(false);
const configSnapshot = ref<Omit<AlgorithmConfig, 'config_key' | 'updated_at'> | null>(null);
const rules = ref<AllergenRule[]>([]);

const search = ref('');
const selectedName = ref<string | null>(null);

// Modal Thêm / Sửa (áp dụng cho cả Nhóm cha, Dị ứng độc lập hoặc Thành phần con)
const showModal = ref(false);
const modalTitle = ref('');
const editingTargetName = ref<string | null>(null);
const attachToParentName = ref<string | null>(null);
const modalName = ref('');
const modalAliases = ref('');
const modalChildren = ref('');
const modalKeywords = ref('');
const modalExcludes = ref('');
const formError = ref<string | null>(null);

// Xác nhận xóa
const showDeleteConfirm = ref(false);
const deletingTarget = ref<{ name: string; parentName?: string } | null>(null);

function getChildCount(rule: AllergenRule): number {
  const selfLower = rule.name.trim().toLowerCase();
  return (rule.children || []).filter((c) => c.trim().toLowerCase() !== selfLower).length;
}

const ruleByLower = computed(() => {
  const map = new Map<string, AllergenRule>();
  for (const r of rules.value) {
    map.set(r.name.trim().toLowerCase(), r);
  }
  return map;
});

// Tập tên đóng vai trò là "nhãn con" của ít nhất 1 nhóm cha khác
const childOnlySet = computed(() => {
  const s = new Set<string>();
  for (const r of rules.value) {
    for (const c of r.children || []) {
      const cf = c.trim().toLowerCase();
      if (cf && cf !== r.name.trim().toLowerCase()) {
        s.add(cf);
      }
    }
  }
  return s;
});

// Danh sách hiển thị ở cột trái: chỉ gồm Nhóm cha & Dị ứng độc lập (không trộn nhãn con ngang hàng)
const topLevelRules = computed(() => {
  return rules.value.filter((r) => {
    const isGroup = (r.children || []).length > 0;
    if (isGroup) return true;
    return !childOnlySet.value.has(r.name.trim().toLowerCase());
  });
});

const filteredTopLevel = computed(() => {
  const q = search.value.trim().toLowerCase();
  if (!q) return topLevelRules.value;
  return topLevelRules.value.filter((r) => {
    const childDetails = (r.children || [])
      .map((c) => {
        const cr = ruleByLower.value.get(c.trim().toLowerCase());
        return cr ? `${cr.name} ${cr.aliases.join(' ')} ${cr.name_keywords.join(' ')}` : c;
      })
      .join(' ');
    return `${r.name} ${r.aliases.join(' ')} ${r.name_keywords.join(' ')} ${childDetails}`
      .toLowerCase()
      .includes(q);
  });
});

const selectedRule = computed<AllergenRule | null>(() => {
  if (!selectedName.value) return filteredTopLevel.value[0] || null;
  return (
    ruleByLower.value.get(selectedName.value.toLowerCase()) ||
    filteredTopLevel.value[0] ||
    null
  );
});

const selectedChildren = computed(() => {
  if (!selectedRule.value) return [];
  const parentLower = selectedRule.value.name.trim().toLowerCase();
  return (selectedRule.value.children || [])
    .filter((c) => c.trim().toLowerCase() !== parentLower)
    .map((childName) => {
      const found = ruleByLower.value.get(childName.trim().toLowerCase());
      return (
        found || {
          name: childName,
          aliases: [],
          children: [],
          name_keywords: [],
          exclude_keywords: [],
        }
      );
    });
});

async function fetchRules() {
  loading.value = true;
  try {
    const res = await api.getAlgorithmConfig();
    configSnapshot.value = {
      weights_personalized: { ...res.weights_personalized },
      weights_cold_start: { ...res.weights_cold_start },
      weather_blend_category_pct: res.weather_blend_category_pct,
      budget_ceilings: { ...res.budget_ceilings },
      bonuses: { ...res.bonuses },
      allergen_rules: res.allergen_rules || [],
      tag_keyword_rules: res.tag_keyword_rules || {},
    };
    rules.value = (res.allergen_rules || []).map((r) => ({
      name: r.name,
      aliases: [...(r.aliases || [])],
      children: [...(r.children || [])],
      name_keywords: [...(r.name_keywords || [])],
      exclude_keywords: [...(r.exclude_keywords || [])],
    }));
    if (!selectedName.value && topLevelRules.value.length > 0) {
      selectedName.value = topLevelRules.value[0].name;
    }
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể tải danh sách quy tắc dị ứng'));
  } finally {
    loading.value = false;
  }
}

async function persistRules(successMsg: string): Promise<boolean> {
  if (!configSnapshot.value) return false;
  saving.value = true;
  try {
    const res = await api.updateAlgorithmConfig({
      ...configSnapshot.value,
      allergen_rules: rules.value,
    });
    rules.value = (res.allergen_rules || []).map((r) => ({
      name: r.name,
      aliases: [...(r.aliases || [])],
      children: [...(r.children || [])],
      name_keywords: [...(r.name_keywords || [])],
      exclude_keywords: [...(r.exclude_keywords || [])],
    }));
    showToast(successMsg);
    emit('updated');
    return true;
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Lưu quy tắc dị ứng thất bại'));
    return false;
  } finally {
    saving.value = false;
  }
}

const modalSnapshot = ref('');

function currentModalState(): string {
  return JSON.stringify([
    modalName.value,
    modalAliases.value,
    modalChildren.value,
    modalKeywords.value,
    modalExcludes.value,
  ]);
}

const isModalDirty = computed(() => showModal.value && currentModalState() !== modalSnapshot.value);

function openCreateTopLevel() {
  modalTitle.value = 'Thêm nhóm / chất dị ứng chính';
  formError.value = null;
  editingTargetName.value = null;
  attachToParentName.value = null;
  modalName.value = '';
  modalAliases.value = '';
  modalChildren.value = '';
  modalKeywords.value = '';
  modalExcludes.value = '';
  modalSnapshot.value = currentModalState();
  showModal.value = true;
}

function openEditRule(rule: AllergenRule, isChild = false) {
  modalTitle.value = isChild ? `Sửa thành phần con: ${rule.name}` : `Sửa dị ứng: ${rule.name}`;
  formError.value = null;
  editingTargetName.value = rule.name;
  attachToParentName.value = null;
  modalName.value = rule.name;
  modalAliases.value = (rule.aliases || []).join(', ');
  modalChildren.value = (rule.children || []).join(', ');
  modalKeywords.value = (rule.name_keywords || []).join(', ');
  modalExcludes.value = (rule.exclude_keywords || []).join(', ');
  modalSnapshot.value = currentModalState();
  showModal.value = true;
}

function openAddChild(parentRule: AllergenRule) {
  modalTitle.value = `Thêm thành phần con vào "${parentRule.name}"`;
  formError.value = null;
  editingTargetName.value = null;
  attachToParentName.value = parentRule.name;
  modalName.value = '';
  modalAliases.value = '';
  modalChildren.value = '';
  modalKeywords.value = '';
  modalExcludes.value = '';
  modalSnapshot.value = currentModalState();
  showModal.value = true;
}

async function saveModal() {
  formError.value = null;
  const cleanName = modalName.value.trim();
  if (!cleanName) {
    const msg = 'Vui lòng nhập tên chất gây dị ứng';
    formError.value = msg;
    showToast(msg);
    return;
  }

  const nextRule: AllergenRule = {
    name: cleanName,
    aliases: splitCommaList(modalAliases.value),
    children: attachToParentName.value ? [] : splitCommaList(modalChildren.value),
    name_keywords: splitCommaList(modalKeywords.value),
    exclude_keywords: splitCommaList(modalExcludes.value),
  };

  if (editingTargetName.value) {
    const oldLower = editingTargetName.value.toLowerCase();
    const dup = rules.value.find(
      (r) => r.name.toLowerCase() === cleanName.toLowerCase() && r.name.toLowerCase() !== oldLower
    );
    if (dup) {
      const msg = `Tên "${cleanName}" đã tồn tại`;
      formError.value = msg;
      showToast(msg);
      return;
    }
    const idx = rules.value.findIndex((r) => r.name.toLowerCase() === oldLower);
    if (idx !== -1) {
      rules.value[idx] = nextRule;
    } else {
      rules.value.push(nextRule);
    }
    // Đồng bộ tên nếu đang được tham chiếu làm nhãn con trong nhóm cha
    if (oldLower !== cleanName.toLowerCase()) {
      for (const r of rules.value) {
        r.children = (r.children || []).map((c) => (c.toLowerCase() === oldLower ? cleanName : c));
      }
      if (selectedName.value?.toLowerCase() === oldLower) {
        selectedName.value = cleanName;
      }
    }
  } else if (attachToParentName.value) {
    const parent = rules.value.find(
      (r) => r.name.toLowerCase() === attachToParentName.value!.toLowerCase()
    );
    if (parent && !parent.children.some((c) => c.toLowerCase() === cleanName.toLowerCase())) {
      parent.children.push(cleanName);
    }
    const existingChild = rules.value.find((r) => r.name.toLowerCase() === cleanName.toLowerCase());
    if (!existingChild) {
      rules.value.push(nextRule);
    } else if (nextRule.name_keywords.length > 0 || nextRule.aliases.length > 0 || nextRule.exclude_keywords.length > 0) {
      existingChild.aliases = Array.from(new Set([...existingChild.aliases, ...nextRule.aliases]));
      existingChild.name_keywords = Array.from(new Set([...existingChild.name_keywords, ...nextRule.name_keywords]));
      existingChild.exclude_keywords = Array.from(new Set([...existingChild.exclude_keywords, ...nextRule.exclude_keywords]));
    }
  } else {
    if (rules.value.some((r) => r.name.toLowerCase() === cleanName.toLowerCase())) {
      const msg = `Dị ứng "${cleanName}" đã tồn tại`;
      formError.value = msg;
      showToast(msg);
      return;
    }
    rules.value.unshift(nextRule);
    selectedName.value = cleanName;
  }

  const ok = await persistRules(`Đã lưu "${cleanName}"`);
  if (ok) showModal.value = false;
}

function askDelete(name: string, parentName?: string) {
  deletingTarget.value = { name, parentName };
  showDeleteConfirm.value = true;
}

async function confirmDelete() {
  if (!deletingTarget.value) return;
  const { name, parentName } = deletingTarget.value;
  const targetLower = name.toLowerCase();

  if (parentName) {
    const parent = rules.value.find((r) => r.name.toLowerCase() === parentName.toLowerCase());
    if (parent) {
      parent.children = parent.children.filter((c) => c.toLowerCase() !== targetLower);
    }
    // Nếu không còn nhóm cha nào chứa nhãn này và nó không có từ khóa riêng -> xóa luôn rule phụ
    const stillUsedAsChild = rules.value.some((r) =>
      r.children.some((c) => c.toLowerCase() === targetLower)
    );
    if (!stillUsedAsChild) {
      rules.value = rules.value.filter((r) => r.name.toLowerCase() !== targetLower);
    }
    const ok = await persistRules(`Đã gỡ "${name}" khỏi nhóm "${parentName}"`);
    if (ok) showDeleteConfirm.value = false;
  } else {
    rules.value = rules.value.filter((r) => r.name.toLowerCase() !== targetLower);
    for (const r of rules.value) {
      r.children = r.children.filter((c) => c.toLowerCase() !== targetLower);
    }
    if (selectedName.value?.toLowerCase() === targetLower) {
      selectedName.value = null;
    }
    const ok = await persistRules(`Đã xóa "${name}"`);
    if (ok) showDeleteConfirm.value = false;
  }
}

onMounted(fetchRules);
</script>

<template>
  <div class="allergen-panel">
    <div v-if="loading" class="card pad" style="text-align: center; color: var(--mut);">
      Đang tải cây quy tắc dị ứng...
    </div>

    <div v-else class="split">
      <!-- CỘT TRÁI: NHÓM CHA & DỊ ỨNG CHÍNH -->
      <aside class="card master-pane">
        <div class="pane-head">
          <div class="pane-title">
            <FolderTree class="pane-icon" />
            <span>Dị ứng chính ({{ topLevelRules.length }})</span>
          </div>
          <button
            type="button"
            class="btn btn-primary btn-xs"
            title="Thêm nhóm hoặc chất dị ứng mới"
            @click="openCreateTopLevel"
          >
            <Plus class="btn-icon" />
            <span>Thêm</span>
          </button>
        </div>

        <label class="srch" style="max-width: 100%; flex: none;" aria-label="Tìm chất dị ứng">
          <Search class="srch-icon" />
          <input v-model="search" type="text" placeholder="Tìm dị ứng..." />
        </label>

        <nav class="group-list">
          <button
            v-for="rule in filteredTopLevel"
            :key="rule.name"
            type="button"
            class="li"
            :class="{ on: selectedRule?.name === rule.name }"
            @click="selectedName = rule.name"
          >
            <div class="li-main">
              <b>{{ rule.name }}</b>
              <small v-if="rule.aliases.length > 0">{{ rule.aliases.join(', ') }}</small>
              <small v-else-if="getChildCount(rule) > 0">Gồm {{ getChildCount(rule) }} thành phần</small>
              <small v-else>Dị ứng đơn</small>
            </div>
            <span v-if="getChildCount(rule) > 0" class="count-pill">{{ getChildCount(rule) }} mục</span>
          </button>

          <div v-if="filteredTopLevel.length === 0" class="empty-note">
            Không tìm thấy mục phù hợp.
          </div>
        </nav>
      </aside>

      <!-- CỘT PHẢI: CHI TIẾT NHÓM CHA + CÁC THÀNH PHẦN CON -->
      <div class="card detail-pane">
        <div v-if="!selectedRule" class="empty-note" style="padding: 40px;">
          Chọn một mục dị ứng ở cột bên trái để xem chi tiết.
        </div>

        <template v-else>
          <div class="detail-head">
            <div>
              <div style="display: flex; align-items: center; gap: 8px; flex-wrap: wrap;">
                <ShieldAlert style="width: 18px; height: 18px; color: var(--bad);" />
                <h3>{{ selectedRule.name }}</h3>
                <Chip :variant="selectedRule.children.length > 0 ? 'ok' : 'default'">
                  {{ selectedRule.children.length > 0 ? 'Nhóm tổng hợp' : 'Dị ứng riêng lẻ' }}
                </Chip>
              </div>
              <p class="detail-sub">
                Khi người dùng chọn <b>{{ selectedRule.name }}</b>, hệ thống tự chặn mọi nguyên liệu &amp; tên món khớp quy tắc này<template v-if="selectedChildren.length > 0"> cùng toàn bộ {{ selectedChildren.length }} thành phần con bên dưới</template>.
              </p>
            </div>

            <div class="head-actions">
              <button type="button" class="btn btn-secondary btn-sm" @click="openEditRule(selectedRule, false)">
                <Edit class="btn-icon" />
                <span>Sửa</span>
              </button>
              <button type="button" class="btn btn-danger btn-sm" :disabled="saving" @click="askDelete(selectedRule.name)">
                <Trash2 class="btn-icon" />
                <span>Xóa</span>
              </button>
            </div>
          </div>

          <div class="detail-body">
            <!-- Thông tin nhận diện của mục đang chọn -->
            <div class="info-box">
              <div class="info-row">
                <span class="info-lbl">Tên gọi tương đương:</span>
                <div v-if="selectedRule.aliases.length > 0" class="chip-wrap">
                  <span v-for="a in selectedRule.aliases" :key="a" class="mini-pill alias">{{ a }}</span>
                </div>
                <span v-else class="text-mut">Không có</span>
              </div>

              <div class="info-row">
                <span class="info-lbl">Nhận diện qua tên món:</span>
                <div v-if="selectedRule.name_keywords.length > 0" class="chip-wrap">
                  <span v-for="kw in selectedRule.name_keywords" :key="kw" class="mini-pill kw">{{ kw }}</span>
                </div>
                <span v-else class="text-mut">Nhận diện qua nguyên liệu của món ăn</span>
              </div>

              <div v-if="selectedRule.exclude_keywords.length > 0" class="info-row">
                <span class="info-lbl">Không chặn nếu chứa:</span>
                <div class="chip-wrap">
                  <span v-for="ex in selectedRule.exclude_keywords" :key="ex" class="mini-pill ex">{{ ex }}</span>
                </div>
              </div>
            </div>

            <!-- Danh sách thành phần con trực thuộc -->
            <div class="children-section">
              <div class="children-head">
                <div>
                  <h4>Thành phần con thuộc "{{ selectedRule.name }}" ({{ selectedChildren.length }})</h4>
                  <p class="text-mut">Các thành phần con nằm gọn trong nhóm cha này để người dùng lọc riêng lẻ hoặc lọc theo cả nhóm.</p>
                </div>
                <button type="button" class="btn btn-primary btn-sm" @click="openAddChild(selectedRule)">
                  <Plus class="btn-icon" />
                  <span>Thêm thành phần con</span>
                </button>
              </div>

              <div v-if="selectedChildren.length === 0" class="empty-children">
                Chưa có thành phần con nào. Bạn có thể bấm <b>+ Thêm thành phần con</b> nếu đây là một nhóm dị ứng lớn.
              </div>

              <div v-else class="children-grid">
                <div v-for="child in selectedChildren" :key="child.name" class="child-card">
                  <div class="child-card-top">
                    <b>{{ child.name }}</b>
                    <div class="row-actions">
                      <button
                        type="button"
                        class="btn btn-xs btn-secondary"
                        title="Sửa từ khóa / alias của thành phần con"
                        @click="openEditRule(child, true)"
                      >
                        <Edit class="btn-icon" />
                      </button>
                      <button
                        type="button"
                        class="btn btn-xs btn-danger"
                        title="Gỡ thành phần con khỏi nhóm"
                        :disabled="saving"
                        @click="askDelete(child.name, selectedRule.name)"
                      >
                        <Trash2 class="btn-icon" />
                      </button>
                    </div>
                  </div>

                  <div class="child-meta">
                    <div v-if="child.aliases.length > 0" class="child-meta-line">
                      <span class="child-meta-lbl">Gọi khác:</span>
                      <span>{{ child.aliases.join(', ') }}</span>
                    </div>
                    <div v-if="child.name_keywords.length > 0" class="child-meta-line">
                      <span class="child-meta-lbl">Từ khóa:</span>
                      <span>{{ child.name_keywords.join(', ') }}</span>
                    </div>
                    <div v-if="child.exclude_keywords.length > 0" class="child-meta-line" style="color: var(--bad);">
                      <span class="child-meta-lbl">Trừ:</span>
                      <span>{{ child.exclude_keywords.join(', ') }}</span>
                    </div>
                    <span v-if="child.aliases.length === 0 && child.name_keywords.length === 0" class="text-mut">
                      Khớp theo bảng nguyên liệu
                    </span>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </template>
      </div>
    </div>

    <!-- Modal Thêm / Sửa -->
    <BaseModal
      v-model="showModal"
      :title="modalTitle"
      size="md"
      :prevent-close="saving"
      :dirty="isModalDirty"
    >
      <form id="allergenTreeForm" novalidate @submit.prevent="saveModal">
        <div v-if="formError" class="alert alert-error" role="alert">
          {{ formError }}
        </div>
        <div class="form-group">
          <label class="form-label">Tên chuẩn *</label>
          <input v-model="modalName" type="text" class="form-input" placeholder="VD: Hải sản hoặc Tôm hùm" required />
        </div>
        <div class="form-group">
          <label class="form-label">Tên gọi khác / Aliases (phân cách bởi dấu phẩy)</label>
          <input v-model="modalAliases" type="text" class="form-input" placeholder="VD: Sữa bò, Bột mì" />
        </div>
        <div v-if="!attachToParentName" class="form-group">
          <label class="form-label">Danh sách thành phần con (nếu là nhóm cha, cách bởi dấu phẩy)</label>
          <input v-model="modalChildren" type="text" class="form-input" placeholder="VD: Tôm, Cua đồng, Mực, Cá" />
        </div>
        <div class="form-group">
          <label class="form-label">Từ khóa quét tên món (cách bởi dấu phẩy)</label>
          <input v-model="modalKeywords" type="text" class="form-input" placeholder="VD: tôm, tép" />
        </div>
        <div class="form-group" style="margin-bottom: 0;">
          <label class="form-label">Từ khóa loại trừ để tránh chặn nhầm (tùy chọn)</label>
          <input v-model="modalExcludes" type="text" class="form-input" placeholder="VD: sữa đậu" />
        </div>
      </form>
      <template #footer="{ close }">
        <button type="button" class="btn btn-secondary" :disabled="saving" @click="close">Hủy</button>
        <button type="submit" form="allergenTreeForm" class="btn btn-primary" :disabled="saving">
          {{ saving ? 'Đang lưu...' : 'Lưu' }}
        </button>
      </template>
    </BaseModal>

    <ConfirmDialog
      v-model="showDeleteConfirm"
      :title="deletingTarget?.parentName ? 'Gỡ thành phần con khỏi nhóm' : 'Xóa quy tắc dị ứng'"
      :message="
        deletingTarget?.parentName
          ? `Gỡ '${deletingTarget.name}' khỏi nhóm '${deletingTarget.parentName}'?`
          : `Xóa hoàn toàn '${deletingTarget?.name || ''}' khỏi quy tắc dị ứng?`
      "
      confirm-text="Xác nhận"
      :danger="true"
      :loading="saving"
      @confirm="confirmDelete"
    />
  </div>
</template>

<style scoped>
.split {
  display: grid;
  grid-template-columns: 270px minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}

@media (max-width: 960px) {
  .split {
    grid-template-columns: 1fr;
  }
}

.master-pane {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.pane-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.pane-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13.5px;
  font-weight: 700;
  color: var(--ink);
}

.pane-icon {
  width: 15px;
  height: 15px;
  color: var(--pri);
}

.group-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  max-height: 520px;
  overflow-y: auto;
}

.li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 9px 10px;
  border-radius: 8px;
  border: 1px solid transparent;
  background: none;
  text-align: left;
  width: 100%;
  transition: var(--transition);
}

.li:hover {
  background: #f8fafc;
}

.li.on {
  background: var(--pri-s);
  border-color: color-mix(in srgb, var(--pri) 22%, transparent);
}

.li-main {
  min-width: 0;
  flex: 1;
}

.li-main b {
  display: block;
  font-size: 13.5px;
  color: var(--ink);
}

.li-main small {
  display: block;
  font-size: 11.5px;
  color: var(--mut);
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.count-pill {
  font-size: 11px;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 999px;
  background: #f1f5f9;
  color: #334155;
  white-space: nowrap;
}

.li.on .count-pill {
  background: #ffffff;
  color: var(--pri);
}

.detail-pane {
  padding: 18px;
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.detail-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding-bottom: 14px;
  border-bottom: 1px solid var(--line);
}

.detail-head h3 {
  margin: 0;
  font-size: 17px;
  font-weight: 700;
  color: var(--ink);
}

.detail-sub {
  margin: 5px 0 0;
  font-size: 12.5px;
  color: var(--mut);
  line-height: 1.45;
}

.head-actions {
  display: flex;
  gap: 8px;
  flex-shrink: 0;
}

.detail-body {
  display: flex;
  flex-direction: column;
  gap: 18px;
}

.info-box {
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding: 12px 14px;
  border-radius: 10px;
  background: #f8fafc;
  border: 1px solid var(--line);
}

.info-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}

.info-lbl {
  font-size: 12.5px;
  font-weight: 600;
  color: var(--mut);
  min-width: 155px;
}

.children-section {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.children-head {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
  gap: 10px;
}

.children-head h4 {
  margin: 0;
  font-size: 14.5px;
  font-weight: 700;
  color: var(--ink);
}

.children-head p {
  margin: 2px 0 0;
}

.empty-children {
  padding: 20px;
  border: 1px dashed var(--line);
  border-radius: 10px;
  text-align: center;
  font-size: 13px;
  color: var(--mut);
}

.children-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 10px;
}

.child-card {
  padding: 11px 12px;
  border: 1px solid var(--line);
  border-radius: 10px;
  background: #ffffff;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.child-card-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
}

.child-card-top b {
  font-size: 13.5px;
  color: var(--ink);
}

.child-meta {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.srch-icon {
  width: 15px;
  height: 15px;
  color: var(--mut);
  flex: none;
}

.chip-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  align-items: center;
}

.mini-pill {
  font-size: 11.5px;
  padding: 2px 8px;
  border-radius: 999px;
  white-space: nowrap;
}

.mini-pill.kw {
  background: #f1f5f9;
  color: #334155;
}

.mini-pill.alias {
  background: #eff6ff;
  color: #1d4ed8;
}

.mini-pill.ex {
  background: #fef2f2;
  color: #b91c1c;
}

.text-mut {
  font-size: 12px;
  color: #94a3b8;
}

.empty-note {
  padding: 18px;
  text-align: center;
  font-size: 13px;
  color: var(--mut);
}

.row-actions {
  display: inline-flex;
  gap: 4px;
}

.child-meta-line {
  font-size: 12px;
  line-height: 1.45;
  color: var(--mut);
}

.child-meta-lbl {
  font-weight: 600;
  color: var(--ink);
  margin-right: 4px;
}
</style>
