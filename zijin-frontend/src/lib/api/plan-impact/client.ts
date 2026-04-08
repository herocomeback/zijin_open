/**
 * Plan Impact Analysis API 客户端封装
 */
import { requestJSON } from '../http';
import type {
  PlanDependenciesResponse,
  AgentImpactResponse,
} from './types';

const API_BASE_URL = '/api/v1';

/**
 * Plan Impact API 错误类
 */
export class PlanImpactError extends Error {
  constructor(
    public code: string,
    public message: string,
    public status?: number,
    public detail?: string | any,
  ) {
    super(message);
    this.name = 'PlanImpactError';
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
      path,
      method,
      headers,
      body: options?.body,
      params: options?.params,
      signal: options?.signal,
      timeoutMs: method === 'GET' ? 10000 : 15000,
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
      throw new PlanImpactError(code, message, status, detail);
    }
    throw error;
  }
}

export const planImpactApi = {
  /**
   * 获取 Plan 的依赖关系
   */
  getPlanDependencies: async (planKey: string): Promise<PlanDependenciesResponse> => {
    return makeRequest<PlanDependenciesResponse>('GET', `/site-plans/${planKey}/dependencies`);
  },

  /**
   * 获取 Agent 的影响分析
   */
  getAgentImpact: async (agentKey: string): Promise<AgentImpactResponse> => {
    return makeRequest<AgentImpactResponse>('GET', `/atomic-agents/${agentKey}/impact`);
  },
};

