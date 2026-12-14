<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import { getErrorMessage } from '../../types/errors';
import {
  AlertTriangle,
  CheckCircle,
  XCircle,
  RefreshCw,
  Store,
  Clock,
  Search,
  User as UserIcon,
  Trash2,
  MapPin,
} from 'lucide-vue-next';
import type { RestaurantReportGroup } from '../../types';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { formatLocalDateTime } from '../../utils/text';
import PageHeader from '../common/PageHeader.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import Chip from '../common/Chip.vue';

const emit = defineEmits<{
  (e: 'stats-updated'): void;
}>();

const { showToast } = useToast();

const loading = ref(false);
const filterMode = ref<'PENDING' | 'URGENT' | 'RESOLVED'>('PENDING');
const searchQuery = ref('');

const reportGroups = ref<RestaurantReportGroup[]>([]);
const totalReports = ref(0);
const totalFlagged = ref(0);

const selectedRestaurantId = ref<number | null>(null);
const resolvingId = ref<number | null>(null);
const deletingId = ref<number | null>(null);

// Phân trang danh sách lượt báo cáo ở cột phải (tránh sổ ra 1 tràng khi có nhiều lượt)
const detailPage = ref(1);
const detailPageSize = 5;

function selectRestaurantGroup(restaurantId: number) {
  selectedRestaurantId.value = restaurantId;
  detailPage.value = 1;
}

// ConfirmDialog state
const showConfirmDialog = ref(false);
const confirmTitle = ref('');
const confirmMessage = ref('');
const confirmText = ref('Xác nhận');
const confirmDanger = ref(true);
const confirmLoading = ref(false);
let pendingConfirmAction: (() => Promise<void>) | null = null;

function openConfirm(opts: {
  title: string;
  message: string;
  confirmText?: string;
  danger?: boolean;
  action: () => Promise<void>;
}) {
  confirmTitle.value = opts.title;
  confirmMessage.value = opts.message;
  confirmText.value = opts.confirmText || 'Xác nhận';
  confirmDanger.value = opts.danger ?? true;
  pendingConfirmAction = opts.action;
  showConfirmDialog.value = true;
}

async function executeConfirmedAction() {
  if (!pendingConfirmAction) return;
  confirmLoading.value = true;
  try {
    await pendingConfirmAction();
    showConfirmDialog.value = false;
  } finally {
    confirmLoading.value = false;
  }
}

const filteredGroups = computed(() => {
  const q = searchQuery.value.trim().toLowerCase();
  if (!q) return reportGroups.value;
  return reportGroups.value.filter((g) => {
    const noteText = g.reports.map((r) => r.note || '').join(' ');
    return `${g.restaurant_name} ${g.restaurant_address || ''} ${noteText}`
      .toLowerCase()
      .includes(q);
  });
});

const selectedGroup = computed<RestaurantReportGroup | null>(() => {
  if (filteredGroups.value.length === 0) return null;
  return (
    filteredGroups.value.find((g) => g.restaurant_id === selectedRestaurantId.value) ||
    filteredGroups.value[0]
  );
});

const detailTotalPages = computed(() => {
  const total = selectedGroup.value?.reports.length || 0;
  return Math.max(1, Math.ceil(total / detailPageSize));
});

const pagedDetailReports = computed(() => {
  const reports = selectedGroup.value?.reports || [];
  const safePage = Math.min(detailPage.value, detailTotalPages.value);
  const start = (safePage - 1) * detailPageSize;
  return reports.slice(start, start + detailPageSize);
});

const reportTypeBreakdown = computed(() => {
  const reports = selectedGroup.value?.reports || [];
  const counts: Record<string, number> = {};
  for (const r of reports) {
    const label = getReportTypeMeta(r.report_type).label;
    counts[label] = (counts[label] || 0) + 1;
  }
  return Object.entries(counts).map(([label, count]) => ({ label, count }));
});

