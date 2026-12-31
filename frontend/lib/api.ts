/** One place for every HTTP call: the token, refreshing it, time limits and errors. */

import type { Session } from "./types";

const API_BASE = "/api/v1";
const REQUEST_TIMEOUT_MS = 70_000; // A sleeping free Render server can take about a minute.
const APP_HEADER = { "X-Requested-With": "theekho" };

let accessToken: string | null = null;
let refreshInProgress: Promise<Session | null> | null = null;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

export function setAccessToken(token: string | null) {
  accessToken = token;
}

async function send(path: string, options: RequestInit): Promise<Response> {
  const headers = new Headers(options.headers);
  headers.set("X-Requested-With", APP_HEADER["X-Requested-With"]);
  if (accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  try {
    return await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      credentials: "same-origin",
      signal: AbortSignal.timeout(REQUEST_TIMEOUT_MS),
    });
  } catch {
    throw new ApiError("We could not reach the server. Check your internet and try again.", 0);
  }
}

async function readBody<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (response.ok && body) return body.data as T;
  const message = body?.error?.message ?? "The server is waking up. Try again in a minute.";
  throw new ApiError(message, response.status, body?.error?.fields);
}

/** Several requests can fail at once, but the refresh cookie works only once. */
export function refreshSession(): Promise<Session | null> {
  refreshInProgress ??= send("/auth/refresh", { method: "POST" })
    .then((response) => {
      if (response.status === 401) return null;
      return readBody<Session>(response);
    })
    .then((session) => {
      accessToken = session?.access_token ?? null;
      return session;
    })
    .finally(() => {
      refreshInProgress = null;
    });
  return refreshInProgress;
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  let response = await send(path, options);
  if (response.status === 401 && accessToken && (await refreshSession())) {
    response = await send(path, options);
  }
  return readBody<T>(response);
}

function withJson(method: string, body?: unknown): RequestInit {
  if (body === undefined) return { method };
  return {
    method,
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) => request<T>(path, withJson("POST", body)),
  put: <T>(path: string, body?: unknown) => request<T>(path, withJson("PUT", body)),
  patch: <T>(path: string, body?: unknown) => request<T>(path, withJson("PATCH", body)),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
  sendForm: <T>(path: string, form: FormData) => request<T>(path, { method: "POST", body: form }),
  upload: <T>(path: string, field: string, file: File) => {
    const form = new FormData();
    form.append(field, file);
    return request<T>(path, { method: "POST", body: form });
  },
  file: async (path: string): Promise<Blob> => {
    const response = await send(path, {});
    if (!response.ok) return readBody<Blob>(response);
    return response.blob();
  },
};

export function messageOf(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Please try again.";
}
