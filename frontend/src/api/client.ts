/**
 * REST-клиент DashBoard-WEB: fetch + cookie-сессия (HttpOnly cookie 'dw_session').
 * В dev-режиме Vite проксирует /api на backend (см. vite.config.ts).
 */

export class ApiError extends Error {
  status: number;

  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const resp = await fetch(path, {
    credentials: 'include',
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers ?? {}),
    },
    ...options,
  });

  const text = await resp.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = null;
    }
  }

  if (!resp.ok) {
    const detail =
      body && typeof body === 'object' && 'detail' in (body as Record<string, unknown>)
        ? (body as Record<string, unknown>).detail
        : `HTTP ${resp.status}`;
    const message = typeof detail === 'string' ? detail : JSON.stringify(detail);
    throw new ApiError(message, resp.status);
  }

  return body as T;
}

export const apiGet = <T,>(path: string): Promise<T> => request<T>(path);

export const apiPost = <T,>(path: string, data?: unknown): Promise<T> =>
  request<T>(path, { method: 'POST', body: data === undefined ? undefined : JSON.stringify(data) });

export const apiPut = <T,>(path: string, data: unknown): Promise<T> =>
  request<T>(path, { method: 'PUT', body: JSON.stringify(data) });

export const apiDelete = <T,>(path: string): Promise<T> => request<T>(path, { method: 'DELETE' });
