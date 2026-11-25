<script setup lang="ts">
import { ref, onMounted } from 'vue';
import {
  AlertTriangle,
  CheckCircle,
  XCircle,
  RefreshCw,
  Store,
  Clock,
  Eye,
  ShieldAlert,
  Info,
  User as UserIcon,
  Trash2,
} from 'lucide-vue-next';
import type { RestaurantReportGroup } from '../../types';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import PageHeader from '../common/PageHeader.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';

const emit = defineEmits<{
  (e: 'stats-updated'): void;
}>();

const { showToast } = useToast();

const loading = ref(false);
const filterStatus = ref<'PENDING' | 'RESOLVED'>('PENDING');
const filterHighlightedOnly = ref(false);

const reportGroups = ref<RestaurantReportGroup[]>([]);
const totalReports = ref(0);
const totalFlagged = ref(0);

// Modal xem chi tiết các lượt báo cáo
const selectedGroupForDetail = ref<RestaurantReportGroup | null>(null);
const resolvingId = ref<number | null>(null);
const deletingId = ref<number | null>(null);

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

async function loadReports() {
  loading.value = true;
  try {
    const res = await api.getRestaurantReports(
      filterStatus.value,
      filterHighlightedOnly.value,
      0,
      100
    );
    reportGroups.value = res.restaurants;
    totalReports.value = res.total_reports;
    totalFlagged.value = res.total_flagged_restaurants;
    emit('stats-updated');
  } catch (err: any) {
    showToast(err?.message || 'Không thể tải danh sách báo cáo');
  } finally {
    loading.value = false;
  }
}

function handleResolve(groupId: number, action: 'APPROVE' | 'RESOLVE_KEEP' | 'REJECT') {
  let title = 'Bác bỏ báo cáo?';
  let confirmMsg = 'Bạn có chắc chắn muốn bác bỏ toàn bộ báo cáo của quán này? Quán vẫn sẽ hoạt động bình thường.';
  let btnText = 'Bác bỏ';
  let danger = false;

  if (action === 'APPROVE') {
    title = 'Xác nhận & Ẩn quán?';
    confirmMsg = 'Bạn có chắc chắn muốn xác nhận báo cáo và ẩn quán này? Quán sẽ bị ẩn khỏi toàn bộ ứng dụng người dùng.';
    btnText = 'Ẩn quán';
    danger = true;
  } else if (action === 'RESOLVE_KEEP') {
    title = 'Đánh dấu đã xử lý?';
    confirmMsg = 'Bạn xác nhận đã tiếp nhận/xử lý xong các báo cáo và vẫn giữ quán này hiển thị trên ứng dụng?';
    btnText = 'Xác nhận';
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
        if (selectedGroupForDetail.value?.restaurant_id === groupId) {
          selectedGroupForDetail.value = null;
        }
      } catch (err: any) {
        showToast(err?.message || 'Lỗi khi xử lý báo cáo');
      } finally {
        resolvingId.value = null;
      }
    },
  });
}

function handleDeleteHistory(restaurantId?: number, restaurantName?: string) {
  const confirmMsg = restaurantId
    ? `Bạn có chắc chắn muốn xóa toàn bộ lịch sử báo cáo của quán "${restaurantName || restaurantId}" không?`
    : 'Bạn có chắc chắn muốn xóa toàn bộ tất cả lịch sử báo cáo đã xử lý trong hệ thống không?';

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
        if (selectedGroupForDetail.value?.restaurant_id === restaurantId || !restaurantId) {
          selectedGroupForDetail.value = null;
        }
        await loadReports();
      } catch (err: any) {
        showToast(err?.message || 'Lỗi khi xóa lịch sử báo cáo');
      } finally {
        deletingId.value = null;
      }
    },
  });
}

function formatDate(isoStr: string) {
  if (!isoStr) return '';
  const d = new Date(isoStr);
  return d.toLocaleString('vi-VN', {
    hour: '2-digit',
    minute: '2-digit',
    day: '2-digit',
    month: '2-digit',
    year: 'numeric',
  });
}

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

