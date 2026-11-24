<script setup lang="ts">
import { computed } from 'vue';
import { useCountUp } from '../../composables/useMotion';

const props = defineProps<{
  title: string;
  value: string | number;
  sub?: string;
  delta?: string;
  deltaType?: 'ok' | 'neutral' | 'bad';
  loading?: boolean;
}>();

const numericTarget = computed(() => {
  if (typeof props.value === 'number') return props.value;
  const parsed = Number(props.value);
  return isNaN(parsed) ? null : parsed;
});

const animatedNumber = useCountUp(computed(() => numericTarget.value ?? 0));

const displayValue = computed(() => {
  if (numericTarget.value !== null) return animatedNumber.value;
  return props.value;
});
</script>

<template>
  <div class="card stat editorial-card-lift">
    <div v-if="loading" class="stat-skeleton">
      <div class="skeleton-box skeleton-title" />
      <div class="skeleton-box skeleton-val" />
      <div v-if="sub || delta" class="skeleton-box skeleton-sub" />
    </div>
    <template v-else>
      <small class="stat-title">{{ title }}</small>
      <b class="stat-value tabular-numbers">{{ displayValue }}</b>
      <span
        v-if="delta"
        class="delta"
        :class="{
          n: deltaType === 'neutral',
          b: deltaType === 'bad',
        }"
      >
        {{ delta }}
      </span>
      <div v-if="sub" class="stat-sub">{{ sub }}</div>
    </template>
  </div>
</template>

<style scoped>
.stat {
  padding: 16px;
  display: flex;
  flex-direction: column;
  min-height: 104px;
  justify-content: center;
}

.stat-skeleton {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.skeleton-title {
  width: 50%;
  height: 14px;
}

.skeleton-val {
  width: 65%;
  height: 28px;
}

.skeleton-sub {
  width: 40%;
  height: 12px;
}

.stat-title {
  color: var(--mut);
  font-size: 13px;
  font-weight: 500;
}

.stat-value {
  display: block;
  font-size: 28px;
  line-height: 1.2;
  margin: 6px 0 4px;
  color: var(--ink);
  font-variant-numeric: tabular-nums;
}

.stat-sub {
  color: var(--mut);
  font-size: 12.5px;
  margin-top: 2px;
}

.delta {
  font-size: 12px;
  font-weight: 600;
  color: var(--ok);
  margin-bottom: 2px;
}

.delta.n {
  color: var(--mut);
  font-weight: 400;
}

.delta.b {
  color: var(--bad);
}
</style>
