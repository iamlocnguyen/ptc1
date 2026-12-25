<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import type { AlgorithmConfig } from '../../types';
import { getErrorMessage } from '../../types/errors';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import { Save, RotateCcw } from 'lucide-vue-next';

const { showToast } = useToast();

const loading = ref(false);
const saving = ref(false);
const resetting = ref(false);
const showResetConfirm = ref(false);

type WeightKey = 'time' | 'nutrition' | 'distance' | 'personal' | 'weather';

const WEIGHT_AXES: { key: WeightKey; label: string; hint: string; color: string }[] = [
  { key: 'time', label: 'Đúng bữa', hint: 'Phù hợp khung giờ sáng/trưa/xế/tối', color: '#2563eb' },
  { key: 'nutrition', label: 'Dinh dưỡng', hint: 'Khớp mức calo theo thể trạng', color: '#16a34a' },
  { key: 'distance', label: 'Khoảng cách', hint: 'Ưu tiên quán gần vị trí hiện tại', color: '#f59e0b' },
  { key: 'personal', label: 'Gu cá nhân', hint: 'Món đã thích & nhóm hay xem', color: '#9333ea' },
  { key: 'weather', label: 'Thời tiết & Ngữ cảnh', hint: 'Hợp 15 nhãn & luật thời tiết', color: '#0891b2' },
];

