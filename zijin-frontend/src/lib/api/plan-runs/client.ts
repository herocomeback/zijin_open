/**
 * Plan Runs API 客户端封装
 */
import { requestJSON } from '../http';
import type {
  PlanRunRead,
  PlanRunCreate,
  PlanRunEventRead,
  PlanRunSummary,
} from './types';

const API_BASE_URL = '/api/v1';
const API_PREFIX = '/plan-runs';

/**
 * Plan Runs API 错误类
 */
export class PlanRunsError extends Error {
  constructor(
    public code: string,
    public message: string,
    public status?: number,
    public detail?: string | any,
  ) {
    super(message);
    this.name = 'PlanRunsError';
  }
}

async function makeRequest<T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  options?: {
    body?: any;
    params?: Record<string, any>;
    signal?: AbortSignal;
  },
): Promise<T> {
  const token = typeof window !== 'undefined' ? localStorage.getItem('admin_token') : null;
  const headers: Record<string, string> = {};

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  try {
    return await requestJSON<T>({
      baseUrl: API_BASE_URL,
      path: `${API_PREFIX}${path}`,
      method,
      headers,
      body: options?.body,
      params: options?.params,
      signal: options?.signal,
      timeoutMs: ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method) ? 15000 : 10000,
      retries: method === 'GET' ? 2 : 0,
      idempotent: ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method),
      credentials: 'include',
    });
  } catch (error) {
    if (error instanceof Error) {
      const httpError = error as any;
      const code = httpError.code || 'UNKNOWN_ERROR';
      const message = httpError.message || 'Unknown error';
      const status = httpError.status;
      let detail = httpError.detail;
      if (detail && typeof detail === 'object' && 'detail' in detail) {
        detail = detail.detail;
      }
      throw new PlanRunsError(code, message, status, detail);
    }
    throw error;
  }
}

export const planRunsApi = {
  /**
   * 列表 Plan Runs
   * 返回数据和总数
   */
  list: async (params?: {
    limit?: number;
    offset?: number;
    status?: string;
    search?: string;
    sort?: string;
    order?: string;
    plan_key?: string;
    plan_version_id?: string;
    site_id?: string;
  }): Promise<{ data: PlanRunRead[]; total: number }> => {
    const response = await fetch(
      `${API_BASE_URL}${API_PREFIX}?${new URLSearchParams(
        Object.entries(params || {}).reduce((acc, [k, v]) => {
          if (v !== undefined && v !== null) {
            acc[k] = String(v);
          }
          return acc;
        }, {} as Record<string, string>)
      ).toString()}`,
      {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          ...(typeof window !== 'undefined' && localStorage.getItem('admin_token')
            ? { Authorization: `Bearer ${localStorage.getItem('admin_token')}` }
            : {}),
        },
        credentials: 'include',
      }
    );
    
    if (!response.ok) {
      const error = await response.json().catch(() => ({ detail: 'Request failed' }));
      throw new PlanRunsError('REQUEST_FAILED', error.detail || 'Request failed', response.status);
    }
    
    const data = await response.json();
    const total = parseInt(response.headers.get('X-Total-Count') || '0', 10);
    return { data, total };
  },

  /**
   * 获取 Plan Run 详情
   */
  get: async (runId: string): Promise<PlanRunRead> => {
    return makeRequest<PlanRunRead>('GET', `/${runId}`);
  },

  /**
   * 创建 Plan Run
   */
  create: async (payload: PlanRunCreate): Promise<PlanRunRead> => {
    return makeRequest<PlanRunRead>('POST', '', { body: payload });
  },

  /**
   * 取消 Plan Run
   */
  cancel: async (runId: string): Promise<PlanRunRead> => {
    return makeRequest<PlanRunRead>('POST', `/${runId}/cancel`);
  },

  /**
   * 获取 Plan Run 事件列表
   */
  getEvents: async (runId: string): Promise<PlanRunEventRead[]> => {
    return makeRequest<PlanRunEventRead[]>('GET', `/${runId}/events`);
  },

  /**
   * 获取 Plan Run 事件流（SSE）
   */
  streamEvents: (runId: string): EventSource => {
    // 使用相对路径，浏览器会自动使用当前域名
    const token = typeof window !== 'undefined' ? localStorage.getItem('admin_token') : null;
    const url = `${API_BASE_URL}${API_PREFIX}/${runId}/events/stream${token ? `?token=${token}` : ''}`;
    return new EventSource(url);
  },

  /**
   * 获取 Plan Run 摘要
   */
  getSummary: async (runId: string): Promise<PlanRunSummary> => {
    return makeRequest<PlanRunSummary>('GET', `/${runId}/summary`);
  },
};

