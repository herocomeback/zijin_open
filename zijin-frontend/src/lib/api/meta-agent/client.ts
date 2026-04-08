/**
 * Meta-Agent API 客户端封装
 */
import { requestJSON } from '../http';
import type {
  AtomicAgentTemplateRead,
  StandardToolRead,
  MetaAgentDecisionRead,
  MetaAgentPromptRead,
  MetaAgentGenerateRequest,
  MetaAgentGenerateResponse,
  MetaAgentReviewRead,
  MetaAgentReviewRequest,
  MetaAgentReviewResponse,
  SnapshotRead,
  SnapshotListResponse,
  VersionDiff,
  RuntimeInfo,
  DesignVersionCreate,
  ReleaseVersionCreate,
  AgentTestRunCreate,
  AgentTestRunResponse,
  AgentTestRunRead,
  AgentTestRunHistoryResponse,
} from './types';

const API_BASE_URL = '/api/v1';

/**
 * Meta-Agent API 错误类
 */
export class MetaAgentError extends Error {
  constructor(
    public code: string,
    public message: string,
    public status?: number,
    public detail?: string | any,
  ) {
    super(message);
    this.name = 'MetaAgentError';
  }
}

async function makeRequest<T>(
  method: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE',
  path: string,
  options?: {
    body?: any;
    params?: Record<string, any>;
    signal?: AbortSignal;
    timeoutMs?: number; // 允许自定义超时时间
  },
): Promise<T> {
  const token = typeof window !== 'undefined' ? localStorage.getItem('admin_token') : null;
  const headers: Record<string, string> = {};

  if (token) {
    headers['Authorization'] = `Bearer ${token}`;
  }

  // 对于 generate 请求，使用更长的超时时间（180 秒，匹配后端的 180 秒超时）
  const defaultTimeout = path.includes('/generate') ? 180000 : (method === 'GET' ? 10000 : 15000);
  const timeoutMs = options?.timeoutMs ?? defaultTimeout;

  try {
    console.log(`[Meta-Agent API] ${method} ${path}`, {
      timeoutMs,
      hasBody: !!options?.body,
      hasParams: !!options?.params,
    });
    return await requestJSON<T>({
      baseUrl: API_BASE_URL,
      path,
      method,
      headers,
      body: options?.body,
      params: options?.params,
      signal: options?.signal,
      timeoutMs,
      retries: method === 'GET' ? 2 : 0,
      idempotent: ['POST', 'PUT', 'PATCH', 'DELETE'].includes(method),
      credentials: 'include',
    });
  } catch (error) {
    console.error(`[Meta-Agent API] ${method} ${path} 失败:`, error);
    if (error instanceof Error) {
      const httpError = error as any;
      const code = httpError.code || 'UNKNOWN_ERROR';
      const message = httpError.message || 'Unknown error';
      const status = httpError.status;
      let detail = httpError.detail;
      if (detail && typeof detail === 'object' && 'detail' in detail) {
        detail = detail.detail;
      }
      throw new MetaAgentError(code, message, status, detail);
    }
    throw error;
  }
}