const REPORT_TYPE_META: Record<string, { label: string; badgeClass: string }> = {
  CLOSED: { label: 'Đóng cửa', badgeClass: 'type-closed' },
  WRONG_INFO: { label: 'Sai thông tin', badgeClass: 'type-info' },
  FOOD_SAFETY: { label: 'Mất vệ sinh / ATTP', badgeClass: 'type-danger' },
  PRICE_SCAM: { label: 'Chặt chém / Sai giá', badgeClass: 'type-warn' },
  INAPPROPRIATE: { label: 'Không phù hợp / Quán ảo', badgeClass: 'type-danger' },
  OTHER: { label: 'Sai phạm khác', badgeClass: 'type-other' },
};

function getReportTypeMeta(reportType?: string) {
  const key = (reportType || 'CLOSED').toUpperCase();
  return REPORT_TYPE_META[key] || { label: key, badgeClass: 'type-other' };
}

onMounted(() => {
  loadReports();
});
</script>

<template>
  <div class="reports-tab">
    <PageHeader
      title="Kiểm duyệt báo cáo"
      subtitle="Tiếp nhận phản ánh từ cộng đồng người dùng. Quán có từ 10 lượt báo cáo sẽ được đánh dấu nổi bật để ưu tiên xác minh."
    >
      <template #actions>
        <button
          v-if="filterStatus === 'RESOLVED' && reportGroups.length > 0"
          type="button"
          class="btn btn-outline-danger"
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
          <RefreshCw class="btn-icon" :class="{ spinning: loading }" />
          <span>Làm mới</span>
        </button>
      </template>
    </PageHeader>

    <!-- Stats Summary Cards -->
    <div class="stats-grid">
      <div class="stat-card">
        <div class="stat-icon-wrapper blue">
          <Info class="icon" />
        </div>
        <div class="stat-content">
          <span class="stat-label">Tổng báo cáo chờ duyệt</span>
          <b class="stat-value">{{ totalReports }}</b>
        </div>
      </div>

      <div class="stat-card danger" :class="{ active: totalFlagged > 0 }">
        <div class="stat-icon-wrapper red">
          <ShieldAlert class="icon" />
        </div>
        <div class="stat-content">
          <span class="stat-label">Quán cần xử lý gấp (>= 10 báo cáo)</span>
          <b class="stat-value red">{{ totalFlagged }}</b>
        </div>
      </div>
    </div>

    <!-- Filter Bar -->
    <div class="filter-bar">
      <div class="tab-pills">
        <button
          type="button"
          class="pill"
          :class="{ active: !filterHighlightedOnly && filterStatus === 'PENDING' }"
          @click="filterHighlightedOnly = false; filterStatus = 'PENDING'; loadReports()"
        >
          Chờ kiểm duyệt ({{ totalReports }})
        </button>

        <button
          type="button"
          class="pill danger-pill"
          :class="{ active: filterHighlightedOnly }"
          @click="filterHighlightedOnly = true; loadReports()"
        >
          <AlertTriangle class="pill-icon" />
          Cần xử lý gấp (>= 10 báo cáo: {{ totalFlagged }})
        </button>

        <button
          type="button"
          class="pill"
          :class="{ active: !filterHighlightedOnly && filterStatus === 'RESOLVED' }"
          @click="filterHighlightedOnly = false; filterStatus = 'RESOLVED'; loadReports()"
        >
          Lịch sử
        </button>
      </div>
    </div>

    <!-- Loading State -->
    <div v-if="loading" class="empty-state">
      <RefreshCw class="spinning empty-icon" />
      <p>Đang tải dữ liệu kiểm duyệt...</p>
    </div>

    <!-- Empty State -->
    <div v-else-if="reportGroups.length === 0" class="empty-state">
      <CheckCircle class="empty-icon text-success" />
      <h3>{{ filterStatus === 'RESOLVED' ? 'Chưa có lịch sử báo cáo nào' : 'Không có quán ăn nào cần xử lý' }}</h3>
      <p>{{ filterStatus === 'RESOLVED' ? 'Hệ thống chưa có báo cáo nào đã xử lý.' : 'Tuyệt vời! Hiện tại không có báo cáo nào cần giải quyết.' }}</p>
    </div>

    <!-- Reports Table -->
    <div v-else class="table-container">
      <table class="report-table">
        <thead>
          <tr>
            <th>Quán ăn</th>
            <th>Mức độ báo cáo</th>
            <th>Ghi chú phản ánh gần nhất</th>
            <th>Thời gian</th>
            <th>Trạng thái quán</th>
            <th class="text-right">Thao tác duyệt</th>
          </tr>
        </thead>
        <tbody>
          <tr
            v-for="group in reportGroups"
            :key="group.restaurant_id"
            :class="{ 'flagged-row': group.is_highlighted }"
          >
            <!-- Tên quán & Địa chỉ -->
            <td class="col-name">
              <div class="restaurant-name-box">
                <Store class="row-icon" />
                <div>
                  <b class="name">{{ group.restaurant_name }}</b>
                  <small class="address">{{ group.restaurant_address }}</small>
                </div>
              </div>
            </td>

            <!-- Badge số lượt báo cáo -->
            <td class="col-count">
              <div
                class="report-badge"
                :class="{
                  'badge-urgent': group.is_highlighted,
                  'badge-normal': !group.is_highlighted,
                }"
              >
                <AlertTriangle v-if="group.is_highlighted" class="badge-icon" />
                <span>{{ group.pending_reports_count }} lượt báo cáo</span>
              </div>
              <span v-if="group.is_highlighted" class="badge-subtext">
                ⚠️ Cần kiểm duyệt ngay!
              </span>
            </td>

            <!-- Loại & Ghi chú gần nhất -->
            <td class="col-note">
              <div class="note-with-type">
                <span
                  class="report-type-badge"
                  :class="getReportTypeMeta(group.reports[0]?.report_type).badgeClass"
                >
                  {{ getReportTypeMeta(group.reports[0]?.report_type).label }}
                </span>
                <span
                  class="note-text"
                  :title="group.reports[0]?.note || getReportTypeMeta(group.reports[0]?.report_type).label"
                >
                  {{ group.reports[0]?.note || `Báo cáo: ${getReportTypeMeta(group.reports[0]?.report_type).label}` }}
                </span>
              </div>
            </td>

            <!-- Thời gian -->
            <td class="col-time">
              <span class="time-tag">
                <Clock class="time-icon" />
                {{ formatRelativeTime(group.latest_report_at) }}
              </span>
            </td>

            <!-- Trạng thái -->
            <td class="col-status">
              <span
                class="status-chip"
                :class="group.is_active ? 'active-chip' : 'inactive-chip'"
              >
                <span class="status-dot"></span>
                {{ group.is_active ? 'Đang mở' : 'Tạm tắt' }}
              </span>
            </td>

            <!-- Thao tác -->
            <td class="col-actions text-right">
              <div class="action-btn-group">
                <button
                  type="button"
                  class="btn btn-sm btn-detail"
                  title="Xem danh sách chi tiết các lượt báo cáo"
                  @click="selectedGroupForDetail = group"
                >
                  <Eye class="btn-icon" />
                  Xem ({{ group.reports.length }})
                </button>

                <!-- Nếu đang ở tab Lịch sử: CHỈ CÓ NÚT XEM VÀ XOÁ -->
                <template v-if="filterStatus === 'RESOLVED'">
                  <button
                    type="button"
                    class="btn btn-sm btn-outline-danger"
                    title="Xóa toàn bộ lịch sử báo cáo của quán này"
                    :disabled="deletingId === group.restaurant_id"
                    @click="handleDeleteHistory(group.restaurant_id, group.restaurant_name)"
                  >
                    <Trash2 class="btn-icon" />
                    Xoá
                  </button>
                </template>

                <!-- Nếu đang ở tab Chờ kiểm duyệt / Cần xử lý gấp: CÓ NÚT DUYỆT / XỬ LÝ GIỮ QUÁN / BÁC BỎ -->
                <template v-else>
                  <button
                    type="button"
                    class="btn btn-sm btn-danger"
                    :disabled="resolvingId === group.restaurant_id"
                    @click="handleResolve(group.restaurant_id, 'APPROVE')"
                  >
                    <CheckCircle class="btn-icon" />
                    Xác nhận &amp; Ẩn quán
                  </button>

                  <button
                    type="button"
                    class="btn btn-sm btn-keep"
                    title="Đánh dấu đã xử lý nhưng vẫn giữ quán hiển thị"
                    :disabled="resolvingId === group.restaurant_id"
                    @click="handleResolve(group.restaurant_id, 'RESOLVE_KEEP')"
                  >
                    <CheckCircle class="btn-icon" />
                    Đã xử lý (Giữ quán)
                  </button>

                  <button
                    type="button"
                    class="btn btn-sm btn-outline"
                    :disabled="resolvingId === group.restaurant_id"
                    @click="handleResolve(group.restaurant_id, 'REJECT')"
                  >
                    <XCircle class="btn-icon" />
                    Bác bỏ
                  </button>
                </template>
              </div>
            </td>
          </tr>
        </tbody>
      </table>
    </div>

    <!-- Modal Chi Tiết Các Lượt Báo Cáo -->
    <div v-if="selectedGroupForDetail" class="modal-backdrop" @click.self="selectedGroupForDetail = null">
      <div class="modal-dialog">
        <header class="modal-header">
          <div>
            <h3>Chi tiết phản ánh: {{ selectedGroupForDetail.restaurant_name }}</h3>
            <p>{{ selectedGroupForDetail.restaurant_address }}</p>
          </div>
          <button class="btn-close" @click="selectedGroupForDetail = null">✕</button>
        </header>

        <div class="modal-body">
          <div class="detail-summary-bar">
            <span>Tổng cộng: <strong>{{ selectedGroupForDetail.pending_reports_count }} lượt báo cáo</strong></span>
            <span v-if="selectedGroupForDetail.is_highlighted" class="badge-urgent inline">
              ⚠️ Đã đạt ngưỡng cảnh báo 10+ lượt
            </span>
          </div>

          <div class="reports-timeline">
            <div
              v-for="(rp, idx) in selectedGroupForDetail.reports"
              :key="rp.id"
              class="timeline-item"
            >
              <div class="timeline-dot"></div>
              <div class="timeline-content">
                <div class="timeline-meta">
                  <b>Lượt báo cáo {{ idx + 1 }}</b>
                  <span
                    class="report-type-badge"
                    :class="getReportTypeMeta(rp.report_type).badgeClass"
                  >
                    {{ getReportTypeMeta(rp.report_type).label }}
                  </span>
                  <span
                    class="report-status-badge"
                    :class="{
                      'status-approved': rp.status === 'APPROVED',
                      'status-rejected': rp.status === 'REJECTED',
                      'status-pending': rp.status === 'PENDING',
                    }"
                  >
                    {{ rp.status === 'APPROVED' ? 'Đã duyệt' : rp.status === 'REJECTED' ? 'Đã bác bỏ' : 'Chờ duyệt' }}
                  </span>
                  <span class="date">{{ formatDate(rp.created_at) }}</span>
                </div>
                <div class="timeline-user">
                  <span class="user-badge" :class="{ 'is-registered': rp.user_name && rp.user_name !== 'Khách vãng lai' }">
                    <UserIcon class="user-icon" />
                    <strong>{{ rp.user_name || 'Khách vãng lai' }}</strong>
                    <span v-if="rp.user_email" class="user-email">({{ rp.user_email }})</span>
                  </span>
                </div>
                <p class="timeline-note">
                  {{ rp.note ? `"${rp.note}"` : `Báo cáo: ${getReportTypeMeta(rp.report_type).label}` }}
                </p>
                <small class="timeline-ip" v-if="rp.client_ip">IP/Mạng: {{ rp.client_ip }}</small>
              </div>
            </div>
          </div>
        </div>

        <footer class="modal-footer">
          <!-- Nếu mở từ tab Lịch sử: CHỈ CÓ NÚT XOÁ VÀ ĐÓNG -->
          <template v-if="filterStatus === 'RESOLVED'">
            <button
              type="button"
              class="btn btn-outline-danger"
              :disabled="deletingId === selectedGroupForDetail.restaurant_id"
              @click="handleDeleteHistory(selectedGroupForDetail.restaurant_id, selectedGroupForDetail.restaurant_name)"
            >
              <Trash2 class="btn-icon" />
              Xoá lịch sử quán này
            </button>
            <button
              type="button"
              class="btn btn-outline"
              @click="selectedGroupForDetail = null"
            >
              Đóng
            </button>
          </template>

          <!-- Nếu mở từ tab Chờ kiểm duyệt / Cần xử lý gấp: CÓ NÚT DUYỆT -->
          <template v-else>
            <button
              type="button"
              class="btn btn-outline"
              @click="handleResolve(selectedGroupForDetail.restaurant_id, 'REJECT')"
            >
              Bác bỏ tất cả báo cáo
            </button>
            <button
              type="button"
              class="btn btn-keep"
              @click="handleResolve(selectedGroupForDetail.restaurant_id, 'RESOLVE_KEEP')"
            >
              Đã xử lý (Giữ quán)
            </button>
            <button
              type="button"
              class="btn btn-danger"
              @click="handleResolve(selectedGroupForDetail.restaurant_id, 'APPROVE')"
            >
              Xác nhận &amp; Ẩn quán
            </button>
          </template>
        </footer>
      </div>
    </div>

    <ConfirmDialog
      v-model="showConfirmDialog"
      :title="confirmTitle"
      :message="confirmMessage"
      :confirm-text="confirmText"
      cancel-text="Hủy"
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
  gap: 20px;
}

