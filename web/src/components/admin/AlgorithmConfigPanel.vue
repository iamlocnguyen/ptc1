<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import type { AlgorithmConfig } from '../../types';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import { Save, RotateCcw } from 'lucide-vue-next';

const { showToast } = useToast();

const loading = ref(false);
const saving = ref(false);
const resetting = ref(false);
const showResetConfirm = ref(false);

const form = ref({
  weights_personalized: { time: 0.25, nutrition: 0.25, distance: 0.20, personal: 0.20, weather: 0.10 },
  weights_cold_start: { time: 0.30, nutrition: 0.25, distance: 0.30, personal: 0.00, weather: 0.15 },
  weather_blend_category_pct: 0.65,
  budget_ceilings: { budget: 40000, moderate: 80000, premium: 300000 },
  bonuses: { best_seller: 4.5, attp: 5.0, sponsor: 3.0, high_rating: 4.0, low_rating_penalty: 5.0 },
});
const lastUpdatedAt = ref<string | null>(null);

const personalizedSum = computed(() => {
  const w = form.value.weights_personalized;
  return Number((w.time + w.nutrition + w.distance + w.personal + w.weather).toFixed(4));
});

const coldStartSum = computed(() => {
  const w = form.value.weights_cold_start;
  return Number((w.time + w.nutrition + w.distance + w.personal + w.weather).toFixed(4));
});

const isValidConfig = computed(() => {
  const b = form.value.budget_ceilings;
  return (
    Math.abs(personalizedSum.value - 1.0) <= 0.005 &&
    Math.abs(coldStartSum.value - 1.0) <= 0.005 &&
    b.budget > 0 &&
    b.budget < b.moderate &&
    b.moderate < b.premium
  );
});

function applyResponse(res: AlgorithmConfig) {
  form.value = {
    weights_personalized: { ...res.weights_personalized },
    weights_cold_start: { ...res.weights_cold_start },
    weather_blend_category_pct: res.weather_blend_category_pct,
    budget_ceilings: { ...res.budget_ceilings },
    bonuses: { ...res.bonuses },
  };
  lastUpdatedAt.value = res.updated_at || null;
}

async function fetchConfig() {
  loading.value = true;
  try {
    applyResponse(await api.getAlgorithmConfig());
  } catch (err: any) {
    showToast(err?.message || 'Không thể tải cấu hình thuật toán');
  } finally {
    loading.value = false;
  }
}

async function handleSave() {
  if (!isValidConfig.value) {
    showToast('Kiểm tra lại tổng trọng số (phải = 1.00) và thứ tự trần ngân sách');
    return;
  }
  saving.value = true;
  try {
    applyResponse(await api.updateAlgorithmConfig(form.value));
    showToast('Đã lưu cấu hình trọng số & ngưỡng CARS');
  } catch (err: any) {
    showToast(err?.message || 'Lưu cấu hình thất bại');
  } finally {
    saving.value = false;
  }
}

async function handleReset() {
  resetting.value = true;
  try {
    applyResponse(await api.resetAlgorithmConfig());
    showResetConfirm.value = false;
    showToast('Đã khôi phục cấu hình mặc định');
  } catch (err: any) {
    showToast(err?.message || 'Khôi phục mặc định thất bại');
  } finally {
    resetting.value = false;
  }
}

onMounted(fetchConfig);
</script>

