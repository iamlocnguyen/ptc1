<script setup lang="ts">
import { ref, onMounted } from 'vue';
import type { AdminReviewItem } from '../../types';
import { getErrorMessage } from '../../types/errors';
import { api } from '../../services/api';
import { useToast } from '../../composables/useToast';
import { formatLocalDateTime } from '../../utils/text';
import PageHeader from '../common/PageHeader.vue';
import Chip from '../common/Chip.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import { Search, RefreshCw, Trash2, Star, Eye, EyeOff } from 'lucide-vue-next';

const { showToast } = useToast();

const reviews = ref<AdminReviewItem[]>([]);
const total = ref(0);
const loading = ref(false);
const error = ref<string | null>(null);
const searchQuery = ref('');
const ratingFilter = ref<string>('');
const statusFilter = ref<string>('');
const moderatingId = ref<number | null>(null);

const showDeleteConfirm = ref(false);
const deletingReview = ref<AdminReviewItem | null>(null);
const deleteLoading = ref(false);

async function loadReviews() {
  loading.value = true;
  error.value = null;
  try {
    const res = await api.getAdminReviews({
      limit: 100,
      search: searchQuery.value.trim() || undefined,
      rating: ratingFilter.value ? Number(ratingFilter.value) : undefined,
      review_status: statusFilter.value || undefined,
    });
    reviews.value = res.reviews || [];
    total.value = res.total || 0;
  } catch (err: unknown) {
    error.value = getErrorMessage(err, 'Không thể tải danh sách đánh giá');
  } finally {
    loading.value = false;
  }
}

async function toggleReviewStatus(r: AdminReviewItem) {
  const nextStatus: 'VISIBLE' | 'HIDDEN' = (r.status || 'VISIBLE').toUpperCase() === 'HIDDEN' ? 'VISIBLE' : 'HIDDEN';
  moderatingId.value = r.id;
  try {
    const res = await api.moderateAdminReviewStatus(r.id, nextStatus);
    r.status = res.status;
    showToast(res.status === 'HIDDEN' ? 'Đã ẩn đánh giá khỏi ứng dụng và điểm uy tín' : 'Đã hiển thị lại đánh giá');
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể cập nhật trạng thái đánh giá'));
  } finally {
    moderatingId.value = null;
  }
}

function confirmDelete(r: AdminReviewItem) {
  deletingReview.value = r;
  showDeleteConfirm.value = true;
}

async function handleDelete() {
  if (!deletingReview.value) return;
  deleteLoading.value = true;
  const target = deletingReview.value;
  try {
    await api.deleteAdminReview(target.id);
    reviews.value = reviews.value.filter((item) => item.id !== target.id);
    total.value = Math.max(0, total.value - 1);
    showDeleteConfirm.value = false;
    showToast('Đã xóa đánh giá vi phạm thành công');
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể xóa đánh giá'));
  } finally {
    deleteLoading.value = false;
  }
}

onMounted(() => {
  loadReviews();
});
</script>

