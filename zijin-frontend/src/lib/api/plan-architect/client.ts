/**
 * Plan-Architect API 客户端封装
 */
import { requestJSON } from '../http';
import type {
  AdapterNodeRead,
  PlanArchitectSessionRead,
  SchemaCompatibilityRuleRead,
  CompatibilityCheckResponse,
} from './types';

const API_BASE_URL = '/api/v1';

/**
 * Plan-Architect API 错误类
 */
export class PlanArchitectError extends Error {
  constructor(
    public code: string,
    public message: string,
    public status?: number,
    public detail?: string | any,
  ) {
    super(message);
    this.name = 'PlanArchitectError';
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
      timeoutMs: method === 'GET' ? 10000 : 
                 path.includes('/execute/') ? 180000 : // 执行节点可能需要更长时间（3分钟）
                 30000, // 默认 30 秒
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
      throw new PlanArchitectError(code, message, status, detail);
    }
    throw error;
  }
}

export const planArchitectApi = {
  /**
   * 列表适配器节点
   */
  listAdapterNodes: async (params?: { adapter_type?: string; active?: boolean }): Promise<AdapterNodeRead[]> => {
    return makeRequest<AdapterNodeRead[]>('GET', '/plan-architect/adapter-nodes', { params });
  },

  /**
   * 获取适配器节点详情
   */
  getAdapterNode: async (key: string): Promise<AdapterNodeRead> => {
    return makeRequest<AdapterNodeRead>('GET', `/plan-architect/adapter-nodes/${key}`);
  },

  /**
   * 列表编排会话
   */
  listSessions: async (params?: { status?: string; limit?: number; offset?: number }): Promise<PlanArchitectSessionRead[]> => {
    return makeRequest<PlanArchitectSessionRead[]>('GET', '/plan-architect/sessions', { params });
  },

  /**
   * 获取会话详情
   */
  getSession: async (sessionId: string): Promise<PlanArchitectSessionRead> => {
    return makeRequest<PlanArchitectSessionRead>('GET', `/plan-architect/sessions/${sessionId}`);
  },

  /**
   * 创建会话
   */
  createSession: async (payload: { user_request: string; user_id?: string; credential_id?: string }): Promise<PlanArchitectSessionRead> => {
    return makeRequest<PlanArchitectSessionRead>('POST', '/plan-architect/sessions', { body: payload });
  },

  /**
   * 生成 Plan（旧接口，保留向后兼容）
   */
  generatePlan: async (sessionId: string): Promise<PlanArchitectSessionRead> => {
    return makeRequest<PlanArchitectSessionRead>('POST', `/plan-architect/sessions/${sessionId}/generate`);
  },

  /**
   * 执行 decompose 节点（任务分解）
   */
  executeDecompose: async (sessionId: string, context?: Record<string, any>): Promise<PlanArchitectSessionRead> => {
    return makeRequest<PlanArchitectSessionRead>('POST', `/plan-architect/sessions/${sessionId}/execute/decompose`, {
      body: context || {},
    });
  },

  /**
   * 检索候选 Agent
   */
  retrieveAgents: async (sessionId: string, candidatesPerTask?: number): Promise<PlanArchitectSessionRead> => {
    return makeRequest<PlanArchitectSessionRead>('POST', `/plan-architect/sessions/${sessionId}/execute/retrieve-agents`, {
      params: { candidates_per_task: candidatesPerTask || 5 },
    });
  },

  /**
   * 执行 select 节点（Agent 选择）
   */
  executeSelect: async (sessionId: string): Promise<PlanArchitectSessionRead> => {
    return makeRequest<PlanArchitectSessionRead>('POST', `/plan-architect/sessions/${sessionId}/execute/select`);
  },

  /**
   * 执行 validate 节点（Schema 校验）
   */
  executeValidate: async (sessionId: string, planInputSchema?: Record<string, any>): Promise<PlanArchitectSessionRead> => {
    return makeRequest<PlanArchitectSessionRead>('POST', `/plan-architect/sessions/${sessionId}/execute/validate`, {
      body: planInputSchema || {},
    });
  },

  /**
   * 执行 assemble 节点（计划组装）
   */
  executeAssemble: async (sessionId: string): Promise<PlanArchitectSessionRead> => {
    return makeRequest<PlanArchitectSessionRead>('POST', `/plan-architect/sessions/${sessionId}/execute/assemble`);
  },

  /**
   * 一键执行所有阶段（便捷接口）
   */
  executeAllStages: async (
    sessionId: string,
    options?: {
      context?: Record<string, any>;
      planInputSchema?: Record<string, any>;
      candidatesPerTask?: number;
    }
  ): Promise<PlanArchitectSessionRead> => {
    return makeRequest<PlanArchitectSessionRead>('POST', `/plan-architect/sessions/${sessionId}/execute/all`, {
      body: {
        context: options?.context,
        plan_input_schema: options?.planInputSchema,
        candidates_per_task: options?.candidatesPerTask || 5,
      },
    });
  },

  /**
   * 确认 Session（接受或拒绝）
   */
  confirmSession: async (
    sessionId: string,
    payload: {
      action: 'accept' | 'reject';
      plan_name?: string;
      plan_key?: string;
      plan_version?: string;
      plan_description?: string;
      site_id?: string;
      rejection_reason?: string;
    }
  ): Promise<PlanArchitectSessionRead> => {
    return makeRequest<PlanArchitectSessionRead>('POST', `/plan-architect/sessions/${sessionId}/confirm`, {
      body: payload,
    });
  },

  /**
   * 更新某个阶段的结果（用户修改/override）
   */
  updateStage: async (
    sessionId: string,
    stage: 'decompose' | 'select' | 'validate' | 'assemble',
    overrides: Record<string, any>
  ): Promise<PlanArchitectSessionRead> => {
    return makeRequest<PlanArchitectSessionRead>('POST', `/plan-architect/sessions/${sessionId}/update-stage/${stage}`, {
      body: {
        stage,
        overrides,
      },
    });
  },

  /**
   * 列表 Schema 兼容性规则
   */
  listSchemaRules: async (): Promise<SchemaCompatibilityRuleRead[]> => {
    return makeRequest<SchemaCompatibilityRuleRead[]>('GET', '/plan-architect/schema-rules');
  },

  /**
   * 检查 Schema 兼容性
   */
  checkCompatibility: async (sourceType: string, targetType: string): Promise<CompatibilityCheckResponse> => {
    return makeRequest<CompatibilityCheckResponse>('GET', '/plan-architect/schema-rules/check', {
      params: { source_type: sourceType, target_type: targetType },
    });
  },
};

