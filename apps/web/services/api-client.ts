import { backendUrl } from "@/lib/config";
import type { AuthResponse } from "@/types/api";

export class ApiError extends Error {
  constructor(message: string, public status: number) {
    super(message);
  }
}

const tokenKeys = { access: "access_token", refresh: "refresh_token" };
let refreshPromise: Promise<boolean> | null = null;

export function storeSession(session: AuthResponse): void {
  localStorage.setItem(tokenKeys.access, session.access_token);
  localStorage.setItem(tokenKeys.refresh, session.refresh_token);
}

export function clearSession(): void {
  localStorage.removeItem(tokenKeys.access);
  localStorage.removeItem(tokenKeys.refresh);
}

export function hasSession(): boolean {
  return typeof window !== "undefined" && Boolean(localStorage.getItem(tokenKeys.access));
}

async function parseError(response: Response): Promise<string> {
  try {
    const body = await response.json();
    if (typeof body.error?.message === "string") return body.error.message;
    if (typeof body.detail === "string") return body.detail;
    if (Array.isArray(body.detail)) {
      return body.detail
        .map((item: { msg?: unknown }) =>
          typeof item?.msg === "string" ? item.msg : "Invalid request",
        )
        .join("; ");
    }
    return "Request failed";
  } catch {
    return "Request failed";
  }
}

async function performRefresh(): Promise<boolean> {
  const refreshToken = localStorage.getItem(tokenKeys.refresh);
  if (!refreshToken) return false;
  let response: Response;
  try {
    response = await fetch(`${backendUrl}/api/v1/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
  } catch {
    return false;
  }
  if (!response.ok) {
    clearSession();
    return false;
  }
  storeSession((await response.json()) as AuthResponse);
  return true;
}

function refreshSession(): Promise<boolean> {
  refreshPromise ??= performRefresh().finally(() => {
    refreshPromise = null;
  });
  return refreshPromise;
}

export async function api<T>(
  path: string,
  options: RequestInit = {},
  retry = true,
): Promise<T> {
  const accessToken =
    typeof window !== "undefined" ? localStorage.getItem(tokenKeys.access) : null;
  const headers = new Headers(options.headers);
  if (options.body && !(options.body instanceof FormData)) headers.set("Content-Type", "application/json");
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  const response = await fetch(`${backendUrl}/api/v1${path}`, {
    ...options,
    headers,
  });
  if (response.status === 401 && retry && typeof window !== "undefined" && (await refreshSession())) {
    return api<T>(path, options, false);
  }
  if (!response.ok) throw new ApiError(await parseError(response), response.status);
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export async function logout(): Promise<void> {
  const refreshToken = localStorage.getItem(tokenKeys.refresh);
  try {
    await api<void>("/auth/logout", {
      method: "POST",
      body: JSON.stringify({ refresh_token: refreshToken }),
    });
  } finally {
    clearSession();
  }
}

export async function downloadApi(path: string, fileName: string): Promise<void> {
  const accessToken = localStorage.getItem(tokenKeys.access);
  const response = await fetch(`${backendUrl}/api/v1${path}`, {
    headers: accessToken ? { Authorization: `Bearer ${accessToken}` } : {},
  });
  if (!response.ok) throw new ApiError(await parseError(response), response.status);
  const url = URL.createObjectURL(await response.blob());
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = fileName;
  anchor.click();
  URL.revokeObjectURL(url);
}