export const metaAgentApi = {
  /**
   * 列表模板
   */
  listTemplates: async (): Promise<AtomicAgentTemplateRead[]> => {
    return makeRequest<AtomicAgentTemplateRead[]>('GET', '/meta-agent/templates');
  },

  /**
   * 获取模板详情
   */
  getTemplate: async (key: string): Promise<AtomicAgentTemplateRead> => {
    return makeRequest<AtomicAgentTemplateRead>('GET', `/meta-agent/templates/${key}`);
  },

  /**
   * 列表工具
   */
  listTools: async (params?: { category?: string; active?: boolean }): Promise<StandardToolRead[]> => {
    return makeRequest<StandardToolRead[]>('GET', '/meta-agent/tools', { params });
  },

  /**
   * 获取工具详情
   */
  getTool: async (key: string): Promise<StandardToolRead> => {
    return makeRequest<StandardToolRead>('GET', `/meta-agent/tools/${key}`);
  },

  /**
   * 列表决策日志
   */
  listDecisions: async (params?: { limit?: number; offset?: number }): Promise<MetaAgentDecisionRead[]> => {
    return makeRequest<MetaAgentDecisionRead[]>('GET', '/meta-agent/decisions', { params });
  },

  /**
   * 获取决策详情
   */
  getDecision: async (decisionId: string): Promise<MetaAgentDecisionRead> => {
    return makeRequest<MetaAgentDecisionRead>('GET', `/meta-agent/decisions/${decisionId}`);
  },

  /**
   * 列表 Prompt 模板
   */
  listPrompts: async (): Promise<MetaAgentPromptRead[]> => {
    return makeRequest<MetaAgentPromptRead[]>('GET', '/meta-agent/prompts');
  },

  /**
   * 生成 Agent
   */
  generate: async (payload: MetaAgentGenerateRequest): Promise<MetaAgentGenerateResponse> => {
    console.log('[Meta-Agent] 开始生成 Agent，请求参数:', {
      user_request: payload.user_request?.substring(0, 100) + '...',
      credential_id: payload.credential_id,
      preferred_template: payload.preferred_template,
      preferred_tools: payload.preferred_tools,
    });
    const startTime = Date.now();
    try {
      // 生成 Agent 可能需要较长时间（30B 模型生成 4000 tokens 需要 60-180 秒）
      // 使用 180 秒超时，确保有足够时间
      const result = await makeRequest<MetaAgentGenerateResponse>('POST', '/meta-agent/generate', { 
        body: payload,
        timeoutMs: 180000, // 180 秒超时，匹配后端配置
      });
      const duration = Date.now() - startTime;
      console.log('[Meta-Agent] 生成成功，耗时:', duration, 'ms', {
        decision_id: result.decision_id,
        agent_id: result.agent_id,
        agent_key: result.agent_key,
        gitea: result.gitea,
      });
      return result;
    } catch (error) {
      const duration = Date.now() - startTime;
      console.error('[Meta-Agent] 生成失败，耗时:', duration, 'ms', error);
      throw error;
    }
  },

  /**
   * 手动触发审查
   */
  triggerReview: async (agentId: string, payload: MetaAgentReviewRequest): Promise<MetaAgentReviewResponse> => {
    return makeRequest<MetaAgentReviewResponse>('POST', `/meta-agent/${agentId}/review`, {
      body: payload,
      timeoutMs: 90000, // 90 秒超时
    });
  },

  /**
   * 查询审查历史
   */
  listReviews: async (
    agentId: string,
    params?: { review_type?: string; limit?: number; offset?: number }
  ): Promise<MetaAgentReviewRead[]> => {
    return makeRequest<MetaAgentReviewRead[]>('GET', `/meta-agent/${agentId}/reviews`, { params });
  },

  // ============================
  // Agent Test Run APIs
  // ============================

  /**
   * 创建 Agent 测试运行
   */
  createTestRun: async (
    agentId: string,
    payload: AgentTestRunCreate
  ): Promise<AgentTestRunResponse> => {
    return makeRequest<AgentTestRunResponse>('POST', `/meta-agent/${agentId}/test`, {
      body: payload,
    });
  },

  /**
   * 查询测试运行结果
   */
  getTestRun: async (
    agentId: string,
    runId: string
  ): Promise<AgentTestRunRead> => {
    return makeRequest<AgentTestRunRead>('GET', `/meta-agent/${agentId}/test/${runId}`);
  },

  /**
   * 查询测试运行历史
   */
  getTestRunHistory: async (
    agentId: string,
    params?: { limit?: number; offset?: number; status?: string }
  ): Promise<AgentTestRunHistoryResponse> => {
    return makeRequest<AgentTestRunHistoryResponse>('GET', `/meta-agent/${agentId}/test/history`, {
      params,
    });
  },

  /**
   * 取消测试运行
   */
  cancelTestRun: async (
    agentId: string,
    runId: string
  ): Promise<AgentTestRunResponse> => {
    return makeRequest<AgentTestRunResponse>('POST', `/meta-agent/${agentId}/test/${runId}/cancel`);
  },

  // ============================
  // Version Management APIs
  // ============================

  /**
   * 创建设计版本
   */
  createDesignVersion: async (agentId: string, payload: DesignVersionCreate): Promise<SnapshotRead> => {
    return makeRequest<SnapshotRead>('POST', `/meta-agent/${agentId}/versions/design`, {
      body: payload,
      timeoutMs: 180000, // 180 秒超时（clone+parse+tag 可能需要较长时间）
    });
  },

  /**
   * 创建发布版本
   */
  createReleaseVersion: async (agentId: string, payload: ReleaseVersionCreate): Promise<SnapshotRead> => {
    return makeRequest<SnapshotRead>('POST', `/meta-agent/${agentId}/versions/release`, {
      body: payload,
      timeoutMs: 180000, // 180 秒超时（clone+parse+tag 可能需要较长时间）
    });
  },

  /**
   * 获取版本列表
   */
  listVersions: async (
    agentId: string,
    params?: { type?: 'design' | 'release' | 'all'; page?: number; page_size?: number }
  ): Promise<SnapshotListResponse> => {
    return makeRequest<SnapshotListResponse>('GET', `/meta-agent/${agentId}/versions`, { params });
  },

  /**
   * 获取版本详情
   */
  getVersionDetail: async (agentId: string, snapshotId: string): Promise<SnapshotRead> => {
    return makeRequest<SnapshotRead>('GET', `/meta-agent/${agentId}/versions/${snapshotId}`);
  },

  /**
   * 版本对比
   */
  compareVersions: async (
    agentId: string,
    leftSnapshotId: string,
    rightSnapshotId: string
  ): Promise<VersionDiff> => {
    return makeRequest<VersionDiff>('GET', `/meta-agent/${agentId}/versions/compare`, {
      params: {
        left_snapshot_id: leftSnapshotId,
        right_snapshot_id: rightSnapshotId,
      },
    });
  },

  /**
   * 获取运行时信息
   */
  getRuntimeInfo: async (agentId: string): Promise<RuntimeInfo> => {
    return makeRequest<RuntimeInfo>('GET', `/meta-agent/${agentId}/runtime`);
  },
};

