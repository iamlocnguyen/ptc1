/**
 * Narrow ISP domain API factories built on top of HttpClient (DIP).
 */
import type {
  AdminUser,
  BehaviorStatistics,
  RoleLoginResponse,
  SystemStats,
} from "../../types";
import type { HttpClient } from "./http";

export interface AuthApiPort {
  loginAdmin(data: { email: string; password: string }): Promise<RoleLoginResponse>;
  logoutSession(): Promise<{ message: string; revoked: boolean }>;
  getSessionMe(): Promise<{ role: string; id: number; email: string; full_name?: string | null }>;
}

export interface AdminStatsApiPort {
  getAdminStats(): Promise<SystemStats>;
  getBehaviorStats(): Promise<BehaviorStatistics>;
}

export interface AdminUsersApiPort {
  getAdminUsers(): Promise<AdminUser[]>;
  updateUserStatus(userId: number, status: "ACTIVE" | "INACTIVE" | "BANNED"): Promise<AdminUser>;
  deleteUserAsAdmin(userId: number): Promise<{ message: string; user_id: number }>;
}

export function createAuthApi(client: HttpClient): AuthApiPort {
  return {
    async loginAdmin(data: { email: string; password: string }): Promise<RoleLoginResponse> {
      const res = await client.request<Record<string, unknown>>("/auth/admin/login", {
        method: "POST",
        body: JSON.stringify(data),
      });
      const sid = String(res.session_id || res.access_token || "");
      return {
        role: String(res.role || "admin"),
        ...((res.data as Record<string, unknown>) || {}),
        session_id: sid,
        access_token: sid,
      } as RoleLoginResponse;
    },
    async logoutSession(): Promise<{ message: string; revoked: boolean }> {
      return client.request<{ message: string; revoked: boolean }>("/auth/logout", {
        method: "POST",
      });
    },
    async getSessionMe(): Promise<{ role: string; id: number; email: string; full_name?: string | null }> {
      return client.request<{ role: string; id: number; email: string; full_name?: string | null }>("/auth/me");
    },
  };
}

export function createAdminStatsApi(client: HttpClient): AdminStatsApiPort {
  return {
    getAdminStats: () => client.request<SystemStats>("/admin/statistics/overview"),
    getBehaviorStats: () => client.request<BehaviorStatistics>("/admin/statistics/behavior"),
  };
}

export function createAdminUsersApi(client: HttpClient): AdminUsersApiPort {
  return {
    getAdminUsers: () => client.request<AdminUser[]>("/admin/users"),
    updateUserStatus: (userId: number, status: "ACTIVE" | "INACTIVE" | "BANNED") =>
      client.request<AdminUser>(`/admin/users/${userId}/status`, {
        method: "PATCH",
        body: JSON.stringify({ status }),
      }),
    deleteUserAsAdmin: (userId: number) =>
      client.request<{ message: string; user_id: number }>(`/admin/users/${userId}`, {
        method: "DELETE",
      }),
  };
}
