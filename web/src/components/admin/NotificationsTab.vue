<script setup lang="ts">
import { ref, computed, onMounted } from 'vue';
import { Bell, Plus, Pencil, Trash2, RefreshCw } from 'lucide-vue-next';
import { api } from '../../services/api';
import type { NotificationItem } from '../../types';
import { getErrorMessage } from '../../types/errors';
import { useToast } from '../../composables/useToast';
import { useDirtyFields } from '../../composables/useDirtyFields';
import { formatLocalDateTime } from '../../utils/text';
import PageHeader from '../common/PageHeader.vue';
import BaseModal from '../common/BaseModal.vue';
import ConfirmDialog from '../common/ConfirmDialog.vue';
import SwitchToggle from '../common/SwitchToggle.vue';

const emit = defineEmits<{
  (e: 'count-changed', count: number): void;
}>();

const { showToast } = useToast();
const notifications = ref<NotificationItem[]>([]);
const loading = ref(false);
const saving = ref(false);

const showFormModal = ref(false);
const editingId = ref<number | null>(null);
const formTitle = ref('');
const formMessage = ref('');
const formActive = ref(true);
const formError = ref<string | null>(null);

const deletingItem = ref<NotificationItem | null>(null);

async function loadNotifications() {
  loading.value = true;
  try {
    const list = await api.getNotifications(false, 0, 100);
    notifications.value = list;
    emit('count-changed', list.filter((n) => n.is_active).length);
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể tải danh sách thông báo'), 3000);
  } finally {
    loading.value = false;
  }
}

const modalSnapshot = ref('');

const {
  capture: captureNotifDirty,
  dirtyMap: notifDirtyMap,
  changedLabels: notifChangedLabels,
} = useDirtyFields(
  () => ({
    title: { label: 'Tiêu đề', value: formTitle.value },
    message: { label: 'Nội dung', value: formMessage.value },
    active: { label: 'Trạng thái', value: formActive.value },
  }),
  () => showFormModal.value && editingId.value != null,
);

const isModalDirty = computed(
  () => showFormModal.value && JSON.stringify([formTitle.value, formMessage.value, formActive.value]) !== modalSnapshot.value
);

function openCreateModal() {
  editingId.value = null;
  formError.value = null;
  formTitle.value = '';
  formMessage.value = '';
  formActive.value = true;
  modalSnapshot.value = JSON.stringify([formTitle.value, formMessage.value, formActive.value]);
  captureNotifDirty();
  showFormModal.value = true;
}

function openEditModal(item: NotificationItem) {
  editingId.value = item.id;
  formError.value = null;
  formTitle.value = item.title;
  formMessage.value = item.message;
  formActive.value = item.is_active;
  modalSnapshot.value = JSON.stringify([formTitle.value, formMessage.value, formActive.value]);
  captureNotifDirty();
  showFormModal.value = true;
}

async function handleSave() {
  formError.value = null;
  const title = formTitle.value.trim();
  const message = formMessage.value.trim();
  if (!title) {
    const msg = 'Vui lòng nhập tiêu đề thông báo';
    formError.value = msg;
    showToast(msg, 2500);
    return;
  }
  if (!message) {
    const msg = 'Vui lòng nhập nội dung thông báo';
    formError.value = msg;
    showToast(msg, 2500);
    return;
  }
  if (title.length > 200) {
    const msg = 'Tiêu đề tối đa 200 ký tự';
    formError.value = msg;
    showToast(msg, 2500);
    return;
  }
  if (message.length > 1000) {
    const msg = 'Nội dung tối đa 1000 ký tự';
    formError.value = msg;
    showToast(msg, 2500);
    return;
  }

  saving.value = true;
  try {
    if (editingId.value != null) {
      const updated = await api.updateNotification(editingId.value, {
        title,
        message,
        is_active: formActive.value,
      });
      const idx = notifications.value.findIndex((n) => n.id === updated.id);
      if (idx !== -1) notifications.value[idx] = updated;
      showToast('Đã cập nhật thông báo thành công');
    } else {
      const created = await api.createNotification({
        title,
        message,
        is_active: formActive.value,
      });
      notifications.value.unshift(created);
      showToast('Đã phát thông báo mới thành công');
    }
    emit('count-changed', notifications.value.filter((n) => n.is_active).length);
    showFormModal.value = false;
  } catch (err: unknown) {
    const msg = getErrorMessage(err, 'Không thể lưu thông báo');
    formError.value = msg;
    showToast(msg, 3000);
  } finally {
    saving.value = false;
  }
}

