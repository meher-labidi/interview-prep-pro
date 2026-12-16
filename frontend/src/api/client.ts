/**
 * Small fetch wrapper for the Django API.
 *
 * - Same-origin requests with the HttpOnly session cookie (no tokens are kept in JavaScript).
 * - Sends the CSRF token (X-CSRFToken) on every write request, and retries once if it expired.
 * - Turns every failure into an ApiError with a message that is safe to show to the user.
 */

export class ApiError extends Error {
  status: number;
  fields: Record<string, string[]>;

  constructor(status: number, message: string, fields: Record<string, string[]> = {}) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.fields = fields;
  }
}

type Json = Record<string, unknown> | unknown[];

interface RequestOptions {
  method?: "GET" | "POST" | "PATCH" | "DELETE";
  json?: Json;
  form?: FormData;
  signal?: AbortSignal;
}

let onUnauthorized: (() => void) | null = null;

/** Called when the server says the session is gone, so the app can send the user to the login page. */
export function setUnauthorizedHandler(handler: (() => void) | null): void {
  onUnauthorized = handler;
}

function readCookie(name: string): string {
  const match = document.cookie.split("; ").find((row) => row.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.slice(name.length + 1)) : "";
}

/** Loads the CSRF cookie (the /me/ endpoint sets it) and returns the current user payload. */
export async function fetchMe(): Promise<{ user: import("./types").User | null }> {
  return request("/api/auth/me/");
}

function messageForStatus(status: number): string {
  if (status === 429) return "Too many requests. Please wait a moment and try again.";
  if (status === 413) return "The file is too large.";
  if (status >= 500) return "The server had a problem. Please try again.";
  return "Something went wrong. Please try again.";
}

async function parseError(response: Response): Promise<ApiError> {
  let detail = "";
  let fields: Record<string, string[]> = {};
  try {
    const data = (await response.json()) as { detail?: unknown; fields?: Record<string, string[]> };
    if (typeof data.detail === "string") detail = data.detail;
    if (data.fields && typeof data.fields === "object") fields = data.fields;
  } catch {
    // not JSON (for example a proxy error page): fall back to a generic message
  }
  return new ApiError(response.status, detail || messageForStatus(response.status), fields);
}

async function request<T>(path: string, options: RequestOptions = {}, retried = false): Promise<T> {
  const method = options.method ?? "GET";
  const headers: Record<string, string> = { Accept: "application/json" };
  let body: BodyInit | undefined;

  if (options.form) {
    body = options.form; // the browser sets the multipart boundary itself
  } else if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(options.json);
  }
  if (method !== "GET") {
    headers["X-CSRFToken"] = readCookie("csrftoken");
  }

  let response: Response;
  try {
    response = await fetch(path, { method, headers, body, credentials: "same-origin", signal: options.signal });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") throw error;
    throw new ApiError(0, "Can't reach the server. Check your connection and try again.");
  }

  if (response.ok) {
    if (response.status === 204) return undefined as T;
    return (await response.json()) as T;
  }

  const error = await parseError(response);

  // The CSRF token can be missing or stale (for example after the session expired): fetch a fresh one once.
  if (response.status === 403 && /csrf/i.test(error.message) && !retried) {
    await request("/api/auth/me/", {}, true);
    return request<T>(path, options, true);
  }
  if (response.status === 403 && /credentials were not provided/i.test(error.message)) {
    onUnauthorized?.();
    throw new ApiError(401, "Your session has expired. Please log in again.");
  }
  throw error;
}

export const api = {
  get: <T>(path: string, signal?: AbortSignal) => request<T>(path, { signal }),
  post: <T>(path: string, json?: Json) => request<T>(path, { method: "POST", json: json ?? {} }),
  patch: <T>(path: string, json: Json) => request<T>(path, { method: "PATCH", json }),
  delete: <T>(path: string) => request<T>(path, { method: "DELETE" }),
  upload: <T>(path: string, form: FormData) => request<T>(path, { method: "POST", form }),
};
