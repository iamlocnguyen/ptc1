<script setup lang="ts">
import { BRAND_NAME } from '../../constants/app';
import { formatLocalDateTime, normalizeChartCount } from '../../utils/text';
import { computed, ref } from 'vue';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  ArcElement,
  Tooltip,
  Legend,
} from 'chart.js';
import { Bar, Doughnut } from 'vue-chartjs';
import type { SystemStats, BehaviorStatistics, Restaurant, AdminUser } from '../../types';
import PageHeader from '../common/PageHeader.vue';
import StatCard from '../common/StatCard.vue';
import StatusPill from '../common/StatusPill.vue';
import { RefreshCw, UtensilsCrossed, AlertTriangle, ArrowRight } from 'lucide-vue-next';

ChartJS.register(CategoryScale, LinearScale, BarElement, ArcElement, Tooltip, Legend);

const props = withDefaults(
  defineProps<{
    stats: SystemStats | null;
    behaviorStats?: BehaviorStatistics | null;
    restaurants: Restaurant[];
    users?: AdminUser[];
    reportCount?: number;
    flaggedReportCount?: number;
    loading: boolean;
  }>(),
  {
    behaviorStats: null,
    users: () => [],
    reportCount: 0,
    flaggedReportCount: 0,
  }
);

const emit = defineEmits<{
  (e: 'refresh'): void;
  (e: 'selectRestaurantMenu', restaurantId: number): void;
  (e: 'switchTab', tab: string): void;
}>();

// Sort restaurants by created_at descending (or id descending) to take the 5 newest
const newestRestaurants = computed(() => {
  return [...props.restaurants]
    .sort((a, b) => {
      const timeA = a.created_at ? new Date(a.created_at).getTime() : a.id;
      const timeB = b.created_at ? new Date(b.created_at).getTime() : b.id;
      return timeB - timeA;
    })
    .slice(0, 5);
});

const EDITORIAL_CHART_PALETTE = [
  '#111816',
  '#c88a2e',
  '#3f5b45',
  '#8c2f39',
  '#4b5563',
  '#b7afa3',
] as const;

const distributionMode = ref<'time_slot' | 'weather'>('time_slot');

const topRouteChartData = computed(() => {
  const items = props.behaviorStats?.top_route_restaurants ?? [];
  return {
    labels: items.map((r) =>
      r.restaurant_name.length > 22 ? r.restaurant_name.slice(0, 20) + '…' : r.restaurant_name
    ),
    datasets: [
      {
        label: 'Lượt bấm chỉ đường',
        data: items.map((r) => normalizeChartCount(r.count)),
        backgroundColor: '#111816',
        hoverBackgroundColor: '#1c2723',
        borderRadius: 6,
        maxBarThickness: 38,
      },
    ],
  };
});

const hasTopRouteData = computed(() => {
  const items = props.behaviorStats?.top_route_restaurants ?? [];
  return items.some((r) => normalizeChartCount(r.count) > 0);
});

const barChartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: { display: false },
  },
  scales: {
    x: {
      grid: { display: false },
      ticks: { color: '#4b5563' },
    },
    y: {
      beginAtZero: true,
      grid: { color: '#efece6' },
      ticks: { precision: 0, color: '#4b5563' },
    },
  },
};

const distributionChartData = computed(() => {
  const raw =
    distributionMode.value === 'time_slot'
      ? props.behaviorStats?.by_time_slot ?? []
      : props.behaviorStats?.by_weather ?? [];
  return {
    labels: raw.map((i) => i.label),
    datasets: [
      {
        data: raw.map((i) => normalizeChartCount(i.count)),
        backgroundColor: raw.map((_, idx) => EDITORIAL_CHART_PALETTE[idx % EDITORIAL_CHART_PALETTE.length]),
        borderWidth: 2,
        borderColor: '#ffffff',
        hoverOffset: 5,
      },
    ],
  };
});

const hasDistributionData = computed(() => {
  const raw =
    distributionMode.value === 'time_slot'
      ? props.behaviorStats?.by_time_slot ?? []
      : props.behaviorStats?.by_weather ?? [];
  return raw.some((i) => normalizeChartCount(i.count) > 0);
});

const doughnutChartOptions = {
  responsive: true,
  maintainAspectRatio: false,
  plugins: {
    legend: {
      position: 'bottom' as const,
      labels: { boxWidth: 12, padding: 12, color: '#4b5563' },
    },
  },
};

const formatCreatedAt = (dateStr?: string | null) =>
  formatLocalDateTime(dateStr, 'Mới thêm gần đây');

const formattedAverageRating = computed(() => {
  const num = Number(props.stats?.average_rating ?? 0);
  return (Number.isFinite(num) ? num : 0).toFixed(2);
});
</script>

