<script setup lang="ts">
import { ref, onMounted, onUnmounted } from 'vue';
import { BRAND_NAME } from './constants/app';
import type { RoleLoginResponse } from './types';
import { api } from './services/api';
import { ADMIN_AUTH_STORAGE_KEY, ADMIN_UNAUTHORIZED_EVENT, isApiStatus } from './services/api/http';
import AdminDashboard from './components/AdminDashboard.vue';
import AdminLogin from './components/AdminLogin.vue';

const currentUser = ref<RoleLoginResponse | null>(null);
const STORAGE_KEY = ADMIN_AUTH_STORAGE_KEY;
// Thời hạn phiên Admin: 8 tiếng (milliseconds)
const ADMIN_SESSION_DURATION_MS = 8 * 60 * 60 * 1000;

function restoreSession() {
  const saved = localStorage.getItem(STORAGE_KEY);
  if (saved) {
    try {
      const user = JSON.parse(saved);
      // Kiểm tra hết hạn phiên 8 tiếng
      if (user?.expires_at && Date.now() > user.expires_at) {
        localStorage.removeItem(STORAGE_KEY);
        currentUser.value = null;
        return;
      }
      if (user?.role === 'admin' && user?.session_id) {
        currentUser.value = user;
        // Verify persisted session against backend so stale/revoked tokens are cleared immediately.
        void api.getSessionMe().then((me) => {
          if (me.role !== 'admin') {
            clearLocalSession();
          }
        }).catch((err: unknown) => {
          if (isApiStatus(err, 401) || isApiStatus(err, 403)) {
            clearLocalSession();
          }
        });
      } else {
        localStorage.removeItem(STORAGE_KEY);
      }
    } catch {
      localStorage.removeItem(STORAGE_KEY);
    }
  }
}

function handleLoginSuccess(user: RoleLoginResponse) {
  const sessionWithExpiry: RoleLoginResponse = {
    ...user,
    expires_at: user.expires_at || (Date.now() + ADMIN_SESSION_DURATION_MS),
  };
  currentUser.value = sessionWithExpiry;
  localStorage.setItem(STORAGE_KEY, JSON.stringify(sessionWithExpiry));
}

function clearLocalSession() {
  currentUser.value = null;
  localStorage.removeItem(STORAGE_KEY);
}

async function handleLogout() {
  try {
    await api.logoutSession();
  } catch {
    // Ignore network/401 errors when revoking an already expired session.
  } finally {
    clearLocalSession();
  }
}

onMounted(() => {
  restoreSession();
  window.addEventListener(ADMIN_UNAUTHORIZED_EVENT, clearLocalSession);
});

onUnmounted(() => {
  window.removeEventListener(ADMIN_UNAUTHORIZED_EVENT, clearLocalSession);
});
</script>

<template>
  <div class="app-layout">
    <!-- Main Workspace: Admin Dashboard (Khi đã đăng nhập) hoặc Admin Login (Khi chưa đăng nhập) -->
    <main class="main-body">
      <Transition mode="out-in" name="fade">
        <AdminDashboard
          v-if="currentUser?.role === 'admin'"
          :admin="currentUser"
          @logout="handleLogout"
        />
        <AdminLogin
          v-else
          @login-success="handleLoginSuccess"
        />
      </Transition>
    </main>

    <!-- Formal Admin Footer -->
    <footer v-if="currentUser?.role !== 'admin'" class="app-footer">
      <div class="container footer-content">
        <div class="footer-left">
          <span class="footer-brand">{{ BRAND_NAME }} Admin Console</span>
          <span class="footer-divider">•</span>
          <span class="footer-copy">Hệ thống Quản trị & Điều hành Dữ liệu Ẩm thực Không gian</span>
        </div>
        <div class="footer-right">
          <span class="footer-meta">FastAPI & PostgreSQL PostGIS</span>
          <span class="footer-divider">•</span>
          <span class="footer-meta">Vue 3.5 Quản Trị</span>
        </div>
      </div>
    </footer>
  </div>
</template>

<style scoped>
.app-layout {
  min-height: 100vh;
  display: flex;
  flex-direction: column;
  background-color: #ffffff;
}

.main-body {
  flex: 1;
}

.app-footer {
  border-top: 1px solid var(--c-border);
  background-color: #ffffff;
  padding: 16px 0;
  margin-top: auto;
}

.footer-content {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
  max-width: 1280px;
  margin: 0 auto;
  padding: 0 24px;
}

.footer-left,
.footer-right {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 0.82rem;
  color: var(--c-text-muted);
}

.footer-brand {
  font-weight: 700;
  color: var(--c-text);
}

.footer-divider {
  color: #d4d4d8;
}

@media (max-width: 640px) {
  .footer-content {
    flex-direction: column;
    align-items: flex-start;
  }
}
</style>
