<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, watch } from 'vue';
import { AlertTriangle, X } from 'lucide-vue-next';

const SIZE_MAX_WIDTH: Record<'sm' | 'md' | 'lg', string> = {
  sm: '420px',
  md: '520px',
  lg: '720px',
};

const props = withDefaults(
  defineProps<{
    modelValue: boolean;
    title?: string;
    subtitle?: string;
    size?: 'sm' | 'md' | 'lg';
    maxWidth?: string;
    closeOnBackdrop?: boolean;
    preventClose?: boolean;
    dirty?: boolean;
    discardTitle?: string;
    discardMessage?: string;
  }>(),
  {
    title: '',
    subtitle: '',
    size: 'md',
    maxWidth: undefined,
    closeOnBackdrop: true,
    preventClose: false,
    dirty: false,
    discardTitle: 'Hủy bỏ thay đổi?',
    discardMessage: 'Bạn đang có thay đổi chưa được lưu. Nếu hủy bây giờ, dữ liệu vừa chỉnh sửa sẽ bị mất.',
  }
);

const resolvedMaxWidth = computed(() => props.maxWidth || SIZE_MAX_WIDTH[props.size] || '520px');

const emit = defineEmits<{
  (e: 'update:modelValue', value: boolean): void;
  (e: 'close'): void;
}>();

const showDiscardConfirm = ref(false);

function forceClose() {
  showDiscardConfirm.value = false;
  emit('update:modelValue', false);
  emit('close');
}

function close() {
  if (props.preventClose) return;
  if (props.dirty) {
    showDiscardConfirm.value = true;
    return;
  }
  forceClose();
}

function handleBackdropClick() {
  if (props.preventClose) return;
  if (props.closeOnBackdrop) {
    close();
  }
}

function handleKeyDown(e: KeyboardEvent) {
  if (props.preventClose) return;
  if (e.key === 'Escape' && props.modelValue) {
    if (showDiscardConfirm.value) {
      showDiscardConfirm.value = false;
      return;
    }
    close();
  }
}

watch(
  () => props.modelValue,
  (val) => {
    if (val) {
      document.body.style.overflow = 'hidden';
    } else {
      showDiscardConfirm.value = false;
      document.body.style.overflow = '';
    }
  }
);

onMounted(() => {
  window.addEventListener('keydown', handleKeyDown);
});

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeyDown);
  document.body.style.overflow = '';
});
</script>

<template>
  <Teleport to="body">
    <Transition name="modal-fade">
      <div
        v-if="modelValue"
        class="modal-backdrop"
        role="dialog"
        aria-modal="true"
        @click.self="handleBackdropClick"
      >
        <div class="modal-sheet" :style="{ maxWidth: resolvedMaxWidth }">
          <div class="modal-sheet-header">
            <div class="header-titles">
              <slot name="title">
                <h3 class="modal-title">{{ title }}</h3>
                <p v-if="subtitle" class="modal-subtitle">{{ subtitle }}</p>
              </slot>
            </div>
            <button
              type="button"
              class="modal-close-btn interactive-press"
              :disabled="preventClose"
              aria-label="Đóng cửa sổ"
              @click="close"
            >
              <X class="modal-close-icon" />
            </button>
          </div>

          <div class="modal-sheet-body">
            <slot />
          </div>

          <div v-if="$slots.footer" class="modal-sheet-footer">
            <slot name="footer" :close="close" />
          </div>
        </div>
      </div>
    </Transition>

    <Transition name="modal-fade">
      <div
        v-if="modelValue && showDiscardConfirm"
        class="modal-backdrop discard-backdrop"
        role="alertdialog"
        aria-modal="true"
        @click.self="showDiscardConfirm = false"
      >
        <div class="modal-sheet" style="max-width: 420px;">
          <div class="modal-sheet-header">
            <div class="header-titles">
              <h3 class="modal-title">{{ discardTitle }}</h3>
            </div>
            <button
              type="button"
              class="modal-close-btn interactive-press"
              aria-label="Đóng xác nhận"
              @click="showDiscardConfirm = false"
            >
              <X class="modal-close-icon" />
            </button>
          </div>
          <div class="modal-sheet-body">
            <div class="discard-confirm-body">
              <div class="discard-confirm-icon">
                <AlertTriangle class="modal-close-icon" />
              </div>
              <p class="discard-confirm-message">{{ discardMessage }}</p>
            </div>
          </div>
          <div class="modal-sheet-footer">
            <button
              type="button"
              class="btn btn-secondary interactive-press"
              @click="showDiscardConfirm = false"
            >
              Tiếp tục sửa
            </button>
            <button
              type="button"
              class="btn btn-danger interactive-press"
              @click="forceClose"
            >
              Bỏ thay đổi
            </button>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