<template>
  <div class="algo-panel">
    <div class="card algo-header-card">
      <div class="algo-header-top">
        <div>
          <h3 class="algo-title">Trọng số &amp; Ngưỡng thuật toán CARS</h3>
          <p class="algo-subtitle">
            Cân chỉnh trọng số gợi ý theo thời tiết, trần ngân sách và điểm thưởng vận hành.
            <span v-if="lastUpdatedAt"> · Cập nhật: {{ new Date(lastUpdatedAt).toLocaleString('vi-VN') }}</span>
          </p>
        </div>

        <div class="algo-actions">
          <button type="button" class="btn btn-secondary btn-sm" :disabled="resetting || saving" @click="showResetConfirm = true">
            <RotateCcw class="btn-icon" />
            <span>Khôi phục mặc định</span>
          </button>
          <button
            type="button"
            class="btn btn-primary btn-sm"
            :disabled="saving || !isValidConfig"
            @click="handleSave"
          >
            <Save class="btn-icon" />
            <span>{{ saving ? 'Đang lưu...' : 'Lưu trọng số' }}</span>
          </button>
        </div>
      </div>
    </div>

    <div v-if="loading" class="card pad" style="text-align: center; color: var(--mut);">
      Đang tải cấu hình thuật toán...
    </div>

    <div v-else class="cfg-grid">
      <div class="card pad">
        <div class="block-head">
          <h4>1. Trọng số Cá nhân hóa</h4>
          <span class="sum-badge" :class="Math.abs(personalizedSum - 1) <= 0.005 ? 'ok' : 'bad'">
            Tổng: {{ (personalizedSum * 100).toFixed(0) }}%
          </span>
        </div>
        <div class="mini-grid">
          <div class="form-group">
            <label class="form-label">Đúng bữa (time)</label>
            <input v-model.number="form.weights_personalized.time" type="number" step="0.05" min="0" max="1" class="form-input" />
          </div>
          <div class="form-group">
            <label class="form-label">Dinh dưỡng (nutrition)</label>
            <input v-model.number="form.weights_personalized.nutrition" type="number" step="0.05" min="0" max="1" class="form-input" />
          </div>
          <div class="form-group">
            <label class="form-label">Khoảng cách (distance)</label>
            <input v-model.number="form.weights_personalized.distance" type="number" step="0.05" min="0" max="1" class="form-input" />
          </div>
          <div class="form-group">
            <label class="form-label">Gu cá nhân (personal)</label>
            <input v-model.number="form.weights_personalized.personal" type="number" step="0.05" min="0" max="1" class="form-input" />
          </div>
          <div class="form-group full-col">
            <label class="form-label">Thời tiết &amp; Ngữ cảnh (weather)</label>
            <input v-model.number="form.weights_personalized.weather" type="number" step="0.05" min="0" max="1" class="form-input" />
          </div>
        </div>
      </div>

      <div class="card pad">
        <div class="block-head">
          <h4>2. Trọng số Khách / Cold Start</h4>
          <span class="sum-badge" :class="Math.abs(coldStartSum - 1) <= 0.005 ? 'ok' : 'bad'">
            Tổng: {{ (coldStartSum * 100).toFixed(0) }}%
          </span>
        </div>
        <div class="mini-grid">
          <div class="form-group">
            <label class="form-label">Đúng bữa (time)</label>
            <input v-model.number="form.weights_cold_start.time" type="number" step="0.05" min="0" max="1" class="form-input" />
          </div>
          <div class="form-group">
            <label class="form-label">Dinh dưỡng (nutrition)</label>
            <input v-model.number="form.weights_cold_start.nutrition" type="number" step="0.05" min="0" max="1" class="form-input" />
          </div>
          <div class="form-group">
            <label class="form-label">Khoảng cách (distance)</label>
            <input v-model.number="form.weights_cold_start.distance" type="number" step="0.05" min="0" max="1" class="form-input" />
          </div>
          <div class="form-group">
            <label class="form-label">Gu cá nhân (personal)</label>
            <input v-model.number="form.weights_cold_start.personal" type="number" step="0.05" min="0" max="1" class="form-input" />
          </div>
          <div class="form-group full-col">
            <label class="form-label">Thời tiết &amp; Ngữ cảnh (weather)</label>
            <input v-model.number="form.weights_cold_start.weather" type="number" step="0.05" min="0" max="1" class="form-input" />
          </div>
        </div>
      </div>

      <div class="card pad">
        <div class="block-head">
          <h4>3. Pha trộn Thời tiết &amp; Trần ngân sách</h4>
        </div>
        <div class="form-group">
          <label class="form-label">
            Tỷ lệ Nhãn thời tiết vs Luật CARS:
            <b>{{ Math.round(form.weather_blend_category_pct * 100) }}%</b> Nhãn /
            <b>{{ Math.round((1 - form.weather_blend_category_pct) * 100) }}%</b> Luật
          </label>
          <input
            v-model.number="form.weather_blend_category_pct"
            type="range"
            min="0"
            max="1"
            step="0.05"
            style="width: 100%;"
          />
        </div>
        <div class="mini-grid">
          <div class="form-group">
            <label class="form-label">Tiết kiệm (VNĐ)</label>
            <input v-model.number="form.budget_ceilings.budget" type="number" step="5000" min="1000" class="form-input" />
          </div>
          <div class="form-group">
            <label class="form-label">Vừa phải (VNĐ)</label>
            <input v-model.number="form.budget_ceilings.moderate" type="number" step="5000" min="1000" class="form-input" />
          </div>
          <div class="form-group full-col">
            <label class="form-label">Cao cấp (VNĐ)</label>
            <input v-model.number="form.budget_ceilings.premium" type="number" step="10000" min="1000" class="form-input" />
          </div>
        </div>
      </div>

      <div class="card pad">
        <div class="block-head">
          <h4>4. Điểm thưởng chất lượng &amp; vận hành</h4>
        </div>
        <div class="mini-grid">
          <div class="form-group">
            <label class="form-label">Món bán chạy</label>
            <input v-model.number="form.bonuses.best_seller" type="number" step="0.5" min="0" max="20" class="form-input" />
          </div>
          <div class="form-group">
            <label class="form-label">Chứng nhận ATTP</label>
            <input v-model.number="form.bonuses.attp" type="number" step="0.5" min="0" max="20" class="form-input" />
          </div>
          <div class="form-group">
            <label class="form-label">Quán tài trợ</label>
            <input v-model.number="form.bonuses.sponsor" type="number" step="0.5" min="0" max="20" class="form-input" />
          </div>
          <div class="form-group">
            <label class="form-label">Đánh giá ≥ 4.5★</label>
            <input v-model.number="form.bonuses.high_rating" type="number" step="0.5" min="0" max="20" class="form-input" />
          </div>
          <div class="form-group full-col">
            <label class="form-label">Điểm trừ đánh giá thấp (&lt; 3.0★)</label>
            <input v-model.number="form.bonuses.low_rating_penalty" type="number" step="0.5" min="0" max="20" class="form-input" />
          </div>
        </div>
      </div>
    </div>

    <ConfirmDialog
      v-model="showResetConfirm"
      title="Khôi phục cấu hình mặc định"
      message="Đưa toàn bộ trọng số, trần ngân sách, điểm thưởng và từ điển về giá trị mặc định ban đầu?"
      confirm-text="Khôi phục"
      :loading="resetting"
      @confirm="handleReset"
    />
  </div>
</template>

<style scoped>
.algo-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.algo-header-card {
  padding: 16px 18px;
}

.algo-header-top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
}

.algo-title {
  margin: 0 0 3px;
  font-size: 16px;
  font-weight: 700;
  color: var(--ink);
}

.algo-subtitle {
  margin: 0;
  font-size: 13px;
  color: var(--mut);
}

.algo-actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.cfg-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
  gap: 14px;
}

.block-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.block-head h4 {
  margin: 0;
  font-size: 14.5px;
  font-weight: 700;
  color: var(--ink);
}

.sum-badge {
  font-size: 12px;
  font-weight: 600;
  padding: 2px 8px;
  border-radius: 999px;
}

.sum-badge.ok {
  background: var(--ok-s);
  color: var(--ok);
}

.sum-badge.bad {
  background: var(--bad-s);
  color: var(--bad);
}

.mini-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 12px;
}

.mini-grid .form-group {
  margin-bottom: 0;
}

.mini-grid .full-col {
  grid-column: 1 / -1;
}
</style>