async function loadReports() {
  loading.value = true;
  try {
    const statusParam = filterMode.value === 'RESOLVED' ? 'RESOLVED' : 'PENDING';
    const highlightedOnly = filterMode.value === 'URGENT';
    const res = await api.getRestaurantReports(statusParam, highlightedOnly, 0, 100);
    reportGroups.value = res.restaurants;
    totalReports.value = res.total_reports;
    totalFlagged.value = res.total_flagged_restaurants;
    if (res.restaurants.length > 0 && !res.restaurants.some((g) => g.restaurant_id === selectedRestaurantId.value)) {
      selectedRestaurantId.value = res.restaurants[0].restaurant_id;
    } else if (res.restaurants.length === 0) {
      selectedRestaurantId.value = null;
    }
    emit('stats-updated');
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể tải danh sách báo cáo'));
  } finally {
    loading.value = false;
  }
}

function handleResolve(groupId: number, action: 'APPROVE' | 'RESOLVE_KEEP' | 'REJECT') {
  let title = 'Bác bỏ báo cáo?';
  let confirmMsg = 'Bác bỏ toàn bộ báo cáo của quán này? Quán vẫn hoạt động bình thường.';
  let btnText = 'Bác bỏ';
  let danger = false;

  if (action === 'APPROVE') {
    title = 'Xác nhận & Ẩn quán?';
    confirmMsg = 'Xác nhận báo cáo và ẩn quán này khỏi toàn bộ ứng dụng người dùng?';
    btnText = 'Ẩn quán';
    danger = true;
  } else if (action === 'RESOLVE_KEEP') {
    title = 'Đánh dấu đã xử lý?';
    confirmMsg = 'Đánh dấu đã xử lý xong các báo cáo và vẫn giữ quán hiển thị?';
    btnText = 'Giữ quán';
    danger = false;
  }

  openConfirm({
    title,
    message: confirmMsg,
    confirmText: btnText,
    danger,
    action: async () => {
      resolvingId.value = groupId;
      try {
        const res = await api.resolveRestaurantReports(groupId, action);
        showToast(res.message);
        await loadReports();
      } catch (err: unknown) {
        showToast(getErrorMessage(err, 'Lỗi khi xử lý báo cáo'));
      } finally {
        resolvingId.value = null;
      }
    },
  });
}

function handleDeleteHistory(restaurantId?: number, restaurantName?: string) {
  const confirmMsg = restaurantId
    ? `Xóa toàn bộ lịch sử báo cáo của quán "${restaurantName || restaurantId}"?`
    : 'Xóa toàn bộ lịch sử báo cáo đã xử lý trong hệ thống?';

  openConfirm({
    title: 'Xóa lịch sử báo cáo',
    message: confirmMsg,
    confirmText: 'Xóa lịch sử',
    danger: true,
    action: async () => {
      deletingId.value = restaurantId ?? -1;
      try {
        const res = await api.deleteRestaurantReportHistory(restaurantId);
        showToast(res.message);
        await loadReports();
      } catch (err: unknown) {
        showToast(getErrorMessage(err, 'Lỗi khi xóa lịch sử báo cáo'));
      } finally {
        deletingId.value = null;
      }
    },
  });
}

const formatDate = (isoStr: string) => formatLocalDateTime(isoStr, '');

function formatRelativeTime(isoStr: string) {
  if (!isoStr) return '';
  const diffMs = Date.now() - new Date(isoStr).getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return 'Vừa xong';
  if (mins < 60) return `${mins} phút trước`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return `${hours} giờ trước`;
  const days = Math.floor(hours / 24);
  return `${days} ngày trước`;
}