<template>
  <div class="dashboard-overview">
    <PageHeader
      title="Tổng quan"
      :subtitle="'Thống kê hoạt động hệ thống ' + BRAND_NAME"
    >
      <template #actions>
        <button
          type="button"
          class="btn btn-secondary"
          aria-label="Làm mới dữ liệu tổng quan"
          :disabled="loading"
          @click="emit('refresh')"
        >
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading }" />
          <span>Làm mới</span>
        </button>
      </template>
    </PageHeader>

    <!-- 4 KPI Cards -->
    <div class="stats-grid">
      <div class="stat-link" role="button" tabindex="0" @click="emit('switchTab', 'restaurants')" @keyup.enter="emit('switchTab', 'restaurants')">
        <StatCard
          title="Tổng số quán ăn"
          :value="stats?.total_restaurants ?? 0"
          :sub="`${stats?.active_restaurants ?? 0} đang mở · ${stats?.inactive_restaurants ?? 0} tạm tắt`"
          :loading="loading"
        />
      </div>
      <div class="stat-link" role="button" tabindex="0" @click="emit('switchTab', 'accounts')" @keyup.enter="emit('switchTab', 'accounts')">
        <StatCard
          title="Tổng tài khoản người dùng"
          :value="stats?.total_users ?? 0"
          sub="Đăng ký từ Mobile App"
          :loading="loading"
        />
      </div>
      <div class="stat-link" role="button" tabindex="0" @click="emit('switchTab', 'restaurants')" @keyup.enter="emit('switchTab', 'restaurants')">
        <StatCard
          title="Tổng lượt tìm đường"
          :value="stats?.total_route_clicks ?? 0"
          sub="Lượt bấm chỉ đường"
          :loading="loading"
        />
      </div>
      <div class="stat-link" role="button" tabindex="0" @click="emit('switchTab', 'reviews')" @keyup.enter="emit('switchTab', 'reviews')">
        <StatCard
          title="Điểm đánh giá trung bình"
          :value="`${formattedAverageRating} ★`"
          :sub="`Từ ${stats?.total_reviews ?? 0} lượt đánh giá`"
          :loading="loading"
        />
      </div>
    </div>

    <!-- Việc cần làm -->
    <div v-if="reportCount > 0" class="quick-hub">
      <div class="card alert-banner" :class="{ urgent: flaggedReportCount > 0 }">
        <div class="alert-banner-left">
          <AlertTriangle class="alert-icon" />
          <div>
            <b>Có {{ reportCount }} báo cáo quán ăn đang chờ kiểm duyệt</b>
            <p v-if="flaggedReportCount > 0">
              Trong đó có {{ flaggedReportCount }} quán bị báo cáo nhiều lần (≥ 10 lượt), cần kiểm tra sớm.
            </p>
            <p v-else>
              Kiểm tra phản ánh từ người dùng để tạm ẩn hoặc cập nhật trạng thái quán.
            </p>
          </div>
        </div>
        <button type="button" class="btn btn-primary btn-sm" @click="emit('switchTab', 'reports')">
          <span>Kiểm duyệt ngay</span>
          <ArrowRight class="btn-icon" />
        </button>
      </div>
    </div>

    <!-- 2 Column Chart.js Grid -->
    <div class="grid2">
      <!-- Bar Chart: Top 5 quán được tìm đường nhiều nhất -->
      <div class="card pad editorial-card-lift">
        <h3>Top 5 quán ăn được tìm đường nhiều nhất</h3>
        <p>Xếp hạng theo số lượt bấm chỉ đường</p>
        <div v-if="hasTopRouteData" class="chartjs-box">
          <Bar :data="topRouteChartData" :options="barChartOptions" />
        </div>
        <div v-else class="empty-cats">
          <span>Chưa có dữ liệu lượt tìm đường.</span>
        </div>
      </div>

      <!-- Doughnut Chart: Phân bố tương tác theo thời tiết / buổi trong ngày -->
      <div class="card pad editorial-card-lift">
        <div class="chart-head-row">
          <div>
            <h3>Phân bố tương tác</h3>
            <p>{{ distributionMode === 'time_slot' ? 'Theo buổi trong ngày' : 'Theo điều kiện thời tiết' }}</p>
          </div>
          <div class="chart-toggle">
            <button
              type="button"
              class="btn btn-sm"
              :class="distributionMode === 'time_slot' ? 'btn-primary' : 'btn-secondary'"
              @click="distributionMode = 'time_slot'"
            >
              Buổi trong ngày
            </button>
            <button
              type="button"
              class="btn btn-sm"
              :class="distributionMode === 'weather' ? 'btn-primary' : 'btn-secondary'"
              @click="distributionMode = 'weather'"
            >
              Thời tiết
            </button>
          </div>
        </div>
        <Transition name="fade" mode="out-in">
          <div v-if="hasDistributionData" :key="distributionMode" class="chartjs-box">
            <Doughnut :data="distributionChartData" :options="doughnutChartOptions" />
          </div>
          <div v-else :key="'empty-' + distributionMode" class="empty-cats">
            <span>Chưa có dữ liệu tương tác.</span>
          </div>
        </Transition>
      </div>
    </div>

    <!-- Quán mới thêm (5 quán mới nhất theo created_at) -->
    <div class="card recent-card editorial-card-lift">
      <div class="pad recent-header">
        <h3>Quán mới thêm</h3>
        <p>5 cơ sở ẩm thực được khởi tạo gần nhất trong cơ sở dữ liệu</p>
      </div>

      <div class="wrap">
        <table>
          <thead>
            <tr>
              <th>Cơ sở</th>
              <th>Thời gian tạo</th>
              <th>Trạng thái</th>
              <th style="text-align: right;">Thao tác</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="r in newestRestaurants" :key="r.id">
              <td>
                <div class="ent">
                  <div class="sq">{{ r.name.charAt(0).toUpperCase() }}</div>
                  <div>
                    <b>{{ r.name }}</b>
                    <small>{{ r.phone || 'Chưa cập nhật SĐT' }}</small>
                  </div>
                </div>
              </td>
              <td class="text-mut">
                {{ formatCreatedAt(r.created_at) }}
              </td>
              <td>
                <StatusPill :active="r.is_active" />
              </td>
              <td style="text-align: right;">
                <button
                  type="button"
                  class="btn"
                  aria-label="Xem thực đơn của quán"
                  @click="emit('selectRestaurantMenu', r.id)"
                >
                  <UtensilsCrossed class="btn-icon" />
                  <span>Thực đơn</span>
                </button>
              </td>
            </tr>

            <tr v-if="newestRestaurants.length === 0">
              <td colspan="4" class="empty">
                Chưa có dữ liệu quán ăn. Vui lòng thêm quán mới tại tab Cơ sở quán ăn.
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </div>
</template>

