import { useAuthStore } from "./authStore";

const RAW_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000/api/v1";
export const API_BASE_URL = RAW_BASE.replace(/\/+$/, "");

export class ApiClientError extends Error {
  status: number;
  code: string;
  details: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details: Record<string, unknown> = {}) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

let inflightRefresh: Promise<string | null> | null = null;

export async function refreshAccessToken(): Promise<string | null> {
  if (inflightRefresh) {
    return inflightRefresh;
  }
  inflightRefresh = (async () => {
    try {
      const resp = await fetch(`${API_BASE_URL}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: "{}",
      });
      if (!resp.ok) {
        useAuthStore.getState().clearSession();
        return null;
      }
      const data = await resp.json();
      if (data?.access) {
        useAuthStore.getState().setSession(data.access);
        return data.access as string;
      }
      useAuthStore.getState().clearSession();
      return null;
    } catch {
      useAuthStore.getState().clearSession();
      return null;
    } finally {
      inflightRefresh = null;
    }
  })();
  return inflightRefresh;
}

export async function bootstrapSession(): Promise<void> {
  const token = await refreshAccessToken();
  if (!token) {
    useAuthStore.getState().setBootstrapped(true);
    return;
  }
  try {
    const me = await apiFetch<{ id: number; email: string; role: "LEARNER" | "REVIEWER" | "ADMIN"; display_name: string }>("/me");
    useAuthStore.getState().setSession(token, {
      id: me.id,
      email: me.email,
      role: me.role,
      display_name: me.display_name,
    });
  } catch {
    useAuthStore.getState().clearSession();
  }
}

interface RequestOpts {
  method?: string;
  body?: unknown;
  isMultipart?: boolean;
  skipAuthRetry?: boolean;
}

export async function apiFetch<T = unknown>(path: string, opts: RequestOpts = {}): Promise<T> {
  const { method = "GET", body, isMultipart = false, skipAuthRetry = false } = opts;

  const exec = async (token: string | null) => {
    const headers: Record<string, string> = {};
    if (!isMultipart) {
      headers["Content-Type"] = "application/json";
    }
    if (token) {
      headers["Authorization"] = `Bearer ${token}`;
    }
    return fetch(`${API_BASE_URL}${path}`, {
      method,
      credentials: "include",
      headers,
      body:
        body === undefined
          ? undefined
          : isMultipart
            ? (body as FormData)
            : JSON.stringify(body),
    });
  };

  const currentToken = useAuthStore.getState().accessToken;
  let resp = await exec(currentToken);

  if (
    resp.status === 401 &&
    !skipAuthRetry &&
    !path.startsWith("/auth/login") &&
    !path.startsWith("/auth/register") &&
    !path.startsWith("/auth/refresh")
  ) {
    const freshToken = await refreshAccessToken();
    if (freshToken) {
      resp = await exec(freshToken);
    }
  }

  if (resp.status === 204) {
    return undefined as T;
  }

  const contentType = resp.headers.get("content-type") || "";
  if (contentType.includes("application/zip")) {
    if (!resp.ok) {
      throw new ApiClientError(resp.status, "DOWNLOAD_FAILED", "Failed to download archive.");
    }
    return (await resp.blob()) as unknown as T;
  }

  const payload = contentType.includes("application/json") ? await resp.json() : null;
  if (!resp.ok) {
    const errObj = payload?.error;
    throw new ApiClientError(
      resp.status,
      errObj?.code || `HTTP_${resp.status}`,
      errObj?.message || payload?.detail || `Request failed (${resp.status})`,
      errObj?.details || {}
    );
  }
  return payload as T;
}