const REPORT_TYPE_META: Record<string, { label: string; variant: 'ok' | 'warn' | 'bad' | 'default' }> = {
  CLOSED: { label: 'Đóng cửa', variant: 'default' },
  WRONG_INFO: { label: 'Sai thông tin', variant: 'warn' },
  FOOD_SAFETY: { label: 'Mất vệ sinh / ATTP', variant: 'bad' },
  PRICE_SCAM: { label: 'Chặt chém / Sai giá', variant: 'warn' },
  INAPPROPRIATE: { label: 'Không phù hợp / Quán ảo', variant: 'bad' },
  OTHER: { label: 'Sai phạm khác', variant: 'default' },
};

function getReportTypeMeta(reportType?: string) {
  const key = (reportType || 'CLOSED').toUpperCase();
  return REPORT_TYPE_META[key] || { label: key, variant: 'default' as const };
}

onMounted(() => {
  loadReports();
});
</script>

<template>
  <div class="reports-tab">
    <PageHeader
      title="Kiểm duyệt báo cáo"
      subtitle="Tiếp nhận và xử lý báo cáo quán ăn"
    >
      <template #actions>
        <button
          v-if="filterMode === 'RESOLVED' && reportGroups.length > 0"
          type="button"
          class="btn btn-secondary danger-btn"
          :disabled="deletingId !== null"
          @click="handleDeleteHistory()"
        >
          <Trash2 class="btn-icon" />
          <span>Xoá tất cả lịch sử</span>
        </button>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="loading"
          @click="loadReports"
        >
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading }" />
          <span>Làm mới</span>
        </button>
      </template>
    </PageHeader>

    <!-- Master-Detail 2 Column Split Layout (đồng bộ với các tab khác) -->
    <div class="split">
      <!-- Cột Trái: Danh sách quán bị báo cáo -->
      <aside class="card master-pane" aria-label="Danh sách quán bị báo cáo">
        <label class="srch master-srch" aria-label="Tìm quán bị báo cáo">
          <Search class="srch-icon" />
          <input
            v-model="searchQuery"
            type="text"
            placeholder="Tìm tên quán, địa chỉ, ghi chú..."
          />
        </label>

        <select
          v-model="filterMode"
          class="filter-select"
          aria-label="Lọc trạng thái báo cáo"
          @change="loadReports"
        >
          <option value="PENDING">Chờ kiểm duyệt ({{ totalReports }})</option>
          <option value="URGENT">Cần xử lý gấp ≥ 10 lượt ({{ totalFlagged }})</option>
          <option value="RESOLVED">Lịch sử đã xử lý</option>
        </select>

        <div class="master-list-scroll">
          <div v-if="loading" style="display: flex; flex-direction: column; gap: 10px; padding: 8px 4px;">
            <div v-for="n in 4" :key="n" style="display: flex; align-items: center; gap: 10px;">
              <span class="skeleton-box" style="width: 34px; height: 34px; border-radius: 8px; flex-shrink: 0;"></span>
              <div style="flex: 1; display: flex; flex-direction: column; gap: 6px;">
                <span class="skeleton-box" style="height: 12px; width: 70%;"></span>
                <span class="skeleton-box" style="height: 10px; width: 50%;"></span>
              </div>
            </div>
          </div>

          <template v-else>
            <button
              v-for="group in filteredGroups"
              :key="group.restaurant_id"
              type="button"
              class="li"
              :class="{ on: selectedGroup?.restaurant_id === group.restaurant_id }"
              @click="selectRestaurantGroup(group.restaurant_id)"
            >
              <div class="report-sq" :class="{ urgent: group.is_highlighted }">
                <AlertTriangle v-if="group.is_highlighted" class="sq-icon" />
                <Store v-else class="sq-icon" />
              </div>
              <div class="master-li-info">
                <div class="r-title-row">
                  <b>{{ group.restaurant_name }}</b>
                  <span class="count-pill" :class="{ urgent: group.is_highlighted }">
                    {{ group.pending_reports_count }} lượt
                  </span>
                </div>
                <small>
                  {{ getReportTypeMeta(group.reports[0]?.report_type).label }}
                  · {{ formatRelativeTime(group.latest_report_at) }}
                </small>
              </div>
            </button>

            <div v-if="filteredGroups.length === 0" class="master-empty">
              {{ filterMode === 'RESOLVED' ? 'Chưa có lịch sử báo cáo' : 'Không có báo cáo cần xử lý' }}
            </div>
          </template>
        </div>
      </aside>

      <!-- Cột Phải: Chi tiết quán & danh sách phản ánh -->
      <section class="card detail-pane">
        <Transition name="fade" mode="out-in">
        <div v-if="!selectedGroup" key="report-empty" class="empty-detail-guide">
          <CheckCircle class="guide-icon" />
          <h4>{{ filterMode === 'RESOLVED' ? 'Chưa có lịch sử báo cáo' : 'Không có báo cáo nào cần xử lý' }}</h4>
          <p>{{ filterMode === 'RESOLVED' ? 'Hệ thống chưa ghi nhận báo cáo đã xử lý.' : 'Chọn một quán ở cột bên trái để xem chi tiết và duyệt.' }}</p>
        </div>

        <div v-else :key="selectedGroup.restaurant_id" class="detail-container">
          <!-- Header quán đang chọn -->
          <div class="pad detail-header">
            <div class="header-top-row">
              <div class="detail-titles">
                <div class="title-badges">
                  <Chip :variant="selectedGroup.is_active ? 'ok' : 'bad'">
                    {{ selectedGroup.is_active ? 'Đang mở' : 'Tạm tắt' }}
                  </Chip>
                  <Chip v-if="selectedGroup.is_highlighted" variant="bad">
                    Cảnh báo ≥ 10 lượt
                  </Chip>
                </div>
                <h3>{{ selectedGroup.restaurant_name }}</h3>
                <p v-if="selectedGroup.restaurant_address" class="restaurant-addr">
                  <MapPin class="inline-icon" />
                  {{ selectedGroup.restaurant_address }}
                </p>
              </div>

              <!-- Thao tác duyệt -->
              <div class="report-actions">
                <template v-if="filterMode === 'RESOLVED'">
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm danger-btn"
                    :disabled="deletingId === selectedGroup.restaurant_id"
                    @click="handleDeleteHistory(selectedGroup.restaurant_id, selectedGroup.restaurant_name)"
                  >
                    <Trash2 class="btn-icon" />
                    <span>Xoá lịch sử</span>
                  </button>
                </template>
                <template v-else>
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm"
                    :disabled="resolvingId === selectedGroup.restaurant_id"
                    @click="handleResolve(selectedGroup.restaurant_id, 'REJECT')"
                  >
                    <XCircle class="btn-icon" />
                    <span>Bác bỏ</span>
                  </button>
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm"
                    :disabled="resolvingId === selectedGroup.restaurant_id"
                    @click="handleResolve(selectedGroup.restaurant_id, 'RESOLVE_KEEP')"
                  >
                    <CheckCircle class="btn-icon" />
                    <span>Giữ quán</span>
                  </button>
                  <button
                    type="button"
                    class="btn btn-danger btn-sm"
                    :disabled="resolvingId === selectedGroup.restaurant_id"
                    @click="handleResolve(selectedGroup.restaurant_id, 'APPROVE')"
                  >
                    <CheckCircle class="btn-icon" />
                    <span>Ẩn quán</span>
                  </button>
                </template>
              </div>
            </div>

            <div class="meta-row">
              <span class="meta-item">
                Tổng lượt phản ánh: <b>{{ selectedGroup.reports.length }}</b>
                <span v-if="reportTypeBreakdown.length > 0">
                  ({{ reportTypeBreakdown.map((b) => `${b.label}: ${b.count}`).join(' · ') }})
                </span>
              </span>
              <span class="meta-item">
                <Clock class="inline-icon" />
                Gần nhất: <b>{{ formatRelativeTime(selectedGroup.latest_report_at) }}</b>
              </span>
            </div>
          </div>

          <!-- Phân trang chi tiết (chỉ hiện khi > 1 trang) -->
          <div v-if="detailTotalPages > 1" class="reports-toolbar">
            <span style="font-size: 12.5px; color: var(--text-muted, #64748b);">
              Hiển thị {{ (detailPage - 1) * detailPageSize + 1 }}–{{ Math.min(detailPage * detailPageSize, selectedGroup.reports.length) }} / {{ selectedGroup.reports.length }} lượt
            </span>
            <div class="detail-pg">
              <button
                type="button"
                class="pg-btn"
                :disabled="detailPage <= 1"
                @click="detailPage--"
              >
                ‹
              </button>
              <span>{{ detailPage }} / {{ detailTotalPages }}</span>
              <button
                type="button"
                class="pg-btn"
                :disabled="detailPage >= detailTotalPages"
                @click="detailPage++"
              >
                ›
              </button>
            </div>
          </div>

          <!-- Danh sách chi tiết từng lượt phản ánh (5 lượt / trang) -->
          <div class="reports-list">
            <div
              v-for="(rp, idx) in pagedDetailReports"
              :key="rp.id"
              class="report-item"
            >
              <div class="report-item-top">
                <div class="report-item-meta">
                  <b>Lượt {{ (detailPage - 1) * detailPageSize + idx + 1 }}</b>
                  <Chip :variant="getReportTypeMeta(rp.report_type).variant">
                    {{ getReportTypeMeta(rp.report_type).label }}
                  </Chip>
                  <Chip
                    :variant="rp.status === 'APPROVED' ? 'ok' : rp.status === 'REJECTED' ? 'default' : 'warn'"
                  >
                    {{ rp.status === 'APPROVED' ? 'Đã duyệt' : rp.status === 'REJECTED' ? 'Đã bác bỏ' : 'Chờ duyệt' }}
                  </Chip>
                </div>
                <span class="report-date">{{ formatDate(rp.created_at) }}</span>
              </div>

              <div class="report-user">
                <UserIcon class="user-icon" />
                <strong>{{ rp.user_name || 'Khách vãng lai' }}</strong>
                <span v-if="rp.user_email" class="user-email">({{ rp.user_email }})</span>
              </div>

              <p class="report-note">
                {{ rp.note || `Báo cáo: ${getReportTypeMeta(rp.report_type).label}` }}
              </p>
            </div>
          </div>
        </div>
        </Transition>
      </section>
    </div>

    <ConfirmDialog
      v-model="showConfirmDialog"
      :title="confirmTitle"
      :message="confirmMessage"
      :confirm-text="confirmText"
      :danger="confirmDanger"
      :loading="confirmLoading"
      @confirm="executeConfirmedAction"
    />
  </div>