.tab-header {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}

.tab-header h2 {
  font-size: 20px;
  font-weight: 700;
  color: var(--ink);
  margin: 0 0 4px;
}

.subtitle {
  color: var(--mut);
  font-size: 13.5px;
  margin: 0;
}

/* Stats Cards */
.stats-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
  gap: 16px;
}

.stat-card {
  background: var(--card);
  border: 1px solid var(--bdr);
  border-radius: 12px;
  padding: 16px;
  display: flex;
  align-items: center;
  gap: 14px;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
}

.stat-card.danger.active {
  border-color: #FECDD3;
  background: #FFF1F2;
}

.stat-icon-wrapper {
  width: 44px;
  height: 44px;
  border-radius: 10px;
  display: flex;
  align-items: center;
  justify-content: center;
}

.stat-icon-wrapper.blue {
  background: #E0F2FE;
  color: #0284C7;
}

.stat-icon-wrapper.red {
  background: #FFE4E6;
  color: #E11D48;
}

.stat-content {
  display: flex;
  flex-direction: column;
}

.stat-label {
  font-size: 12.5px;
  color: var(--mut);
}

.stat-value {
  font-size: 22px;
  font-weight: 800;
  color: var(--ink);
}

.stat-value.red {
  color: #E11D48;
}

/* Filter Bar */
.filter-bar {
  display: flex;
  gap: 10px;
  align-items: center;
}

