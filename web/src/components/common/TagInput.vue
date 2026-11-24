<script setup lang="ts">
import { ref, computed } from 'vue';
import { X, Plus, Check, ChevronDown, ChevronUp } from 'lucide-vue-next';

const props = withDefaults(
  defineProps<{
    modelValue: string;
    contextTags?: string[];
    customTags?: string[];
    placeholder?: string;
  }>(),
  {
    contextTags: () => [],
    customTags: () => [],
    placeholder: 'Thêm thẻ đặc tính...',
  }
);

const emit = defineEmits<{
  (e: 'update:modelValue', val: string): void;
}>();

const inputSearchText = ref('');
const isInputFocused = ref(false);
const inputEl = ref<HTMLInputElement | null>(null);

// Trạng thái mở rộng bảng duyệt danh mục thẻ
const isBrowserOpen = ref(false);
const activeTagTab = ref<'all' | 'context' | 'custom'>('all');

function normalizeText(str: string): string {
  if (!str) return '';
  return str
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'd')
    .trim();
}

// Danh sách các tag hiện đang chọn (tách theo dấu phẩy)
const selectedTags = computed<string[]>(() => {
  if (!props.modelValue) return [];
  return props.modelValue
    .split(',')
    .map((s) => s.trim())
    .filter(Boolean);
});

// Set các tag đã chuẩn hóa để tra cứu nhanh
const selectedTagsNormSet = computed<Set<string>>(() => {
  return new Set(selectedTags.value.map((t) => normalizeText(t)));
});

function isTagSelected(tag: string): boolean {
  return selectedTagsNormSet.value.has(normalizeText(tag));
}

function updateList(newList: string[]) {
  const seen = new Set<string>();
  const cleanList: string[] = [];
  for (const item of newList) {
    const trimmed = item.trim();
    const lower = normalizeText(trimmed);
    if (trimmed && !seen.has(lower)) {
      seen.add(lower);
      cleanList.push(trimmed);
    }
  }
  emit('update:modelValue', cleanList.join(', '));
}

function addTag(name: string) {
  const trimmed = name.trim().replace(/^,+|,+$/g, '');
  if (!trimmed) return;
  if (!isTagSelected(trimmed)) {
    updateList([...selectedTags.value, trimmed]);
  }
  inputSearchText.value = '';
}

function removeTag(index: number) {
  const list = [...selectedTags.value];
  list.splice(index, 1);
  updateList(list);
}

function toggleTag(name: string) {
  const trimmed = name.trim();
  const lower = normalizeText(trimmed);
  const idx = selectedTags.value.findIndex((s) => normalizeText(s) === lower);
  if (idx >= 0) {
    removeTag(idx);
  } else {
    addTag(trimmed);
  }
}

function handleInputKeyDown(e: KeyboardEvent) {
  if (e.key === 'Enter' || e.key === ',') {
    e.preventDefault();
    if (inputSearchText.value.trim()) {
      addTag(inputSearchText.value);
    }
  } else if (e.key === 'Backspace' && !inputSearchText.value && selectedTags.value.length > 0) {
    removeTag(selectedTags.value.length - 1);
  }
}

function handleBlur() {
  setTimeout(() => {
    isInputFocused.value = false;
  }, 200);
}

// Tổng hợp danh sách thẻ duy nhất
const allSuggestedTags = computed(() => {
  const set = new Set<string>();
  const list: string[] = [];

  for (const t of props.contextTags || []) {
    const norm = normalizeText(t);
    if (!set.has(norm)) {
      set.add(norm);
      list.push(t);
    }
  }

  for (const t of props.customTags || []) {
    const norm = normalizeText(t);
    if (!set.has(norm)) {
      set.add(norm);
      list.push(t);
    }
  }

  return list;
});

// Danh sách các thẻ tự do (không thuộc context tags)
const customTagsOnly = computed(() => {
  const contextNormSet = new Set((props.contextTags || []).map((t) => normalizeText(t)));
  return (props.customTags || []).filter((t) => !contextNormSet.has(normalizeText(t)));
});

// Thẻ hiển thị trong bảng duyệt theo tab đang chọn
const displayedBrowserTags = computed(() => {
  if (activeTagTab.value === 'context') {
    return props.contextTags || [];
  }
  if (activeTagTab.value === 'custom') {
    return customTagsOnly.value;
  }
  return allSuggestedTags.value;
});

// Danh sách gợi ý nhanh 1 chạm (6-8 tag phổ biến)
const quickSuggestions = computed(() => {
  const list = allSuggestedTags.value;
  return list.slice(0, 8);
});

// Dropdown kết quả khi gõ tìm kiếm
const searchResults = computed(() => {
  const q = normalizeText(inputSearchText.value);
  if (!q) return [];
  return allSuggestedTags.value.filter(
    (t) => !isTagSelected(t) && normalizeText(t).includes(q)
  );
});

const canCreateNew = computed(() => {
  const q = inputSearchText.value.trim();
  if (!q) return false;
  return !isTagSelected(q);
});
</script>