.modal-backdrop {
  position: fixed;
  inset: 0;
  background-color: rgba(14, 21, 20, 0.45);
  backdrop-filter: blur(2px);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 16px;
}

.modal-sheet {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 14px;
  width: 100%;
  max-height: 90vh;
  display: flex;
  flex-direction: column;
  box-shadow: 0 16px 36px rgba(20, 32, 30, 0.16);
  overflow: hidden;
}

.modal-sheet-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  padding: 16px 20px;
  border-bottom: 1px solid var(--line);
  background: var(--card);
  flex: none;
}

.header-titles {
  min-width: 0;
}

.modal-title {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.3;
}

.modal-subtitle {
  margin: 3px 0 0;
  font-size: 12.5px;
  color: var(--mut);
}

.modal-close-btn {
  background: none;
  border: 1px solid transparent;
  color: var(--mut);
  width: 32px;
  height: 32px;
  border-radius: 8px;
  display: grid;
  place-items: center;
  flex: none;
  padding: 0;
  transition: all 0.15s ease;
}

.modal-close-btn:hover:not(:disabled) {
  background: var(--bg);
  border-color: var(--line);
  color: var(--ink);
}

.modal-close-btn:disabled {
  opacity: 0.35;
  cursor: not-allowed;
}

.modal-close-icon {
  width: 18px;
  height: 18px;
}

.modal-sheet-body {
  padding: 20px;
  overflow-y: auto;
  flex: 1;
  min-height: 0;
}

.modal-sheet-footer {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  gap: 10px;
  padding: 14px 20px;
  border-top: 1px solid var(--line);
  background: var(--bg);
  flex: none;
}

/* Transitions */
.modal-fade-enter-active {
  transition: opacity var(--duration-normal, 220ms) var(--ease-out-cubic, cubic-bezier(0.33, 1, 0.68, 1));
}
.modal-fade-leave-active {
  transition: opacity var(--duration-fast, 150ms) var(--ease-out-cubic, cubic-bezier(0.33, 1, 0.68, 1));
}

.modal-fade-enter-active .modal-sheet {
  transition: transform var(--duration-normal, 220ms) var(--ease-spring, cubic-bezier(0.34, 1.4, 0.64, 1));
}
.modal-fade-leave-active .modal-sheet {
  transition: transform var(--duration-fast, 150ms) var(--ease-out-cubic, cubic-bezier(0.33, 1, 0.68, 1));
}

.modal-fade-enter-from,
.modal-fade-leave-to {
  opacity: 0;
}

.modal-fade-enter-from .modal-sheet {
  transform: scale(0.95) translateY(10px);
}
.modal-fade-leave-to .modal-sheet {
  transform: scale(0.97) translateY(4px);
}

.discard-backdrop {
  z-index: 1060;
}

.discard-confirm-body {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  padding: 4px 0;
}

.discard-confirm-icon {
  width: 36px;
  height: 36px;
  border-radius: 8px;
  background: var(--bad-s);
  color: var(--bad);
  display: grid;
  place-items: center;
  flex: none;
}

.discard-confirm-message {
  margin: 0;
  color: var(--ink);
  font-size: 14px;
  line-height: 1.5;
}
</style>