.tab-pills {
  display: flex;
  gap: 8px;
  background: var(--card);
  padding: 4px;
  border-radius: 10px;
  border: 1px solid var(--bdr);
}

.pill {
  padding: 6px 14px;
  border-radius: 7px;
  border: none;
  background: transparent;
  color: var(--mut);
  font-size: 13px;
  font-weight: 500;
  cursor: pointer;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  transition: all 0.15s ease;
}

.pill:hover {
  color: var(--ink);
  background: var(--bg);
}

.pill.active {
  background: var(--pri);
  color: #fff;
  font-weight: 600;
}

.danger-pill.active {
  background: #E11D48 !important;
  color: #fff !important;
}

.pill-icon {
  width: 14px;
  height: 14px;
}

/* Table */
.table-container {
  background: var(--card);
  border: 1px solid var(--bdr);
  border-radius: 12px;
  overflow: hidden;
  box-shadow: 0 1px 3px rgba(0, 0, 0, 0.04);
}

.report-table {
  width: 100%;
  border-collapse: collapse;
  text-align: left;
}

.report-table th {
  background: var(--bg);
  padding: 12px 16px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--mut);
  border-bottom: 1px solid var(--bdr);
}

.report-table td {
  padding: 14px 16px;
  border-bottom: 1px solid var(--bdr);
  font-size: 13.5px;
  color: var(--ink);
}

