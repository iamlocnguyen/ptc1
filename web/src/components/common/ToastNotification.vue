<script setup lang="ts">
import { useToast } from '../../composables/useToast';

const { toastMessage, toastVisible } = useToast();
</script>

<template>
  <Transition name="toast-slide">
    <div v-if="toastVisible" id="toast" role="status" aria-live="polite">
      {{ toastMessage }}
    </div>
  </Transition>
</template>

<style scoped>
#toast {
  position: fixed;
  bottom: 24px;
  right: 24px;
  background: var(--ink);
  color: var(--card);
  padding: 11px 20px;
  border-radius: 8px;
  font-size: 13.5px;
  font-weight: 500;
  z-index: 9999;
  box-shadow: 0 10px 25px rgba(0, 0, 0, 0.18);
  border: 1px solid rgba(255, 255, 255, 0.08);
}
</style>
