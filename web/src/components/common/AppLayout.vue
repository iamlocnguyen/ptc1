<script setup lang="ts">
import { BRAND_NAME } from '../../constants/app';

import type { RoleLoginResponse } from '../../types';
import {
  Home,
  Store,
  Utensils,
  Salad,
  Tags,
  Users,
  CloudSun,
  AlertTriangle,
  MessageSquare,
  Bell,
  LogOut,
} from 'lucide-vue-next';
import ToastNotification from './ToastNotification.vue';

withDefaults(
  defineProps<{
    currentTab: string;
    admin?: RoleLoginResponse | null;
    restaurantCount?: number;
    dishCount?: number;
    ingredientCount?: number;
    tagCount?: number;
    userCount?: number;
    weatherCount?: number;
    reportCount?: number;
    flaggedReportCount?: number;
    notificationCount?: number;
  }>(),
  {
    admin: null,
    restaurantCount: undefined,
    ingredientCount: undefined,
    tagCount: undefined,
    userCount: undefined,
    weatherCount: undefined,
    reportCount: undefined,
    flaggedReportCount: undefined,
    notificationCount: undefined,
  }
);

const emit = defineEmits<{
  (e: 'update:currentTab', tab: string): void;
  (e: 'logout'): void;
}>();

function onTabClick(tab: string) {
  emit('update:currentTab', tab);
}
</script>

<template>
  <div class="app">
    <!-- Sidebar / Topbar (<860px) -->
    <aside>
      <div class="brand">
        <div class="logo">P</div>
        <div class="brand-text">
          <b>{{ BRAND_NAME }}</b>
          <small>Quản trị hệ thống</small>
        </div>
      </div>

      <nav>
        <button
          type="button"
          class="nav-btn"
          :class="{ on: currentTab === 'dashboard' }"
          @click="onTabClick('dashboard')"
        >
          <Home class="nav-icon" />
          <span>Tổng quan</span>
        </button>

        <div class="nav-group-label">Dữ liệu ẩm thực</div>

        <button
          type="button"
          class="nav-btn"
          :class="{ on: currentTab === 'restaurants' }"
          @click="onTabClick('restaurants')"
        >
          <Store class="nav-icon" />
          <span>Cơ sở quán ăn</span>
          <em v-if="restaurantCount != null">{{ restaurantCount }}</em>
        </button>

        <button
          type="button"
          class="nav-btn"
          :class="{ on: currentTab === 'menus' }"
          @click="onTabClick('menus')"
        >
          <Utensils class="nav-icon" />
          <span>Thực đơn món ăn</span>
          <em v-if="dishCount != null">{{ dishCount }}</em>
        </button>

        <button
          type="button"
          class="nav-btn"
          :class="{ on: currentTab === 'ingredients' }"
          @click="onTabClick('ingredients')"
        >
          <Salad class="nav-icon" />
          <span>Nguyên liệu &amp; Dị ứng</span>
          <em v-if="ingredientCount != null">{{ ingredientCount }}</em>
        </button>

        <button
          type="button"
          class="nav-btn"
          :class="{ on: currentTab === 'tags' }"
          @click="onTabClick('tags')"
        >
          <Tags class="nav-icon" />
          <span>Tag &amp; Từ khóa</span>
          <em v-if="tagCount != null">{{ tagCount }}</em>
        </button>

        <div class="nav-group-label">Gợi ý thông minh</div>

        <button
          type="button"
          class="nav-btn"
          :class="{ on: currentTab === 'weather_rules' }"
          @click="onTabClick('weather_rules')"
        >
          <CloudSun class="nav-icon" />
          <span>Gợi ý &amp; Thời tiết</span>
          <em v-if="weatherCount != null">{{ weatherCount }}</em>
        </button>

        <div class="nav-group-label">Cộng đồng &amp; Vận hành</div>

        <button
          type="button"
          class="nav-btn"
          :class="{ on: currentTab === 'accounts' }"
          @click="onTabClick('accounts')"
        >
          <Users class="nav-icon" />
          <span>Người dùng</span>
          <em v-if="userCount != null">{{ userCount }}</em>
        </button>

        <button
          type="button"
          class="nav-btn"
          :class="{ on: currentTab === 'reports' }"
          @click="onTabClick('reports')"
        >
          <AlertTriangle class="nav-icon" :class="{ 'text-danger': (flaggedReportCount ?? 0) > 0 }" />
          <span>Báo cáo quán</span>
          <em v-if="reportCount != null && reportCount > 0" :class="{ 'badge-flagged': (flaggedReportCount ?? 0) > 0 }">{{ reportCount }}</em>
        </button>

        <button
          type="button"
          class="nav-btn"
          :class="{ on: currentTab === 'reviews' }"
          @click="onTabClick('reviews')"
        >
          <MessageSquare class="nav-icon" />
          <span>Đánh giá</span>
        </button>

        <button
          type="button"
          class="nav-btn"
          :class="{ on: currentTab === 'notifications' }"
          @click="onTabClick('notifications')"
        >
          <Bell class="nav-icon" />
          <span>Thông báo App</span>
          <em v-if="notificationCount != null && notificationCount > 0">{{ notificationCount }}</em>
        </button>
      </nav>

      <!-- Admin Session Info & Controls -->
      <div class="me">
        <div class="av">
          {{ (admin?.full_name || admin?.email || 'A').charAt(0).toUpperCase() }}
        </div>
        <div class="me-info">
          <span class="me-name" :title="admin?.full_name || admin?.email || 'Admin'">
            {{ admin?.full_name || admin?.email || 'Admin' }}
          </span>
          <span class="me-role">Quản trị viên</span>
        </div>

        <button
          type="button"
          class="tb"
          aria-label="Đăng xuất"
          title="Đăng xuất"
          @click="emit('logout')"
        >
          <LogOut class="tb-icon" />
        </button>
      </div>
    </aside>

    <!-- Main Content Area -->
    <main>
      <slot />
    </main>

    <!-- Global Toast Container -->
    <ToastNotification />
  </div>