.flagged-row {
  background: #FFF1F2 !important;
  border-left: 4px solid #E11D48;
}

.restaurant-name-box {
  display: flex;
  align-items: center;
  gap: 10px;
}

.row-icon {
  width: 22px;
  height: 22px;
  color: var(--pri);
  flex-shrink: 0;
}

.restaurant-name-box .name {
  display: block;
  font-size: 14px;
  color: var(--ink);
}

.restaurant-name-box .address {
  display: block;
  font-size: 12px;
  color: var(--mut);
}

.report-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border-radius: 20px;
  font-size: 12px;
  font-weight: 700;
}

.badge-urgent {
  background: #FFE4E6;
  color: #E11D48;
  border: 1px solid #FDA4AF;
}

.badge-normal {
  background: #FEF3C7;
  color: #D97706;
}

.badge-icon {
  width: 13px;
  height: 13px;
}

.badge-subtext {
  display: block;
  font-size: 11px;
  font-weight: 700;
  color: #E11D48;
  margin-top: 3px;
}

.note-text {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  font-style: italic;
  color: #475569;
}

.time-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  font-size: 12px;
  color: var(--mut);
}

.time-icon {
  width: 12px;
  height: 12px;
}

.col-status {
  white-space: nowrap;
  width: 105px;
}