<template>
  <div class="reviews-tab">
    <PageHeader
      title="Kiểm duyệt Đánh giá"
      subtitle="Theo dõi và kiểm duyệt đánh giá quán ăn"
    >
      <template #actions>
        <button
          type="button"
          class="btn btn-secondary"
          :disabled="loading"
          @click="loadReviews"
        >
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading }" />
          <span>Làm mới</span>
        </button>
      </template>
    </PageHeader>

    <div class="card" style="padding: 16px;">
      <div style="display: flex; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; align-items: center;">
        <label class="srch" style="flex: 1; min-width: 240px;">
          <Search class="srch-icon" />
          <input
            v-model="searchQuery"
            type="text"
            placeholder="Tìm theo nội dung bình luận, quán ăn, người dùng..."
            @keyup.enter="loadReviews"
          />
        </label>

        <select v-model="ratingFilter" class="filter-select" style="width: 160px;" @change="loadReviews">
          <option value="">Tất cả số sao</option>
          <option value="5">5 sao</option>
          <option value="4">4 sao</option>
          <option value="3">3 sao</option>
          <option value="2">2 sao</option>
          <option value="1">1 sao</option>
        </select>

        <select v-model="statusFilter" class="filter-select" style="width: 170px;" @change="loadReviews">
          <option value="">Tất cả trạng thái</option>
          <option value="VISIBLE">Đang hiển thị</option>
          <option value="HIDDEN">Đã ẩn</option>
        </select>

        <button type="button" class="btn btn-primary" @click="loadReviews">
          Tìm kiếm
        </button>
      </div>

      <div v-if="loading && reviews.length === 0" style="padding: 12px 0; display: flex; flex-direction: column; gap: 12px;">
        <div v-for="n in 5" :key="n" style="display: grid; grid-template-columns: 1.5fr 1fr 0.8fr 2.5fr 1fr; gap: 12px; align-items: center;">
          <span class="skeleton-box" style="height: 14px; width: 85%;"></span>
          <span class="skeleton-box" style="height: 14px; width: 75%;"></span>
          <span class="skeleton-box" style="height: 14px; width: 55%;"></span>
          <span class="skeleton-box" style="height: 14px; width: 92%;"></span>
          <span class="skeleton-box" style="height: 14px; width: 70%;"></span>
        </div>
      </div>
      <div v-else-if="error" class="master-empty">
        <p class="text-bad">{{ error }}</p>
        <button type="button" class="btn btn-secondary btn-sm" @click="loadReviews">Thử lại</button>
      </div>
      <div v-else-if="reviews.length === 0" class="master-empty">
        Chưa có đánh giá nào phù hợp.
      </div>

      <div v-else style="overflow-x: auto;">
        <table style="width: 100%; border-collapse: collapse; text-align: left;">
          <thead>
            <tr style="border-bottom: 1px solid var(--line); color: var(--mut); font-size: 13px;">
              <th style="padding: 10px 12px;">Quán ăn</th>
              <th style="padding: 10px 12px;">Người dùng</th>
              <th style="padding: 10px 12px;">Đánh giá</th>
              <th style="padding: 10px 12px;">Nội dung</th>
              <th style="padding: 10px 12px;">Trạng thái</th>
              <th style="padding: 10px 12px;">Thời gian</th>
              <th style="padding: 10px 12px; text-align: right;">Thao tác</th>
            </tr>
          </thead>
          <tbody>
            <tr
              v-for="r in reviews"
              :key="r.id"
              style="border-bottom: 1px solid var(--line); font-size: 14px;"
            >
              <td style="padding: 12px; font-weight: 600;">{{ r.restaurant_name }}</td>
              <td style="padding: 12px;">
                <div>{{ r.user_name }}</div>
                <small v-if="r.user_email" style="color: var(--mut);">{{ r.user_email }}</small>
              </td>
              <td style="padding: 12px;">
                <Chip :variant="r.rating >= 4 ? 'ok' : r.rating <= 2 ? 'bad' : 'default'">
                  <Star style="width: 12px; height: 12px; display: inline; margin-right: 4px;" />
                  {{ r.rating }}/5
                </Chip>
              </td>
              <td style="padding: 12px; max-width: 340px;">
                {{ r.comment || '—' }}
              </td>
              <td style="padding: 12px;">
                <Chip :variant="(r.status || 'VISIBLE').toUpperCase() === 'HIDDEN' ? 'warn' : 'ok'">
                  {{ (r.status || 'VISIBLE').toUpperCase() === 'HIDDEN' ? 'Đã ẩn' : 'Hiển thị' }}
                </Chip>
              </td>
              <td style="padding: 12px; color: var(--mut); white-space: nowrap;">
                {{ formatLocalDateTime(r.created_at) }}
              </td>
              <td style="padding: 12px; text-align: right; white-space: nowrap;">
                <div style="display: inline-flex; gap: 6px; justify-content: flex-end;">
                  <button
                    type="button"
                    class="btn btn-secondary btn-sm"
                    :disabled="moderatingId === r.id"
                    :title="(r.status || 'VISIBLE').toUpperCase() === 'HIDDEN' ? 'Hiển thị lại đánh giá' : 'Ẩn đánh giá vi phạm'"
                    @click="toggleReviewStatus(r)"
                  >
                    <Eye v-if="(r.status || 'VISIBLE').toUpperCase() === 'HIDDEN'" class="btn-icon" />
                    <EyeOff v-else class="btn-icon" />
                    <span>{{ (r.status || 'VISIBLE').toUpperCase() === 'HIDDEN' ? 'Hiện' : 'Ẩn' }}</span>
                  </button>
                  <button
                    type="button"
                    class="btn btn-danger btn-sm"
                    title="Xóa đánh giá này"
                    @click="confirmDelete(r)"
                  >
                    <Trash2 class="btn-icon" />
                    <span>Xóa</span>
                  </button>
                </div>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <ConfirmDialog
      v-model="showDeleteConfirm"
      title="Xác nhận xóa đánh giá"
      :message="`Bạn có chắc muốn xóa đánh giá của ${deletingReview?.user_name || 'người dùng'} tại quán ${deletingReview?.restaurant_name || ''}? Điểm trung bình quán sẽ được tự động cập nhật lại.`"
      confirm-text="Xóa đánh giá"
      :danger="true"
      :loading="deleteLoading"
      @confirm="handleDelete"
    />
  </div>
</template>