</template>

<style scoped>
.app {
  display: grid;
  grid-template-columns: 232px minmax(0, 1fr);
  height: 100vh;
  max-height: 100vh;
  overflow: hidden;
  background: var(--bg);
  color: var(--ink);
}

aside {
  background: var(--card);
  border-right: 1px solid var(--line);
  padding: 18px 12px;
  height: 100vh;
  display: flex;
  flex-direction: column;
  gap: 4px;
  z-index: 10;
  overflow-y: auto;
}

.brand {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 4px 8px 18px;
}

.logo {
  width: 34px;
  height: 34px;
  border-radius: 9px;
  background: var(--pri);
  color: #fff;
  display: grid;
  place-items: center;
  font-weight: 700;
  font-size: 16px;
  flex: none;
}

.brand-text b {
  display: block;
  line-height: 1.2;
  color: var(--ink);
  font-size: 15px;
}

.brand-text small {
  color: var(--mut);
  font-size: 12px;
}

nav {
  display: flex;
  flex-direction: column;
  gap: 3px;
}

.nav-group-label {
  font-size: 10.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: var(--mut);
  opacity: 0.8;
  padding: 10px 10px 3px;
  user-select: none;
}

.nav-btn {
  display: flex;
  gap: 10px;
  align-items: center;
  padding: 9px 10px;
  border-radius: 8px;
  color: var(--mut);
  text-decoration: none;
  font-weight: 500;
  border: 1px solid transparent;
  background: none;
  width: 100%;
  text-align: left;
  font-size: 13.5px;
  transition: transform var(--duration-instant, 100ms) var(--ease-out-cubic, cubic-bezier(0.33, 1, 0.68, 1)),
              background-color var(--duration-fast, 150ms) var(--ease-out-cubic, cubic-bezier(0.33, 1, 0.68, 1)),
              color var(--duration-fast, 150ms) var(--ease-out-cubic, cubic-bezier(0.33, 1, 0.68, 1));
}

.nav-btn:hover {
  background: var(--bg);
  color: var(--ink);
  transform: translate3d(2px, 0, 0);
}

.nav-btn:active {
  transform: scale3d(0.98, 0.98, 1);
}

.nav-btn.on {
  background: var(--pri-s);
  color: var(--pri);
  font-weight: 600;
  transform: none;
}

.nav-btn em {
  margin-left: auto;
  font-style: normal;
  font-size: 11.5px;
  background: var(--bg);
  color: var(--mut);
  padding: 1px 7px;
  border-radius: 99px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}

.nav-btn em.badge-flagged {
  background: #FFE4E6;
  color: #E11D48;
  font-weight: 700;
  border: 1px solid #FDA4AF;
}

.nav-icon.text-danger {
  color: #E11D48;
}

.nav-btn.on em {
  background: var(--card);
  color: var(--pri);
}

.nav-icon {
  width: 17px;
  height: 17px;
  flex: none;
}

.me {
  margin-top: auto;
  display: flex;
  gap: 8px;
  align-items: center;
  padding: 12px 6px 4px;
  border-top: 1px solid var(--line);
}

.av {
  width: 32px;
  height: 32px;
  border-radius: 50%;
  background: var(--pri-s);
  color: var(--pri);
  display: grid;
  place-items: center;
  font-weight: 600;
  font-size: 13px;
  flex: none;
}

.me-info {
  min-width: 0;
  flex: 1;
}

.me-name {
  display: block;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-weight: 600;
  color: var(--ink);
  font-size: 12.5px;
}

.me-role {
  display: block;
  color: var(--mut);
  font-size: 11.5px;
}

.tb {
  border: 1px solid var(--line);
  background: none;
  border-radius: 8px;
  padding: 6px;
  color: var(--mut);
  display: grid;
  place-items: center;
  flex: none;
  cursor: pointer;
  min-width: 34px;
  min-height: 34px;
  transition: all 0.15s ease;
}

.tb:hover {
  background: var(--bg);
  color: var(--ink);
  border-color: var(--pri);
}

.tb-icon {
  width: 15px;
  height: 15px;
}

main {
  padding: 18px 24px 20px;
  min-width: 0;
  max-width: 100%;
  width: 100%;
  height: 100vh;
  overflow-y: auto;
  box-sizing: border-box;
}

@media (max-width: 860px) {
  .app {
    grid-template-columns: minmax(0, 1fr);
    height: auto;
    max-height: none;
    overflow: visible;
  }
  main {
    height: auto;
    overflow: visible;
    padding: 16px 14px 36px;
  }
  aside {
    position: static;
    height: auto;
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    grid-template-areas:
      'brand me'
      'nav nav';
    gap: 10px 12px;
    padding: 10px 14px;
    align-items: center;
    border-right: none;
    border-bottom: 1px solid var(--line);
    overflow: visible;
  }
  .brand {
    grid-area: brand;
    padding: 0;
    min-width: 0;
  }
  .me {
    grid-area: me;
    margin-top: 0;
    padding: 0;
    border-top: none;
    gap: 8px;
    flex-shrink: 0;
  }
  .me-info,
  .brand-text small,
  .nav-btn em,
  .nav-group-label {
    display: none;
  }
  nav {
    grid-area: nav;
    display: flex;
    flex-direction: row;
    gap: 4px;
    min-width: 0;
    overflow-x: auto;
    padding-bottom: 2px;
  }
  .nav-btn {
    white-space: nowrap;
    width: auto;
    padding: 7px 12px;
  }
}
</style>
