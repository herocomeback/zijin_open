import { v4 as uuidv4 } from 'uuid';

type HttpMethod = 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';

export interface RequestJSONOptions<TBody = any> {
  baseUrl: string;
  path: string;
  method: HttpMethod;
  headers?: Record<string, string>;
  params?: Record<string, any>;
  body?: TBody;
  signal?: AbortSignal;
  timeoutMs?: number;
  retries?: number;
  idempotent?: boolean;
  credentials?: RequestCredentials;
  returnResponse?: boolean;
}

export interface RequestJSONResult<TResponse> {
  data: TResponse;
  headers: Headers;
  status: number;
}

const RETRYABLE_STATUS = new Set([408, 429, 500, 502, 503, 504]);
const DEFAULT_TIMEOUT_GET = 10000;
const DEFAULT_TIMEOUT_WRITE = 15000;

export class HttpRequestError extends Error {
  code: string;
  status?: number;
  detail?: unknown;

  constructor(message: string, options: { code: string; status?: number; detail?: unknown }) {
    super(message);
    this.name = 'HttpRequestError';
    this.code = options.code;
    this.status = options.status;
    this.detail = options.detail;
  }
}

function buildQuery(params?: Record<string, any>): string {
  if (!params) return '';
  const searchParams = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value === undefined || value === null || value === '') return;
    if (Array.isArray(value)) {
      value.forEach((item) => searchParams.append(key, String(item)));
    } else {
      searchParams.append(key, String(value));
    }
  });
  return searchParams.toString();
}

function linkAbortSignals(signal?: AbortSignal) {
  const controller = new AbortController();
  let cleanup: (() => void) | undefined;

  if (signal) {
    if (signal.aborted) {
      controller.abort(signal.reason);
      return { controller, cleanup: () => {} };
    }
    const onAbort = () => {
      controller.abort(signal.reason);
    };
    signal.addEventListener('abort', onAbort);
    cleanup = () => signal.removeEventListener('abort', onAbort);
  }

  return { controller, cleanup: cleanup ?? (() => {}) };
}

function normalizeError(status: number, statusText: string, payload: any) {
  if (payload && typeof payload === 'object') {
    return {
      code: (payload.code as string) ?? `HTTP_${status}`,
      message: (payload.message as string) ?? statusText,
      detail: payload.detail ?? payload,
    };
  }
  if (typeof payload === 'string' && payload.trim().length > 0) {
    return {
      code: `HTTP_${status}`,
      message: payload,
      detail: payload,
    };
  }
  return {
    code: `HTTP_${status}`,
    message: statusText,
    detail: undefined,
  };
}

function shouldRetry(error: unknown): boolean {
  if (error instanceof HttpRequestError && error.status) {
    return RETRYABLE_STATUS.has(error.status);
  }
  if (error instanceof TypeError) {
    // fetch 网络错误
    return true;
  }
  return false;
}

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

export function requestJSON<TResponse = unknown, TBody = any>(
  options: RequestJSONOptions<TBody> & { returnResponse: true },
): Promise<RequestJSONResult<TResponse>>;
export function requestJSON<TResponse = unknown, TBody = any>(
  options: RequestJSONOptions<TBody>,
): Promise<TResponse>;
export async function requestJSON<TResponse = unknown, TBody = any>(
  options: RequestJSONOptions<TBody>,
): Promise<TResponse | RequestJSONResult<TResponse>> {
  const {
    baseUrl,
    path,
    method,
    headers = {},
    params,
    body,
    signal,
    timeoutMs,
    retries = 0,
    idempotent = false,
    credentials,
    returnResponse = false,
  } = options;

  const query = buildQuery(params);
  const pathWithQuery = query ? `${path}?${query}` : path;
  const url = `${baseUrl.replace(/\/$/, '')}${pathWithQuery}`;

  const { controller, cleanup } = linkAbortSignals(signal);
  const timeout = setTimeout(() => controller.abort(), timeoutMs ?? (method === 'GET' ? DEFAULT_TIMEOUT_GET : DEFAULT_TIMEOUT_WRITE));

  const requestHeaders: Record<string, string> = { ...headers };
  if (body !== undefined && !requestHeaders['Content-Type']) {
    requestHeaders['Content-Type'] = 'application/json';
  }
  if (idempotent && !requestHeaders['Idempotency-Key']) {
    requestHeaders['Idempotency-Key'] = uuidv4();
  }

  const fetchInit: RequestInit = {
    method,
    headers: requestHeaders,
    body: body === undefined ? undefined : typeof body === 'string' ? body : JSON.stringify(body),
    signal: controller.signal,
    credentials,
  };

  let attempt = 0;
  let lastError: unknown;
  try {
    while (attempt <= retries) {
      try {
        const response = await fetch(url, fetchInit);
        const contentType = response.headers.get('content-type');

        if (!response.ok) {
          const payload = contentType?.includes('application/json')
            ? await response.json().catch(() => null)
            : await response.text().catch(() => null);
          const { code, message, detail } = normalizeError(response.status, response.statusText, payload);
          throw new HttpRequestError(message, { code, status: response.status, detail });
        }

        let parsedBody: any;
        if (response.status === 204) {
          parsedBody = undefined;
        } else if (contentType && contentType.includes('application/json')) {
          parsedBody = await response.json();
        } else {
          parsedBody = await response.text();
        }

        if (returnResponse) {
          return {
            data: parsedBody as TResponse,
            headers: response.headers,
            status: response.status,
          };
        }

        return parsedBody as TResponse;
      } catch (error) {
        lastError = error;
        if (attempt < retries && shouldRetry(error)) {
          const backoff = 500 * Math.pow(2, attempt);
          await sleep(backoff);
          attempt += 1;
          continue;
        }
        throw error;
      }
    }
    throw lastError ?? new Error('Unknown request error');
  } finally {
    clearTimeout(timeout);
    cleanup();
  }
}
