<script setup lang="ts">
defineProps<{
  title: string;
  subtitle?: string;
}>();
</script>

<template>
  <div class="hd">
    <div class="hd-top">
      <div>
        <h1>{{ title }}</h1>
        <p v-if="subtitle">{{ subtitle }}</p>
      </div>
      <div v-if="$slots.actions" class="hd-actions">
        <slot name="actions" />
      </div>
    </div>
    <div v-if="$slots.tabs" class="hd-tabs">
      <slot name="tabs" />
    </div>
  </div>
</template>

<style scoped>
.hd {
  position: sticky;
  top: -18px;
  z-index: 25;
  display: flex;
  flex-direction: column;
  gap: 10px;
  background: var(--bg);
  padding: 14px 0 12px;
  margin-top: -14px;
  margin-bottom: 14px;
  border-bottom: 1px solid var(--line);
}

.hd-top {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  justify-content: space-between;
  flex-wrap: wrap;
}

.hd-tabs {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}

@media (max-width: 860px) {
  .hd {
    top: 0;
    margin-top: 0;
  }
}

h1 {
  font-size: 22px;
  margin: 0;
  font-weight: 700;
  color: var(--ink);
  line-height: 1.3;
}

p {
  margin: 3px 0 0;
  color: var(--mut);
  font-size: 13.5px;
}

.hd-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
  align-items: center;
}
</style>