<style scoped>
.dashboard-overview {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.btn-icon {
  width: 15px;
  height: 15px;
}

.spin-icon {
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: 14px;
}

.stat-link {
  cursor: pointer;
  border-radius: 12px;
  transition: transform 0.15s ease;
}

.stat-link:hover {
  transform: translateY(-1px);
}

.quick-hub {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.alert-banner {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  padding: 12px 16px;
  border-left: 4px solid #f59e0b;
  background: #fffbeb;
}

.alert-banner.urgent {
  border-left-color: #ef4444;
  background: #fef2f2;
}

.alert-banner-left {
  display: flex;
  align-items: flex-start;
  gap: 10px;
}

.alert-icon {
  width: 20px;
  height: 20px;
  color: #d97706;
  flex: none;
  margin-top: 2px;
}

.alert-banner.urgent .alert-icon {
  color: #dc2626;
}

.alert-banner-left b {
  display: block;
  font-size: 13.5px;
  color: var(--ink);
}

.alert-banner-left p {
  margin: 2px 0 0;
  font-size: 12.5px;
  color: var(--mut);
}

.quick-actions-card h3 {
  margin: 0;
  font-size: 15px;
  font-weight: 700;
}

.quick-actions-card .quick-actions-head p {
  margin: 2px 0 12px;
  font-size: 12.5px;
  color: var(--mut);
}

.quick-actions-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
  gap: 10px;
}

.quick-btn {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  text-align: left;
  padding: 10px 12px;
  border-radius: 10px;
  border: 1px solid var(--line);
  background: var(--bg);
  cursor: pointer;
  transition: border-color 0.15s ease, background-color 0.15s ease, transform 0.12s ease;
}

.quick-btn:hover {
  border-color: var(--pri);
  background: var(--card);
  transform: translateY(-1px);
}

.quick-btn-icon {
  width: 18px;
  height: 18px;
  color: var(--pri);
  flex: none;
  margin-top: 2px;
}

.quick-btn b {
  display: block;
  font-size: 13px;
  color: var(--ink);
}

.quick-btn small {
  display: block;
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--mut);
  line-height: 1.35;
}

.grid2 {
  display: grid;
  grid-template-columns: 3fr 2fr;
  gap: 14px;
}

.empty-cats {
  color: var(--mut);
  font-size: 13px;
  padding: 12px 0;
}

.recent-card {
  margin-top: 2px;
}

.recent-card table {
  min-width: 0;
  width: 100%;
}

.recent-header {
  padding-bottom: 8px;
}

.text-mut {
  color: var(--mut);
  font-size: 13px;
}

.chartjs-box {
  position: relative;
  height: 240px;
  margin-top: 12px;
}

.chart-head-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  flex-wrap: wrap;
}

.chart-toggle {
  display: flex;
  gap: 6px;
}

@media (max-width: 860px) {
  .grid2 {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 640px) {
  .recent-card thead {
    display: none;
  }
  .recent-card tbody,
  .recent-card tr,
  .recent-card td {
    display: block;
    width: 100%;
  }
  .recent-card tbody tr {
    padding: 12px 14px;
    border-bottom: 1px solid var(--line);
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .recent-card tbody tr:last-child {
    border-bottom: 0;
  }
  .recent-card tbody td {
    padding: 0;
    border-bottom: 0;
    text-align: left !important;
  }
  .recent-card tbody td.empty {
    padding: 20px 8px;
    text-align: center !important;
  }
}
</style>