<template>
  <div class="tag-input-box">
    <!-- 1. Vùng nhập & chứa Tag Chips -->
    <div
      class="chip-input-container"
      :class="{ focused: isInputFocused }"
      @click="inputEl?.focus()"
    >
      <!-- Các chip đã chọn -->
      <TransitionGroup name="list-stagger">
        <span
          v-for="(tag, idx) in selectedTags"
          :key="tag"
          class="selected-chip"
          :style="{ '--stagger-index': idx }"
        >
          <span>{{ tag }}</span>
          <button
            type="button"
            class="chip-remove interactive-press"
            title="Xóa thẻ"
            @click.stop="removeTag(idx)"
          >
            <X class="w-3.5 h-3.5" />
          </button>
        </span>
      </TransitionGroup>

      <!-- Ô gõ inline -->
      <input
        ref="inputEl"
        v-model="inputSearchText"
        type="text"
        class="inline-input"
        :placeholder="selectedTags.length === 0 ? placeholder : 'Thêm thẻ khác...'"
        @focus="isInputFocused = true"
        @blur="handleBlur"
        @keydown="handleInputKeyDown"
      />

      <!-- Dropdown tìm kiếm khi gõ -->
      <div
        v-if="isInputFocused && inputSearchText.trim()"
        class="autocomplete-dropdown"
      >
        <div
          v-if="canCreateNew"
          class="dropdown-item create-item"
          @mousedown.prevent="addTag(inputSearchText)"
        >
          <Plus class="w-4 h-4 text-emerald-600" />
          <span>Thêm: <strong>"{{ inputSearchText.trim() }}"</strong></span>
        </div>

        <div
          v-for="t in searchResults"
          :key="t"
          class="dropdown-item"
          @mousedown.prevent="addTag(t)"
        >
          <span>{{ t }}</span>
        </div>
      </div>
    </div>

    <!-- 2. Hàng Gợi ý nhanh (Đồng bộ kiểu dáng với gợi ý nguyên liệu) -->
    <div v-if="quickSuggestions.length > 0" class="smart-suggestion-card">
      <div class="smart-header">
        <span class="smart-title">Gợi ý thẻ phổ biến:</span>
      </div>

      <div class="smart-chips-grid">
        <button
          v-for="tag in quickSuggestions"
          :key="tag"
          type="button"
          class="smart-chip"
          :class="{ active: isTagSelected(tag) }"
          @click="toggleTag(tag)"
        >
          <component :is="isTagSelected(tag) ? Check : Plus" class="w-3 h-3 text-slate-400" />
          <span>{{ tag }}</span>
        </button>
      </div>
    </div>

    <!-- 3. Thanh bật/tắt duyệt danh mục theo Thẻ (Đồng bộ 100% với Nhóm nguyên liệu) -->
    <div v-if="allSuggestedTags.length > 0" class="group-browser-section">
      <button
        type="button"
        class="toggle-browser-btn"
        @click="isBrowserOpen = !isBrowserOpen"
      >
        <span class="toggle-btn-left">
          Duyệt theo danh mục thẻ đặc tính ({{ allSuggestedTags.length }} thẻ)
        </span>
        <component
          :is="isBrowserOpen ? ChevronUp : ChevronDown"
          class="w-3.5 h-3.5 text-slate-400"
        />
      </button>

      <!-- Panel duyệt thẻ dạng tabs cuộn -->
      <div v-if="isBrowserOpen" class="group-browser-panel">
        <div class="group-tabs-row">
          <button
            type="button"
            class="group-tab"
            :class="{ active: activeTagTab === 'all' }"
            @click="activeTagTab = 'all'"
          >
            Tất cả ({{ allSuggestedTags.length }})
          </button>
          <button
            v-if="(contextTags || []).length > 0"
            type="button"
            class="group-tab"
            :class="{ active: activeTagTab === 'context' }"
            @click="activeTagTab = 'context'"
          >
            Ngữ cảnh thời tiết ({{ (contextTags || []).length }})
          </button>
          <button
            v-if="customTagsOnly.length > 0"
            type="button"
            class="group-tab"
            :class="{ active: activeTagTab === 'custom' }"
            @click="activeTagTab = 'custom'"
          >
            Thẻ khác ({{ customTagsOnly.length }})
          </button>
        </div>

        <!-- Lưới thẻ trong nhóm -->
        <div class="group-tags-grid">
          <button
            v-for="tag in displayedBrowserTags"
            :key="tag"
            type="button"
            class="browse-chip"
            :class="{ selected: isTagSelected(tag) }"
            @click="toggleTag(tag)"
          >
            <component
              :is="isTagSelected(tag) ? Check : Plus"
              class="w-3 h-3"
            />
            <span>{{ tag }}</span>
          </button>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.tag-input-box {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
}