.status-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 10px;
  border-radius: 99px;
  font-size: 11.5px;
  font-weight: 600;
  white-space: nowrap;
  line-height: 1.3;
}

.status-dot {
  width: 6px;
  height: 6px;
  border-radius: 50%;
  display: inline-block;
  flex-shrink: 0;
}

.active-chip {
  background: #ECFDF5;
  color: #059669;
  border: 1px solid #A7F3D0;
}

.active-chip .status-dot {
  background: #10B981;
}

.inactive-chip {
  background: #F1F5F9;
  color: #64748B;
  border: 1px solid #E2E8F0;
}

.inactive-chip .status-dot {
  background: #94A3B8;
}

.action-btn-group {
  display: flex;
  gap: 6px;
  justify-content: flex-end;
}

/* Buttons */
.btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 8px 14px;
  border-radius: 8px;
  font-size: 13px;
  font-weight: 600;
  cursor: pointer;
  border: 1px solid transparent;
  transition: all 0.15s ease;
}

.btn-sm {
  padding: 5px 10px;
  font-size: 12px;
}

.btn-icon {
  width: 14px;
  height: 14px;
}

.btn-outline {
  background: #fff;
  border-color: var(--bdr);
  color: var(--ink);
}

.btn-outline:hover {
  background: var(--bg);
}

.btn-danger {
  background: #E11D48;
  color: #fff;
}

.btn-danger:hover {
  background: #BE123C;
}

.btn-detail {
  background: #F0FDF4;
  color: #166534;
  border-color: #BBF7D0;
}

.btn-detail:hover {
  background: #DCFCE7;
}

.text-right {
  text-align: right;
}

.spinning {
  animation: spin 0.8s linear infinite;
}

@keyframes spin {
  from { transform: rotate(0deg); }
  to { transform: rotate(360deg); }
}

.empty-state {
  padding: 48px 16px;
  text-align: center;
  background: var(--card);
  border: 1px dashed var(--bdr);
  border-radius: 12px;
}

.empty-icon {
  width: 40px;
  height: 40px;
  margin-bottom: 12px;
}

.text-success {
  color: #10B981;
}

/* Modal */
.modal-backdrop {
  position: fixed;
  inset: 0;
  background: rgba(0, 0, 0, 0.45);
  display: flex;
  align-items: center;
  justify-content: center;
  z-index: 1000;
  padding: 16px;
}

