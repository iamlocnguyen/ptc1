/**
 * DIP/SRP HTTP transport abstraction for the Web Admin API client.
 */

import { ApiError, getErrorMessage, isApiStatus } from "../../types/errors.ts";

export { ApiError, getErrorMessage, isApiStatus };

export interface HttpClient {
  request<T>(path: string, options?: RequestInit): Promise<T>;
}

export interface HttpClientConfig {
  baseUrl?: string;
  fetchImpl?: typeof fetch;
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

      const response = await fetchFn(url, {
        ...options,
        headers,
      });

      if (!response.ok) {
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