/* 1. Tag Container Input (đồng bộ 100% với IngredientInput) */
.chip-input-container {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  min-height: 44px;
  background: var(--card, #ffffff);
  border: 1px solid var(--line, #cbd5e1);
  border-radius: 8px;
  position: relative;
  cursor: text;
  transition: all 0.2s ease;
}

.chip-input-container.focused {
  border-color: #10b981;
  box-shadow: 0 0 0 3px rgba(16, 185, 129, 0.15);
}

.selected-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 8px;
  background: #ecfdf5;
  border: 1px solid #a7f3d0;
  border-radius: 6px;
  color: #065f46;
  font-size: 13px;
  font-weight: 500;
  line-height: 1.2;
}

.chip-remove {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  background: transparent;
  border: none;
  cursor: pointer;
  color: #059669;
  padding: 1px;
  border-radius: 50%;
  transition: background 0.15s ease;
}

.chip-remove:hover {
  background: #d1fae5;
  color: #b91c1c;
}

.inline-input {
  flex: 1;
  min-width: 140px;
  border: none;
  outline: none;
  background: transparent;
  font-size: 13px;
  color: var(--fg, #1e293b);
  padding: 4px 2px;
}

.inline-input::placeholder {
  color: #94a3b8;
  font-size: 13px;
}

/* Dropdown Autocomplete gọn gàng */
.autocomplete-dropdown {
  position: absolute;
  top: calc(100% + 4px);
  left: 0;
  right: 0;
  background: #ffffff;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  box-shadow: 0 10px 20px -3px rgba(0, 0, 0, 0.1), 0 4px 6px -4px rgba(0, 0, 0, 0.05);
  max-height: 200px;
  overflow-y: auto;
  z-index: 100;
  padding: 4px;
}

.dropdown-item {
  display: flex;
  align-items: center;
  gap: 6px;
  width: 100%;
  padding: 7px 10px;
  font-size: 13px;
  color: #334155;
  border-radius: 6px;
  cursor: pointer;
  transition: background 0.12s ease;
}

.dropdown-item:hover {
  background: #f1f5f9;
}

.dropdown-item.create-item {
  color: #065f46;
  background: #ecfdf5;
  font-weight: 500;
}

.dropdown-item.create-item:hover {
  background: #d1fae5;
}

/* 2. Smart Suggestion Card (đồng bộ 100% với IngredientInput) */
.smart-suggestion-card {
  background: #f8fafc;
  border: 1px dashed #cbd5e1;
  border-radius: 8px;
  padding: 8px 10px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.smart-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.smart-title {
  font-size: 12px;
  font-weight: 600;
  color: #475569;
}

.smart-chips-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.smart-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 500;
  background: #ffffff;
  border: 1px solid #cbd5e1;
  color: #334155;
  padding: 3px 8px;
  border-radius: 6px;
  cursor: pointer;
  transition: all 0.15s ease;
}

.smart-chip:hover {
  border-color: #10b981;
  color: #065f46;
}

.smart-chip.active {
  background: #ecfdf5;
  border-color: #10b981;
  color: #065f46;
  font-weight: 600;
}

/* 3. Group Browser Section (đồng bộ 100% với IngredientInput) */
.group-browser-section {
  display: flex;
  flex-direction: column;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  overflow: hidden;
  background: #f8fafc;
}

.toggle-browser-btn {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  padding: 8px 10px;
  background: #f8fafc;
  border: none;
  cursor: pointer;
  font-size: 12px;
  font-weight: 600;
  color: #475569;
  transition: background 0.15s ease;
}

.toggle-browser-btn:hover {
  background: #f1f5f9;
}

.toggle-btn-left {
  display: flex;
  align-items: center;
  gap: 6px;
}

.group-browser-panel {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px;
  background: #ffffff;
  border-top: 1px solid #e2e8f0;
}

.group-tabs-row {
  display: flex;
  gap: 6px;
  overflow-x: auto;
  padding-bottom: 4px;
}

.group-tabs-row::-webkit-scrollbar {
  height: 4px;
}

.group-tabs-row::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-radius: 4px;
}

.group-tab {
  white-space: nowrap;
  font-size: 11.5px;
  font-weight: 500;
  padding: 4px 10px;
  background: #f1f5f9;
  border: 1px solid transparent;
  border-radius: 20px;
  color: #475569;
  cursor: pointer;
  transition: all 0.15s ease;
}

.group-tab:hover {
  background: #e2e8f0;
  color: #0f172a;
}

.group-tab.active {
  background: #065f46;
  color: #ffffff;
  border-color: #065f46;
}

.group-tags-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-height: 160px;
  overflow-y: auto;
  padding: 2px;
}

.group-tags-grid::-webkit-scrollbar {
  width: 4px;
}

.group-tags-grid::-webkit-scrollbar-thumb {
  background: #cbd5e1;
  border-radius: 4px;
}

.browse-chip {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  font-weight: 500;
  padding: 3px 8px;
  background: #ffffff;
  border: 1px solid #cbd5e1;
  border-radius: 6px;
  color: #334155;
  cursor: pointer;
  transition: all 0.15s ease;
}

.browse-chip:hover {
  border-color: #10b981;
  color: #065f46;
}

.browse-chip.selected {
  background: #ecfdf5;
  border-color: #10b981;
  color: #065f46;
  font-weight: 600;
}
</style>