async function handleToggleActive(item: NotificationItem, nextValue: boolean) {
  try {
    const updated = await api.updateNotification(item.id, { is_active: nextValue });
    const idx = notifications.value.findIndex((n) => n.id === item.id);
    if (idx !== -1) notifications.value[idx] = updated;
    emit('count-changed', notifications.value.filter((n) => n.is_active).length);
    showToast(nextValue ? 'Đã kích hoạt thông báo' : 'Đã tạm ẩn thông báo');
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể đổi trạng thái thông báo'), 3000);
  }
}

async function confirmDelete() {
  if (!deletingItem.value) return;
  try {
    const id = deletingItem.value.id;
    await api.deleteNotification(id);
    notifications.value = notifications.value.filter((n) => n.id !== id);
    emit('count-changed', notifications.value.filter((n) => n.is_active).length);
    showToast('Đã xóa thông báo');
  } catch (err: unknown) {
    showToast(getErrorMessage(err, 'Không thể xóa thông báo'), 3000);
  } finally {
    deletingItem.value = null;
  }
}

const formatDate = (iso: string) => formatLocalDateTime(iso);

onMounted(loadNotifications);
</script>

<template>
  <section class="notif-tab">
    <PageHeader
      title="Quản lý Thông báo"
      subtitle="Gửi thông báo tới người dùng ứng dụng"
    >
      <template #actions>
        <button type="button" class="btn btn-secondary" :disabled="loading" @click="loadNotifications">
          <RefreshCw class="btn-icon" :class="{ 'spin-icon': loading }" />
          <span>Làm mới</span>
        </button>
        <button type="button" class="btn btn-primary" @click="openCreateModal">
          <Plus class="btn-icon" />
          <span>Tạo thông báo</span>
        </button>
      </template>
    </PageHeader>

    <div class="card table-card">
      <div v-if="loading && notifications.length === 0" style="padding: 20px; display: flex; flex-direction: column; gap: 12px;">
        <div v-for="n in 4" :key="n" style="display: grid; grid-template-columns: 2fr 3fr 1fr 1fr; gap: 12px; align-items: center;">
          <span class="skeleton-box" style="height: 14px; width: 80%;"></span>
          <span class="skeleton-box" style="height: 14px; width: 92%;"></span>
          <span class="skeleton-box" style="height: 20px; width: 64px; border-radius: 99px;"></span>
          <span class="skeleton-box" style="height: 14px; width: 70%;"></span>
        </div>
      </div>
      <div v-else-if="notifications.length === 0" class="empty-state">
        <Bell :size="36" class="empty-icon" />
        <p>Chưa có thông báo nào trong hệ thống.</p>
      </div>
      <div v-else class="table-scroll">
        <table class="notif-table">
          <thead>
            <tr>
              <th style="width: 24%">Tiêu đề</th>
              <th>Nội dung</th>
              <th style="width: 140px">Trạng thái</th>
              <th style="width: 155px">Ngày tạo</th>
              <th style="width: 100px; text-align: right">Thao tác</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="item in notifications" :key="item.id">
              <td class="font-semibold">{{ item.title }}</td>
              <td class="msg-cell">{{ item.message }}</td>
              <td>
                <div style="display: inline-flex; align-items: center; gap: 8px;">
                  <SwitchToggle
                    :model-value="item.is_active"
                    @update:model-value="(val: boolean) => handleToggleActive(item, val)"
                  />
                  <span style="font-size: 12px; font-weight: 500;" :style="{ color: item.is_active ? 'var(--ok)' : 'var(--mut)' }">
                    {{ item.is_active ? 'Đang hiện' : 'Đang ẩn' }}
                  </span>
                </div>
              </td>
              <td class="text-muted">{{ formatDate(item.created_at) }}</td>
              <td class="actions-cell">
                <button
                  type="button"
                  class="icon-btn"
                  title="Chỉnh sửa"
                  @click="openEditModal(item)"
                >
                  <Pencil :size="15" />
                </button>
                <button
                  type="button"
                  class="icon-btn danger"
                  title="Xóa"
                  @click="deletingItem = item"
                >
                  <Trash2 :size="15" />
                </button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <BaseModal
      v-model="showFormModal"
      :title="editingId != null ? 'Chỉnh sửa thông báo' : 'Tạo thông báo mới'"
      :prevent-close="saving"
      :dirty="isModalDirty"
    >
      <form id="notificationForm" class="form-stack" novalidate @submit.prevent="handleSave">
        <div v-if="formError" class="alert alert-error" role="alert" style="margin-bottom: 0;">
          {{ formError }}
        </div>
        <label class="field">
          <span>Tiêu đề <b class="req">*</b></span>
          <input
            v-model="formTitle"
            type="text"
            maxlength="200"
            :class="{ 'is-dirty-input': notifDirtyMap.title }"
            placeholder="Ví dụ: Cập nhật quán ăn mới tại Gia Lâm..."
            required
          />
        </label>
        <label class="field">
          <span>Nội dung <b class="req">*</b></span>
          <textarea
            v-model="formMessage"
            rows="4"
            maxlength="1000"
            :class="{ 'is-dirty-input': notifDirtyMap.message }"
            placeholder="Nhập nội dung thông báo gửi tới người dùng..."
            required
          ></textarea>
          <small class="char-count">{{ formMessage.length }}/1000</small>
        </label>
        <div class="toggle-row">
          <span>Kích hoạt hiển thị ngay trên ứng dụng</span>
          <SwitchToggle v-model="formActive" />
        </div>
        <div v-if="notifChangedLabels.length > 0" class="dirty-summary-bar">
          <b>Chưa lưu ({{ notifChangedLabels.length }}):</b> {{ notifChangedLabels.join(', ') }}
        </div>
      </form>
      <template #footer="{ close }">
        <button type="button" class="btn btn-outline" :disabled="saving" @click="close">Hủy</button>
        <button type="submit" form="notificationForm" class="btn btn-primary" :disabled="saving">
          {{ saving ? 'Đang lưu...' : (editingId != null ? 'Lưu thay đổi' : 'Phát thông báo') }}
        </button>
      </template>
    </BaseModal>

    <ConfirmDialog
      :model-value="deletingItem != null"
      title="Xóa thông báo?"
      :message="`Bạn có chắc chắn muốn xóa vĩnh viễn thông báo '${deletingItem?.title || ''}'?`"
      confirm-text="Xóa"
      danger
      @update:model-value="(val: boolean) => { if (!val) deletingItem = null; }"
      @cancel="deletingItem = null"
      @confirm="confirmDelete"
    />
  </section>