.modal-dialog {
  background: #fff;
  border-radius: 14px;
  max-width: 580px;
  width: 100%;
  max-height: 85vh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  box-shadow: 0 10px 25px rgba(0, 0, 0, 0.15);
}

.modal-header {
  padding: 16px 20px;
  border-bottom: 1px solid var(--bdr);
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
}

.modal-header h3 {
  margin: 0 0 4px;
  font-size: 16px;
  color: var(--ink);
}

.modal-header p {
  margin: 0;
  font-size: 12.5px;
  color: var(--mut);
}

.btn-close {
  background: none;
  border: none;
  font-size: 18px;
  color: var(--mut);
  cursor: pointer;
}

.modal-body {
  padding: 16px 20px;
  overflow-y: auto;
}

.detail-summary-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: var(--bg);
  padding: 10px 14px;
  border-radius: 8px;
  margin-bottom: 16px;
  font-size: 13px;
}

.reports-timeline {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.timeline-item {
  display: flex;
  gap: 12px;
  position: relative;
}

.timeline-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  background: #E11D48;
  margin-top: 5px;
  flex-shrink: 0;
}

.timeline-content {
  background: #F8FAFC;
  border: 1px solid #E2E8F0;
  border-radius: 8px;
  padding: 10px 12px;
  flex: 1;
}

.timeline-meta {
  display: flex;
  justify-content: space-between;
  font-size: 12px;
  margin-bottom: 4px;
}

.timeline-meta .date {
  color: var(--mut);
}

.timeline-user {
  margin-bottom: 6px;
}

.user-badge {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  background: #F1F5F9;
  color: #475569;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 11.5px;
}

.user-badge.is-registered {
  background: #E0F2FE;
  color: #0369A1;
}

.user-icon {
  width: 12px;
  height: 12px;
}

.user-email {
  color: #64748B;
  font-size: 11px;
}

.timeline-note {
  margin: 0 0 4px;
  font-size: 13px;
  color: #334155;
}

.timeline-ip {
  color: #94A3B8;
  font-size: 11px;
}

.modal-footer {
  padding: 12px 20px;
  border-top: 1px solid var(--bdr);
  display: flex;
  justify-content: flex-end;
  gap: 10px;
}

.resolved-history-chip {
  display: inline-flex;
  align-items: center;
  padding: 4px 10px;
  border-radius: 6px;
  font-size: 12px;
  font-weight: 600;
  background: #F1F5F9;
  color: #64748B;
}

.report-status-badge {
  font-size: 11px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 4px;
}

.status-approved {
  background: #FFE4E6;
  color: #BE123C;
}

.status-rejected {
  background: #F1F5F9;
  color: #64748B;
}

.status-pending {
  background: #FEF3C7;
  color: #B45309;
}

.header-actions {
  display: flex;
  gap: 10px;
  align-items: center;
}

.btn-outline-danger {
  background: transparent;
  color: #E11D48;
  border: 1px solid #FDA4AF;
}

.btn-outline-danger:hover:not(:disabled) {
  background: #FFF1F2;
  border-color: #E11D48;
}

.note-with-type {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 4px;
}

.report-type-badge {
  display: inline-flex;
  align-items: center;
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 11px;
  font-weight: 700;
  line-height: 1.4;
}

.report-type-badge.type-closed {
  background: #F1F5F9;
  color: #334155;
  border: 1px solid #CBD5E1;
}

.report-type-badge.type-info {
  background: #EFF6FF;
  color: #1D4ED8;
  border: 1px solid #BFDBFE;
}

.report-type-badge.type-danger {
  background: #FEF2F2;
  color: #B91C1C;
  border: 1px solid #FECACA;
}

.report-type-badge.type-warn {
  background: #FFFBEB;
  color: #B45309;
  border: 1px solid #FDE68A;
}

.report-type-badge.type-other {
  background: #F5F3FF;
  color: #6D28D9;
  border: 1px solid #DDD6FE;
}

.btn-keep {
  background: #ECFDF5;
  color: #065F46;
  border: 1px solid #A7F3D0;
}

.btn-keep:hover:not(:disabled) {
  background: #D1FAE5;
}
</style>