const form = ref({
  weights_personalized: { time: 0.25, nutrition: 0.25, distance: 0.20, personal: 0.20, weather: 0.10 },
  weights_cold_start: { time: 0.30, nutrition: 0.25, distance: 0.30, personal: 0.00, weather: 0.15 },
  weather_blend_category_pct: 0.65,
  budget_ceilings: { budget: 40000, moderate: 80000, premium: 300000 },
  bonuses: {
    best_seller: 4.5,
    attp: 5.0,
    sponsor: 3.0,
    high_rating: 4.0,
    low_rating_penalty: 5.0,
    season_exact: 4.5,
    season_all_year: 1.5,
    season_category_fallback: 2.0,
  },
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

const isBudgetOrderValid = computed(() => {
  const b = form.value.budget_ceilings;
  return b.budget > 0 && b.budget < b.moderate && b.moderate < b.premium;
});

const isValidConfig = computed(() => {
  return (
    Math.abs(personalizedSum.value - 1.0) <= 0.005 &&
    Math.abs(coldStartSum.value - 1.0) <= 0.005 &&
    isBudgetOrderValid.value
  );
});

function getPct(group: 'weights_personalized' | 'weights_cold_start', key: WeightKey): number {
  return Math.round((form.value[group][key] || 0) * 100);
}

function setPct(group: 'weights_personalized' | 'weights_cold_start', key: WeightKey, raw: string | number) {
  const num = Number(raw);
  const clamped = Number.isFinite(num) ? Math.min(100, Math.max(0, num)) : 0;
  form.value[group][key] = Number((clamped / 100).toFixed(4));
}

function formatVnd(val: number): string {
  return (val || 0).toLocaleString('vi-VN') + 'đ';
}

function applyResponse(res: AlgorithmConfig) {
  form.value = {
    weights_personalized: { ...res.weights_personalized },
    weights_cold_start: { ...res.weights_cold_start },
    weather_blend_category_pct: res.weather_blend_category_pct,
    budget_ceilings: { ...res.budget_ceilings },
    bonuses: {
      ...res.bonuses,
      season_exact: res.bonuses.season_exact ?? 4.5,
      season_all_year: res.bonuses.season_all_year ?? 1.5,
      season_category_fallback: res.bonuses.season_category_fallback ?? 2.0,
    },
  };
  lastUpdatedAt.value = res.updated_at || null;
}

async function fetchConfig() {
  loading.value = true;
  try {
    applyResponse(await api.getAlgorithmConfig());
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể tải cấu hình thuật toán'));
  } finally {
    loading.value = false;
  }
}

async function handleSave() {
  if (!isValidConfig.value) {
    showToast('Kiểm tra lại tổng trọng số (phải = 100%) và thứ tự trần ngân sách');
    return;
  }
  saving.value = true;
  try {
    applyResponse(await api.updateAlgorithmConfig(form.value));
    showToast('Đã lưu cấu hình trọng số & ngưỡng gợi ý');
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Lưu cấu hình thất bại'));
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
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Khôi phục mặc định thất bại'));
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
          <h3 class="algo-title">Trọng số gợi ý &amp; Ngưỡng ngân sách</h3>
          <p class="algo-subtitle">
            Điều chỉnh mức độ ưu tiên của từng yếu tố khi hệ thống chấm điểm quán ăn &amp; món ăn.
            <span v-if="lastUpdatedAt"> · Cập nhật lần cuối: {{ new Date(lastUpdatedAt).toLocaleString('vi-VN') }}</span>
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
            <span>{{ saving ? 'Đang lưu...' : 'Lưu cấu hình' }}</span>
          </button>
        </div>
      </div>
    </div>

    <div v-if="loading" class="card pad" style="text-align: center; color: var(--mut);">
      Đang tải cấu hình thuật toán...
    </div>

    <div v-else class="cfg-grid">
      <!-- CARD 1: TRỌNG SỐ NGƯỜI DÙNG CÓ TÀI KHOẢN -->
      <div class="card pad">
        <div class="block-head">
          <div>
            <h4>1. Trọng số Người dùng có tài khoản</h4>
            <p class="block-desc">Áp dụng cho tài khoản đã có lịch sử ăn uống &amp; sở thích.</p>
          </div>
          <span class="sum-badge" :class="Math.abs(personalizedSum - 1) <= 0.005 ? 'ok' : 'bad'">
            Tổng: {{ Math.round(personalizedSum * 100) }}%
          </span>
        </div>

        <div class="stacked-bar" aria-hidden="true">
          <span
            v-for="ax in WEIGHT_AXES"
            :key="ax.key"
            class="stacked-seg"
            :style="{ width: `${getPct('weights_personalized', ax.key)}%`, background: ax.color }"
            :title="`${ax.label}: ${getPct('weights_personalized', ax.key)}%`"
          />
        </div>

        <p v-if="Math.abs(personalizedSum - 1) > 0.005" class="block-error">
          Tổng hiện tại là {{ Math.round(personalizedSum * 100) }}% — hãy điều chỉnh về đúng 100% để lưu.
        </p>

        <div class="param-list">
          <div v-for="ax in WEIGHT_AXES" :key="ax.key" class="param-row">
            <div class="param-info">
              <div class="param-title-row">
                <i class="axis-dot" :style="{ background: ax.color }" />
                <b>{{ ax.label }}</b>
              </div>
              <small>{{ ax.hint }}</small>
            </div>
            <div class="param-control">
              <input
                type="range"
                min="0"
                max="100"
                step="5"
                class="mini-slider"
                :value="getPct('weights_personalized', ax.key)"
                @input="setPct('weights_personalized', ax.key, ($event.target as HTMLInputElement).value)"
              />
              <div class="unit-input">
                <input
                  type="number"
                  min="0"
                  max="100"
                  step="5"
                  :value="getPct('weights_personalized', ax.key)"
                  @input="setPct('weights_personalized', ax.key, ($event.target as HTMLInputElement).value)"
                />
                <span>%</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- CARD 2: TRỌNG SỐ KHÁCH VÃNG LAI -->
      <div class="card pad">
        <div class="block-head">
          <div>
            <h4>2. Trọng số Khách vãng lai</h4>
            <p class="block-desc">Áp dụng cho khách chưa đăng nhập hoặc chưa có dữ liệu gu cá nhân.</p>
          </div>
          <span class="sum-badge" :class="Math.abs(coldStartSum - 1) <= 0.005 ? 'ok' : 'bad'">
            Tổng: {{ Math.round(coldStartSum * 100) }}%
          </span>
        </div>

        <div class="stacked-bar" aria-hidden="true">
          <span
            v-for="ax in WEIGHT_AXES"
            :key="ax.key"
            class="stacked-seg"
            :style="{ width: `${getPct('weights_cold_start', ax.key)}%`, background: ax.color }"
            :title="`${ax.label}: ${getPct('weights_cold_start', ax.key)}%`"
          />
        </div>

        <p v-if="Math.abs(coldStartSum - 1) > 0.005" class="block-error">
          Tổng hiện tại là {{ Math.round(coldStartSum * 100) }}% — hãy điều chỉnh về đúng 100% để lưu.
        </p>

        <div class="param-list">
          <div v-for="ax in WEIGHT_AXES" :key="ax.key" class="param-row">
            <div class="param-info">
              <div class="param-title-row">
                <i class="axis-dot" :style="{ background: ax.color }" />
                <b>{{ ax.label }}</b>
              </div>
              <small>{{ ax.hint }}</small>
            </div>
            <div class="param-control">
              <input
                type="range"
                min="0"
                max="100"
                step="5"
                class="mini-slider"
                :value="getPct('weights_cold_start', ax.key)"
                @input="setPct('weights_cold_start', ax.key, ($event.target as HTMLInputElement).value)"
              />
              <div class="unit-input">
                <input
                  type="number"
                  min="0"
                  max="100"
                  step="5"
                  :value="getPct('weights_cold_start', ax.key)"
                  @input="setPct('weights_cold_start', ax.key, ($event.target as HTMLInputElement).value)"
                />
                <span>%</span>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- CARD 3: PHA TRỘN THỜI TIẾT & TRẦN NGÂN SÁCH -->
      <div class="card pad">
        <div class="block-head">
          <div>
            <h4>3. Pha trộn Thời tiết &amp; Trần ngân sách</h4>
            <p class="block-desc">Cân bằng giữa 15 Nhãn thời tiết với Luật ngữ cảnh và mức giá từng gói.</p>
          </div>
        </div>

        <div class="blend-box">
          <div class="blend-labels">
            <span>15 Nhãn thời tiết: <b>{{ Math.round(form.weather_blend_category_pct * 100) }}%</b></span>
            <span>Luật ngữ cảnh: <b>{{ Math.round((1 - form.weather_blend_category_pct) * 100) }}%</b></span>
          </div>
          <input
            v-model.number="form.weather_blend_category_pct"
            type="range"
            min="0"
            max="1"
            step="0.05"
            class="full-slider"
          />
          <small class="slider-hint">Kéo sang phải để ưu tiên 15 Nhãn; sang trái để ưu tiên Luật ngữ cảnh.</small>
        </div>

        <p v-if="!isBudgetOrderValid" class="block-error">
          Ngưỡng giá phải tăng dần: Tiết kiệm &lt; Vừa phải &lt; Cao cấp.
        </p>

        <div class="param-list">
          <div class="param-row">
            <div class="param-info">
              <b>Gói Tiết kiệm</b>
              <small>Ngưỡng tối đa: {{ formatVnd(form.budget_ceilings.budget) }}</small>
            </div>
            <div class="unit-input wide">
              <input v-model.number="form.budget_ceilings.budget" type="number" step="5000" min="1000" />
              <span>đ</span>
            </div>
          </div>
          <div class="param-row">
            <div class="param-info">
              <b>Gói Vừa phải</b>
              <small>Ngưỡng tối đa: {{ formatVnd(form.budget_ceilings.moderate) }}</small>
            </div>
            <div class="unit-input wide">
              <input v-model.number="form.budget_ceilings.moderate" type="number" step="5000" min="1000" />
              <span>đ</span>
            </div>
          </div>
          <div class="param-row">
            <div class="param-info">
              <b>Gói Cao cấp</b>
              <small>Ngưỡng tối đa: {{ formatVnd(form.budget_ceilings.premium) }}</small>
            </div>
            <div class="unit-input wide">
              <input v-model.number="form.budget_ceilings.premium" type="number" step="10000" min="1000" />
              <span>đ</span>
            </div>
          </div>
        </div>
      </div>

      <!-- CARD 4: ĐIỂM THƯỞNG CHẤT LƯỢNG & VẬN HÀNH -->
      <div class="card pad">
        <div class="block-head">
          <div>
            <h4>4. Điểm thưởng chất lượng &amp; vận hành</h4>
            <p class="block-desc">Điểm cộng/trừ vào tổng điểm quán (thang 0–100) theo độ uy tín.</p>
          </div>
        </div>

        <div class="param-list">
          <div class="param-row">
            <div class="param-info">
              <b>Món bán chạy (Best-seller)</b>
              <small>Cộng thưởng cho món nổi bật của quán</small>
            </div>
            <div class="unit-input med">
              <input v-model.number="form.bonuses.best_seller" type="number" step="0.5" min="0" max="20" />
              <span>+đ</span>
            </div>
          </div>
          <div class="param-row">
            <div class="param-info">
              <b>Chứng nhận ATTP</b>
              <small>Ưu tiên quán có giấy phép an toàn thực phẩm</small>
            </div>
            <div class="unit-input med">
              <input v-model.number="form.bonuses.attp" type="number" step="0.5" min="0" max="20" />
              <span>+đ</span>
            </div>
          </div>
          <div class="param-row">
            <div class="param-info">
              <b>Quán tài trợ</b>
              <small>Điểm cộng ưu tiên hiển thị cho đối tác</small>
            </div>
            <div class="unit-input med">
              <input v-model.number="form.bonuses.sponsor" type="number" step="0.5" min="0" max="20" />
              <span>+đ</span>
            </div>
          </div>
          <div class="param-row">
            <div class="param-info">
              <b>Đánh giá cao (≥ 4.5★)</b>
              <small>Thưởng thêm cho quán được thực khách khen</small>
            </div>
            <div class="unit-input med">
              <input v-model.number="form.bonuses.high_rating" type="number" step="0.5" min="0" max="20" />
              <span>+đ</span>
            </div>
          </div>
          <div class="param-row">
            <div class="param-info">
              <b>Nguyên liệu chính đúng mùa</b>
              <small>Thưởng khi nguyên liệu chính của món đúng mùa hiện tại</small>
            </div>
            <div class="unit-input med">
              <input v-model.number="form.bonuses.season_exact" type="number" step="0.5" min="0" max="20" />
              <span>+đ</span>
            </div>
          </div>
          <div class="param-row">
            <div class="param-info">
              <b>Nguyên liệu chính quanh năm</b>
              <small>Thưởng nhẹ khi nguyên liệu chính có mùa Quanh năm</small>
            </div>
            <div class="unit-input med">
              <input v-model.number="form.bonuses.season_all_year" type="number" step="0.5" min="0" max="20" />
              <span>+đ</span>
            </div>
          </div>
          <div class="param-row">
            <div class="param-info">
              <b>Fallback danh mục hợp mùa</b>
              <small>Thưởng khi món chưa gắn mùa nguyên liệu nhưng danh mục hợp mùa</small>
            </div>
            <div class="unit-input med">
              <input v-model.number="form.bonuses.season_category_fallback" type="number" step="0.5" min="0" max="20" />
              <span>+đ</span>
            </div>
          </div>
          <div class="param-row">
            <div class="param-info">
              <b style="color: var(--bad);">Điểm trừ đánh giá thấp (&lt; 3.0★)</b>
              <small>Kéo giảm thứ hạng quán bị đánh giá kém</small>
            </div>
            <div class="unit-input med danger">
              <input v-model.number="form.bonuses.low_rating_penalty" type="number" step="0.5" min="0" max="20" />
              <span>-đ</span>
            </div>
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
  position: sticky;
  top: 102px;
  z-index: 20;
  padding: 11px 16px;
  background: var(--card);
  box-shadow: 0 4px 14px rgba(15, 23, 42, 0.06);
}

@media (max-width: 860px) {
  .algo-header-card {
    top: 0;
  }
}

.algo-header-top {
  display: flex;
  flex-wrap: wrap;
  justify-content: space-between;
  align-items: center;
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
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

@media (max-width: 960px) {
  .cfg-grid {
    grid-template-columns: 1fr;
  }
}

.block-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 12px;
  margin-bottom: 12px;
}

.block-head h4 {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
  color: var(--ink);
}

.block-desc {
  margin: 3px 0 0;
  font-size: 12.5px;
  color: var(--mut);
  line-height: 1.4;
}

.sum-badge {
  font-size: 12px;
  font-weight: 700;
  padding: 4px 10px;
  border-radius: 999px;
  white-space: nowrap;
  flex: none;
}

.sum-badge.ok {
  background: var(--ok-s);
  color: var(--ok);
}

.sum-badge.bad {
  background: var(--bad-s);
  color: var(--bad);
}

.stacked-bar {
  display: flex;
  height: 8px;
  border-radius: 999px;
  overflow: hidden;
  background: var(--bg);
  margin-bottom: 12px;
  gap: 1px;
}

.stacked-seg {
  height: 100%;
  transition: width 0.2s ease;
}

.block-error {
  margin: 0 0 10px;
  padding: 7px 10px;
  border-radius: 8px;
  background: var(--bad-s);
  color: var(--bad);
  font-size: 12px;
  font-weight: 500;
}

.param-list {
  display: flex;
  flex-direction: column;
  divide-y: 1px solid var(--line);
}

.param-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 9px 0;
  border-top: 1px solid var(--line);
}

.param-row:first-child {
  border-top: none;
  padding-top: 2px;
}

.param-row:last-child {
  padding-bottom: 2px;
}

.param-info {
  min-width: 0;
  flex: 1;
}

.param-title-row {
  display: flex;
  align-items: center;
  gap: 7px;
}

.axis-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  flex: none;
}

.param-info b {
  display: block;
  font-size: 13px;
  font-weight: 600;
  color: var(--ink);
}

.param-info small {
  display: block;
  font-size: 11.5px;
  color: var(--mut);
  margin-top: 1px;
}

.param-control {
  display: flex;
  align-items: center;
  gap: 10px;
  flex: none;
}

.mini-slider {
  width: 88px;
  accent-color: var(--pri);
  cursor: pointer;
}

.unit-input {
  display: inline-flex;
  align-items: center;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: var(--card);
  overflow: hidden;
  width: 76px;
}

.unit-input.med {
  width: 88px;
}

.unit-input.wide {
  width: 118px;
}

.unit-input:focus-within {
  border-color: var(--pri);
}

.unit-input input {
  width: 100%;
  border: none;
  outline: none;
  padding: 6px 6px 6px 8px;
  font-size: 13px;
  font-weight: 600;
  text-align: right;
  color: var(--ink);
  background: transparent;
  font-variant-numeric: tabular-nums;
}

.unit-input span {
  padding: 0 8px 0 4px;
  font-size: 12px;
  font-weight: 600;
  color: var(--mut);
  user-select: none;
}

.unit-input.danger span {
  color: var(--bad);
}

.blend-box {
  background: var(--bg);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 10px 12px;
  margin-bottom: 12px;
}

.blend-labels {
  display: flex;
  justify-content: space-between;
  font-size: 12.5px;
  color: var(--ink);
  margin-bottom: 6px;
}

.full-slider {
  width: 100%;
  accent-color: var(--pri);
  cursor: pointer;
}

.slider-hint {
  display: block;
  margin-top: 4px;
  font-size: 11.5px;
  color: var(--mut);
}
</style>
