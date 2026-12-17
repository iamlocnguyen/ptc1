/**
 * DIP/SRP HTTP transport abstraction for the Web Admin API client.
 */

import { ApiError, getErrorMessage, isApiStatus } from "../../types/errors.ts";

export { ApiError, getErrorMessage, isApiStatus };

export interface HttpClient {
  request<T>(path: string, options?: RequestInit): Promise<T>;
}

export const ADMIN_AUTH_STORAGE_KEY = "ptc1_admin_auth_session";
export const ADMIN_UNAUTHORIZED_EVENT = "ptc1:admin-unauthorized";

export interface HttpClientConfig {
  baseUrl?: string;
  fetchImpl?: typeof fetch;
  getToken?: () => string | null;
  onUnauthorized?: () => void;
}

/**
 * Read the persisted admin session token from localStorage when available.
 */
export function readStoredAdminToken(): string | null {
  if (typeof globalThis === "undefined" || typeof globalThis.localStorage === "undefined") {
    return null;
  }
  try {
    const raw = globalThis.localStorage.getItem(ADMIN_AUTH_STORAGE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Record<string, unknown>;
    if (typeof parsed?.expires_at === "number" && Date.now() > parsed.expires_at) {
      globalThis.localStorage.removeItem(ADMIN_AUTH_STORAGE_KEY);
      return null;
    }
    const token = parsed?.session_id ?? parsed?.access_token;
    return typeof token === "string" && token.trim() ? token.trim() : null;
  } catch {
    return null;
  }
}

function notifyDefaultUnauthorized(): void {
  if (typeof globalThis !== "undefined" && typeof globalThis.dispatchEvent === "function") {
    globalThis.dispatchEvent(new CustomEvent(ADMIN_UNAUTHORIZED_EVENT));
  }
}

export const DEFAULT_API_BASE = "http://localhost:8001/api/v1";

/**
 * Extract a human-readable error message from FastAPI/Pydantic error payloads.
 */
export function extractApiErrorDetail(errJson: unknown, fallback: string): string {
  if (!errJson || typeof errJson !== "object") {
    return fallback;
  }
  const record = errJson as Record<string, unknown>;
  const msg = record.detail ?? record.message;
  if (!msg) {
    return fallback;
  }
  if (typeof msg === "string") {
    return msg;
  }
  if (Array.isArray(msg)) {
    const joined = msg
      .map((entry: unknown) => {
        if (typeof entry === "string") return entry;
        if (entry && typeof entry === "object") {
          const obj = entry as Record<string, unknown>;
          return (obj.msg as string) || (obj.message as string) || "";
        }
        return "";
      })
      .filter(Boolean)
      .join("; ");
    return joined || JSON.stringify(msg);
  }
  if (typeof msg === "object" && "message" in msg && typeof (msg as Record<string, unknown>).message === "string") {
    return (msg as Record<string, unknown>).message as string;
  }
  return JSON.stringify(msg);
}

/**
 * Factory creating an injectable HttpClient (DIP) with automatic JSON headers and error parsing.
 */
export function createHttpClient(config: HttpClientConfig = {}): HttpClient {
  const baseUrl = (config.baseUrl ?? DEFAULT_API_BASE).replace(/\/+$/, "");
  const fetchFn = config.fetchImpl ?? globalThis.fetch;
  const getToken = config.getToken ?? readStoredAdminToken;
  const onUnauthorized = config.onUnauthorized ?? notifyDefaultUnauthorized;

  return {
    async request<T>(path: string, options: RequestInit = {}): Promise<T> {
      if (!path || !path.startsWith("/")) {
        throw new Error(`Invalid API path: "${path}" (must start with "/")`);
      }
      const url = `${baseUrl}${path}`;
      const headers = new Headers(options.headers || {});

      if (!headers.has("Content-Type") && options.body && typeof options.body === "string") {
        headers.set("Content-Type", "application/json");
      }

      if (!headers.has("Authorization") && !path.startsWith("/auth/admin/login")) {
        const token = getToken();
        if (token) {
          headers.set("Authorization", `Bearer ${token}`);
        }
      }

      const response = await fetchFn(url, {
        ...options,
        headers,
      });

      if (!response.ok) {
        if (response.status === 401 && !path.startsWith("/auth/")) {
          onUnauthorized();
        }
        let errorDetail = `Lỗi mạng: ${response.status} ${response.statusText}`;
        let errJson: unknown = null;
        try {
          errJson = await response.json();
          errorDetail = extractApiErrorDetail(errJson, errorDetail);
        } catch {
          // ignore non-JSON error bodies
        }
        throw new ApiError(response.status, errorDetail, errJson);
      }

      if (response.status === 204) {
        return {} as T;
      }

      return response.json() as Promise<T>;
    },
  };
}

export const defaultHttpClient: HttpClient = createHttpClient();
