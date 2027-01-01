/**
 * Pinia store for shared Admin authentication session state (Section 3.3.2).
 */
import { defineStore } from 'pinia';
import { ref, computed } from 'vue';
import type { RoleLoginResponse } from '../types';
import { api } from '../services/api';
import { ADMIN_AUTH_STORAGE_KEY, isApiStatus } from '../services/api/http';

const ADMIN_SESSION_DURATION_MS = 8 * 60 * 60 * 1000;

export const useAdminAuthStore = defineStore('adminAuth', () => {
  const currentUser = ref<RoleLoginResponse | null>(null);
  const isAuthenticated = computed(() => currentUser.value?.role === 'admin');

  /** Clear local session state and persisted token. */
  function clearLocalSession(): void {
    currentUser.value = null;
    localStorage.removeItem(ADMIN_AUTH_STORAGE_KEY);
  }

  /** Restore a persisted admin session and verify it against `/auth/me`. */
  function restoreSession(): void {
    const saved = localStorage.getItem(ADMIN_AUTH_STORAGE_KEY);
    if (!saved) return;
    try {
      const user = JSON.parse(saved) as RoleLoginResponse;
      if (user?.expires_at && Date.now() > user.expires_at) {
        clearLocalSession();
        return;
      }
      if (user?.role === 'admin' && user?.session_id) {
        currentUser.value = user;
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
        clearLocalSession();
      }
    } catch {
      clearLocalSession();
    }
  }

  /** Persist a newly authenticated admin session. */
  function setSession(user: RoleLoginResponse): void {
    const sessionWithExpiry: RoleLoginResponse = {
      ...user,
      expires_at: user.expires_at || (Date.now() + ADMIN_SESSION_DURATION_MS),
    };
    currentUser.value = sessionWithExpiry;
    localStorage.setItem(ADMIN_AUTH_STORAGE_KEY, JSON.stringify(sessionWithExpiry));
  }

  /** Revoke the active session on the backend and clear local storage. */
  async function logout(): Promise<void> {
    try {
      await api.logoutSession();
    } catch {
      // Ignore network/401 errors when revoking an already expired session.
    } finally {
      clearLocalSession();
    }
  }

  return {
    currentUser,
    isAuthenticated,
    restoreSession,
    setSession,
    clearLocalSession,
    logout,
  };
});
