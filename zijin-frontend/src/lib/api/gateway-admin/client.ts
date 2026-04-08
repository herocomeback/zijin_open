import { requestJSON, HttpRequestError } from '@/lib/api/http';

// 使用相对路径，通过 Next.js API proxy 转发（确保 Cookie 正确传递）
export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || '/api/v1';
export const GATEWAY_PREFIX = '/admin/gateway';
const ADMIN_TOKEN_STORAGE_KEY = 'admin_token';

type GatewayMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

export class GatewayAdminError extends Error {
  code: string;
  status?: number;
  detail?: unknown;
  retry_after?: number;

  constructor(message: string, options: { code: string; status?: number; detail?: unknown }) {
    super(message);
    this.name = 'GatewayAdminError';
    this.code = options.code;
    this.status = options.status;
    this.detail = options.detail;
    if (options.detail && typeof options.detail === 'object' && 'retry_after' in (options.detail as Record<string, any>)) {
      const retryAfter = (options.detail as Record<string, any>).retry_after;
      if (typeof retryAfter === 'number') {
        this.retry_after = retryAfter;
      }
    }
  }
}

export function getAdminToken(): string | null {
  if (typeof window === 'undefined') return null;
  return window.localStorage.getItem(ADMIN_TOKEN_STORAGE_KEY);
}

export function setAdminToken(token: string) {
  if (typeof window === 'undefined') return;
  window.localStorage.setItem(ADMIN_TOKEN_STORAGE_KEY, token);
}

export function clearAdminToken() {
  if (typeof window === 'undefined') return;
  window.localStorage.removeItem(ADMIN_TOKEN_STORAGE_KEY);
}

interface GatewayRequestOptions<TBody = any> {
  path: string;
  method: GatewayMethod;
  params?: Record<string, any>;
  body?: TBody;
  signal?: AbortSignal;
  idempotent?: boolean;
}

export async function requestGateway<TResponse = unknown, TBody = any>(
  options: GatewayRequestOptions<TBody>,
): Promise<TResponse> {
  const { path, method, params, body, signal, idempotent } = options;
  const headers: Record<string, string> = {};
  const token = getAdminToken();
  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  try {
    return await requestJSON<TResponse, TBody>({
      baseUrl: API_BASE_URL,
      path: `${GATEWAY_PREFIX}${path}`,
      method,
      params,
      body,
      headers,
      signal,
      idempotent,
      credentials: 'include', // 传递 Cookie（用于会话认证）
      retries: method === 'GET' ? 2 : 0,
      timeoutMs: method === 'GET' ? 10000 : 15000,
    });
  } catch (error) {
    if (error instanceof HttpRequestError) {
      throw new GatewayAdminError(error.message, {
        code: error.code,
        status: error.status,
        detail: error.detail,
      });
    }
    throw error;
  }
}
