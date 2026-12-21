import Constants from 'expo-constants';

import { getTokens, setTokens } from './tokens';
import type { TokenPair } from './types';

const configured = process.env.EXPO_PUBLIC_API_URL ?? (Constants.expoConfig?.extra?.apiUrl as string | undefined) ?? '';
export const API_ORIGIN = configured.replace(/\/+$/, '').replace(/\/api\/v1$/, '');
const BASE = `${API_ORIGIN}/api/v1`;
const TIMEOUT_MS = 20000;

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

export function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : 'حصلت مشكلة غير متوقعة، جرّب تاني.';
}

let onSessionExpired: (expired: TokenPair | null) => void = () => {};
export function setSessionExpiredHandler(handler: (expired: TokenPair | null) => void): void {
  onSessionExpired = handler;
}

async function send(
  path: string,
  method: string,
  body: unknown,
  accessToken?: string,
  extra?: Record<string, string>,
): Promise<Response> {
  if (!API_ORIGIN) throw new ApiError('عنوان السيرفر مش متظبط في التطبيق.', 0);
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), TIMEOUT_MS);
  try {
    const headers: Record<string, string> = { ...extra, Accept: 'application/json' };
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`;
    return await fetch(`${BASE}${path}`, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
  } catch {
    throw new ApiError('مفيش اتصال بالسيرفر. اتأكد من النت وجرّب تاني.', 0);
  } finally {
    clearTimeout(timer);
  }
}

async function toError(res: Response): Promise<ApiError> {
  let message = '';
  try {
    const data = (await res.json()) as { detail?: unknown };
    if (typeof data.detail === 'string') {
      message = data.detail;
    }
  } catch {
    // body was not JSON
  }
  if (!message) {
    if (res.status === 422) message = 'في بيانات ناقصة أو غير صحيحة.';
    else if (res.status === 403) message = 'الخدمة دي مش متاحة في باقتك الحالية.';
    else if (res.status === 429) message = 'محاولات كتير، استنى شوية وجرّب تاني.';
    else message = 'حصلت مشكلة في السيرفر، جرّب تاني بعد شوية.';
  }
  return new ApiError(message, res.status);
}

// One refresh at a time: the server rotates refresh tokens, so parallel refreshes would log the user out.
let refreshing: Promise<TokenPair | null> | null = null;

function refresh(): Promise<TokenPair | null> {
  refreshing ??= (async () => {
    const tokens = await getTokens();
    if (!tokens) return null;
    const res = await send('/auth/refresh', 'POST', { refresh_token: tokens.refresh_token });
    if (res.ok) {
      const next = (await res.json()) as TokenPair;
      await setTokens(next);
      return next;
    }
    if (res.status >= 400 && res.status < 500 && res.status !== 429) return null;
    throw await toError(res);
  })().finally(() => {
    refreshing = null;
  });
  return refreshing;
}

export async function api<T>(
  path: string,
  options: {
    method?: 'GET' | 'POST' | 'PUT' | 'DELETE';
    body?: unknown;
    auth?: boolean;
    headers?: Record<string, string>;
  } = {},
): Promise<T> {
  const { method = 'GET', body, auth = true, headers } = options;
  const tokens = auth ? await getTokens() : null;
  let res = await send(path, method, body, tokens?.access_token, headers);

  if (res.status === 401 && auth) {
    const current = await getTokens();
    // Another request may already have refreshed while this one was in flight.
    const next = current && current.access_token !== tokens?.access_token ? current : await refresh();
    if (next) res = await send(path, method, body, next.access_token, headers);
    if (!next || res.status === 401) {
      await setTokens(null);
      onSessionExpired(next ?? current);
      throw new ApiError('انتهت الجلسة، سجّل دخولك تاني.', 401);
    }
  }

  if (!res.ok) throw await toError(res);
  if (res.status === 204) return undefined as T;
  const text = await res.text();
  return (text ? JSON.parse(text) : undefined) as T;
}