</template>

<style scoped>
.reports-tab {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.split {
  display: grid;
  grid-template-columns: 300px 1fr;
  gap: 16px;
  align-items: stretch;
  height: calc(100vh - 145px);
  min-height: 540px;
}

@media (max-width: 900px) {
  .split {
    grid-template-columns: 1fr;
    height: auto;
    min-height: 0;
  }
}

.master-pane {
  padding: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  height: 100%;
  min-height: 0;
}

.master-srch {
  width: 100%;
  flex: 0 0 auto;
  height: 38px;
}

.detail-pane {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
}

.li {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 10px;
  border-radius: 10px;
  border: 1px solid transparent;
  background: transparent;
  cursor: pointer;
  transition: background 0.15s ease, border-color 0.15s ease;
}

.li:hover {
  background: #f8fafc;
}

.li.on {
  background: #f1f5f9;
  border-color: #cbd5e1;
}

.reports-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 20px;
  border-bottom: 1px solid var(--border-color, #e2e8f0);
  flex-wrap: wrap;
}

.detail-pg {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 12.5px;
  color: var(--text-muted, #64748b);
}

.pg-btn {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  border: 1px solid var(--border-color, #e2e8f0);
  background: #fff;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 15px;
}

.pg-btn:disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.filter-select {
  width: 100%;
  flex: 0 0 auto;
  padding: 8px 10px;
  border-radius: 8px;
  border: 1px solid var(--border-color, #e2e8f0);
  background: var(--bg-surface, #fff);
  font-size: 13px;
  font-weight: 600;
  color: var(--text-primary, #0f172a);
  margin-bottom: 2px;
}

.master-list-scroll {
  display: flex;
  flex-direction: column;
  gap: 4px;
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

.master-empty {
  padding: 32px 16px;
  text-align: center;
  color: var(--text-muted, #64748b);
  font-size: 13px;
}

.report-sq {
  width: 36px;
  height: 36px;
  border-radius: 9px;
  background: #f1f5f9;
  color: #475569;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}

.report-sq.urgent {
  background: #fee2e2;
  color: #dc2626;
}

.sq-icon {
  width: 17px;
  height: 17px;
}

.master-li-info {
  flex: 1;
  min-width: 0;
  text-align: left;
}

.r-title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.r-title-row b {
  font-size: 13.5px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.master-li-info small {
  display: block;
  font-size: 12px;
  color: var(--text-muted, #64748b);
  margin-top: 2px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}

.count-pill {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
  background: #fef3c7;
  color: #b45309;
  flex-shrink: 0;
}

.count-pill.urgent {
  background: #fee2e2;
  color: #dc2626;
}

.detail-container {
  display: flex;
  flex-direction: column;
  flex: 1;
  min-height: 0;
}

.detail-header {
  border-bottom: 1px solid var(--border-color, #e2e8f0);
}

.header-top-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  flex-wrap: wrap;
}

.title-badges {
  display: flex;
  gap: 6px;
  margin-bottom: 6px;
}

.detail-titles h3 {
  margin: 0;
  font-size: 18px;
  font-weight: 700;
}

.restaurant-addr {
  display: flex;
  align-items: center;
  gap: 5px;
  margin: 6px 0 0;
  font-size: 13px;
  color: var(--text-muted, #64748b);
}

.report-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}

.meta-row {
  display: flex;
  flex-wrap: wrap;
  gap: 16px;
  margin-top: 12px;
  font-size: 13px;
  color: var(--text-muted, #64748b);
}

.meta-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.inline-icon {
  width: 14px;
  height: 14px;
}

.reports-list {
  padding: 16px 20px;
  display: flex;
  flex-direction: column;
  gap: 12px;
  flex: 1;
  min-height: 0;
  overflow-y: auto;
}

.report-item {
  padding: 12px 14px;
  border: 1px solid var(--border-color, #e2e8f0);
  border-radius: 10px;
  background: #f8fafc;
}

.report-item-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}

.report-item-meta {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12.5px;
}

.report-date {
  font-size: 12px;
  color: var(--text-muted, #64748b);
}

.report-user {
  display: flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  color: #334155;
  margin-bottom: 4px;
}

.user-icon {
  width: 13px;
  height: 13px;
  color: #64748b;
}

.user-email {
  color: #64748b;
  font-size: 12px;
}

.report-note {
  margin: 0;
  font-size: 13.5px;
  color: #0f172a;
}

.empty-detail-guide {
  padding: 60px 24px;
  text-align: center;
  color: var(--text-muted, #64748b);
}

.guide-icon {
  width: 36px;
  height: 36px;
  color: #10b981;
  margin-bottom: 10px;
}

.empty-detail-guide h4 {
  margin: 0 0 6px;
  color: #0f172a;
}

.empty-detail-guide p {
  margin: 0;
  font-size: 13.5px;
}

.danger-btn {
  color: #dc2626;
}

.btn-danger {
  background: #dc2626;
  color: #fff;
  border-color: #dc2626;
}

.btn-danger:hover:not(:disabled) {
  background: #b91c1c;
}

.spin-icon {
  animation: spin 1s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}
</style>
