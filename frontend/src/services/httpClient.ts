import axios, { AxiosError, InternalAxiosRequestConfig } from "axios";

const env = (
  import.meta as unknown as { env?: Record<string, string | undefined> }
).env;

const API_ORIGIN = (env?.VITE_API_BASE_URL ?? "").trim().replace(/\/+$/, "");
export const API_V1_BASE_URL = `${API_ORIGIN}/api/v1`;

let inMemoryAccessToken: string | null = null;
let activeRefreshPromise: Promise<string | null> | null = null;

type RetriableConfig = InternalAxiosRequestConfig & { _retry?: boolean };

export const httpClient = axios.create({
  baseURL: API_V1_BASE_URL,
  timeout: 12000,
  withCredentials: true,
});

// Return the current in-memory JWT access token.
export function getAccessToken(): string | null {
  return inMemoryAccessToken;
}

// Store or clear the in-memory JWT access token.
export function setAccessToken(token: string | null): void {
  inMemoryAccessToken = token;
}

// Build a WebSocket URL for the FastAPI /api/v1/ws endpoint.
export function buildWebSocketUrl(token: string): string {
  if (API_ORIGIN) {
    const wsOrigin = API_ORIGIN.replace(/^http:/i, "ws:").replace(
      /^https:/i,
      "wss:"
    );
    return `${wsOrigin}/api/v1/ws?token=${encodeURIComponent(token)}`;
  }
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  return `${protocol}//${window.location.host}/api/v1/ws?token=${encodeURIComponent(token)}`;
}

// Request a fresh access token using the httpOnly refresh cookie.
export async function refreshAccessToken(): Promise<string | null> {
  if (activeRefreshPromise) {
    return activeRefreshPromise;
  }

  activeRefreshPromise = axios
    .post(
      `${API_V1_BASE_URL}/auth/refresh`,
      {},
      { withCredentials: true, timeout: 10000 }
    )
    .then((res) => {
      const token =
        res.data?.data?.accessToken ?? res.data?.accessToken ?? null;
      inMemoryAccessToken = typeof token === "string" ? token : null;
      return inMemoryAccessToken;
    })
    .catch(() => {
      inMemoryAccessToken = null;
      return null;
    })
    .finally(() => {
      activeRefreshPromise = null;
    });

  return activeRefreshPromise;
}

httpClient.interceptors.request.use((config) => {
  if (inMemoryAccessToken) {
    config.headers = config.headers ?? {};
    config.headers.Authorization = `Bearer ${inMemoryAccessToken}`;
  }
  return config;
});

httpClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError) => {
    const originalRequest = error.config as RetriableConfig | undefined;
    const url = originalRequest?.url ?? "";
    const isAuthEndpoint =
      url.includes("/auth/login") ||
      url.includes("/auth/register") ||
      url.includes("/auth/refresh");

    if (
      error.response?.status === 401 &&
      originalRequest &&
      !originalRequest._retry &&
      !originalRequest.signal?.aborted &&
      !isAuthEndpoint
    ) {
      originalRequest._retry = true;
      const newToken = await refreshAccessToken();
      if (newToken) {
        originalRequest.headers = originalRequest.headers ?? {};
        originalRequest.headers.Authorization = `Bearer ${newToken}`;
        return httpClient(originalRequest);
      }
    }
    return Promise.reject(error);
  }
);

// Extract the payload from a standard FastAPI { success, data } envelope.
export function unwrapEnvelope<T>(payload: unknown): T {
  if (payload && typeof payload === "object" && "data" in payload) {
    return (payload as { data: T }).data;
  }
  return payload as T;
}

// Check whether an error was caused by an AbortSignal cancellation.
export function isRequestCancelled(err: unknown): boolean {
  if (axios.isCancel(err)) return true;
  if (axios.isAxiosError(err) && err.code === "ERR_CANCELED") return true;
  if (err instanceof Error && err.name === "AbortError") return true;
  return false;
}

// Extract a human-readable error message from an Axios or API error response.
export function extractApiError(
  err: unknown,
  fallback = "Request failed. Please try again."
): string {
  if (axios.isAxiosError(err)) {
    const data = err.response?.data as
      | {
          error?: { message?: string };
          detail?: string | Array<{ msg?: string }>;
          message?: string;
        }
      | undefined;

    if (data?.error?.message) return data.error.message;
    if (typeof data?.detail === "string") return data.detail;
    if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
      return data.detail[0].msg;
    }
    if (data?.message) return data.message;
    if (err.message) return err.message;
  }
  if (err instanceof Error && err.message) {
    return err.message;
  }
  return fallback;
}
