// Typed client for the backend. All calls go through here; the session token rides along.

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const TOKEN_KEY = "rpa.session";

export class ApiRequestError extends Error {
  constructor(public status: number, public code: string, message: string, public requestId?: string) {
    super(message);
  }
}

export const session = {
  get: () => (typeof window === "undefined" ? null : window.localStorage.getItem(TOKEN_KEY)),
  set: (token: string) => window.localStorage.setItem(TOKEN_KEY, token),
  clear: () => window.localStorage.removeItem(TOKEN_KEY),
};

export async function api<T>(path: string, init?: RequestInit & { json?: unknown }): Promise<T> {
  const token = session.get();
  const headers: Record<string, string> = { ...(init?.headers as Record<string, string>) };
  if (token) headers.authorization = `Bearer ${token}`;
  let body = init?.body;
  if (init?.json !== undefined) {
    headers["content-type"] = "application/json";
    body = JSON.stringify(init.json);
  }
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, { ...init, headers, body });
  } catch {
    throw new ApiRequestError(0, "network_error", "Can't reach the server. It may be waking up; try again in a minute.");
  }
  if (response.status === 401 && typeof window !== "undefined" && !path.startsWith("/v1/auth/login")) {
    session.clear();
    const next = encodeURIComponent(window.location.pathname);
    window.location.replace(`/login?next=${next}`);
  }
  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new ApiRequestError(
      response.status,
      data?.error?.code ?? "http_error",
      data?.error?.message ?? "Something went wrong.",
      data?.error?.request_id,
    );
  }
  return response.json() as Promise<T>;
}

export async function apiBlobUrl(path: string): Promise<string> {
  const response = await fetch(`${API_URL}${path}`, {
    headers: { authorization: `Bearer ${session.get() ?? ""}` },
  });
  if (!response.ok) throw new ApiRequestError(response.status, "http_error", "Could not load the file.");
  return URL.createObjectURL(await response.blob());
}

/** POST that streams back one JSON event per line, calling onEvent as each arrives. */
export async function apiStream(path: string, json: unknown, onEvent: (event: Record<string, unknown>) => void): Promise<void> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method: "POST",
      headers: { "content-type": "application/json", authorization: `Bearer ${session.get() ?? ""}` },
      body: JSON.stringify(json),
    });
  } catch {
    throw new ApiRequestError(0, "network_error", "Can't reach the server. It may be waking up; try again in a minute.");
  }
  if (!response.ok || !response.body) {
    const data = await response.json().catch(() => null);
    throw new ApiRequestError(response.status, data?.error?.code ?? "http_error", data?.error?.message ?? "Something went wrong.");
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let newline: number;
    while ((newline = buffer.indexOf("\n")) >= 0) {
      const line = buffer.slice(0, newline).trim();
      buffer = buffer.slice(newline + 1);
      if (line) onEvent(JSON.parse(line));
    }
  }
  if (buffer.trim()) onEvent(JSON.parse(buffer));
}