</template>

<style scoped>
.notif-tab { display: flex; flex-direction: column; gap: 16px; }
.table-card { background: #fff; border: 1px solid #e2e8f0; border-radius: 14px; overflow: hidden; }
.table-scroll { width: 100%; overflow-x: auto; }
.notif-table { width: 100%; table-layout: fixed; min-width: 720px; border-collapse: collapse; font-size: 13.5px; }
.notif-table th { text-align: left; padding: 12px 14px; background: #f8fafc; color: #475569; font-weight: 700; border-bottom: 1px solid #e2e8f0; }
.notif-table td { padding: 12px 14px; border-bottom: 1px solid #f1f5f9; vertical-align: top; color: #0f172a; }
.font-semibold { font-weight: 700; }
.msg-cell { color: #334155; white-space: pre-wrap; word-break: break-word; }
.text-muted { color: #64748b; font-size: 12.5px; }
.actions-cell { display: flex; justify-content: flex-end; gap: 6px; }
.icon-btn { border: 1px solid #e2e8f0; background: #fff; border-radius: 8px; padding: 6px; cursor: pointer; color: #334155; }
.icon-btn:hover { background: #f8fafc; }
.icon-btn.danger { color: #dc2626; }
.icon-btn.danger:hover { background: #fef2f2; border-color: #fecaca; }
.empty-state { padding: 48px 20px; text-align: center; color: #64748b; display: flex; flex-direction: column; align-items: center; gap: 8px; }
.empty-icon { color: #94a3b8; }
.form-stack { display: flex; flex-direction: column; gap: 14px; }
.field { display: flex; flex-direction: column; gap: 6px; font-size: 13.5px; font-weight: 600; color: #1e293b; }
.field input, .field textarea { border: 1px solid #cbd5e1; border-radius: 10px; padding: 9px 12px; font-size: 14px; font-family: inherit; }
.req { color: #dc2626; }
.char-count { align-self: flex-end; color: #64748b; font-weight: 500; font-size: 12px; }
.toggle-row { display: flex; align-items: center; justify-content: space-between; font-size: 13.5px; font-weight: 600; color: #334155; }
</style>
