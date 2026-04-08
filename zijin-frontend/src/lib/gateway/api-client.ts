/**
 * Gateway API 客户端
 * 支持幂等性、错误处理、X-Request-Id 透传
 */

import { v4 as uuidv4 } from "uuid";
import { parseGatewayError } from "./error-messages";

export interface GatewayAPIOptions {
  baseUrl?: string;
  adminToken?: string;
  credentialId?: string;
  idempotencyKey?: boolean; // 自动生成幂等性密钥
}

export interface RequestInit2 extends RequestInit {
  idempotencyKey?: boolean;
}

class GatewayAPI {
  private baseUrl: string;
  private adminToken?: string;
  private credentialId?: string;
  private idempotencyKeys: Set<string> = new Set();

  constructor(options: GatewayAPIOptions = {}) {
    this.baseUrl = options.baseUrl || `${process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"}:8888`;
    this.adminToken = options.adminToken;
    this.credentialId = options.credentialId;
  }

  /**
   * 生成请求头
   */
  private getHeaders(idempotencyKey?: string): HeadersInit {
    const headers: HeadersInit = {
      "Content-Type": "application/json",
    };

    // Admin 认证
    if (this.adminToken) {
      headers["Authorization"] = `Bearer ${this.adminToken}`;
    }

    // 凭证 ID（用于数据面调用）
    if (this.credentialId) {
      headers["X-Gateway-Credential-Id"] = this.credentialId;
    }

    // 幂等性密钥（用于写操作去重）
    if (idempotencyKey) {
      headers["Idempotency-Key"] = idempotencyKey;
    }

    return headers;
  }

  /**
   * 发起请求
   */
  private async request<T>(
    method: string,
    path: string,
    options: RequestInit2 = {}
  ): Promise<{ data?: T; error?: string; requestId?: string }> {
    const url = `${this.baseUrl}${path}`;
    const idempotencyKey =
      options.idempotencyKey && (method === "POST" || method === "PUT" || method === "DELETE")
        ? uuidv4()
        : undefined;

    const headers = this.getHeaders(idempotencyKey);

    try {
      const response = await fetch(url, {
        method,
        headers,
        body: options.body ? JSON.stringify(options.body) : undefined,
        signal: options.signal,
      });

      // 提取 X-Request-Id
      const requestId = response.headers.get("X-Request-Id") || undefined;

      // 处理响应
      const contentType = response.headers.get("content-type");
      let data: any;

      if (contentType?.includes("application/json")) {
        data = await response.json();
      } else if (contentType?.includes("text/event-stream")) {
        // SSE 响应，直接返回 Response
        return { data: response as any, requestId };
      } else {
        data = await response.text();
      }

      // 错误处理
      if (!response.ok) {
        const errorMessage = parseGatewayError(response.status, data);
        return { error: errorMessage, requestId };
      }

      return { data, requestId };
    } catch (err) {
      if (err instanceof Error) {
        if (err.name === "AbortError") {
          return { error: "请求被中止" };
        }
        return { error: err.message || "网络请求失败" };
      }
      return { error: "未知错误" };
    }
  }

  // ============ Admin API ============

  /**
   * 模型列表
   */
  async listModels(filters?: { provider?: string; is_active?: boolean; limit?: number; offset?: number }) {
    const params = new URLSearchParams();
    if (filters?.provider) params.append("provider", filters.provider);
    if (filters?.is_active !== undefined) params.append("is_active", String(filters.is_active));
    if (filters?.limit) params.append("limit", String(filters.limit));
    if (filters?.offset) params.append("offset", String(filters.offset));

    return this.request("GET", `/admin/models?${params.toString()}`);
  }

  /**
   * 创建模型
   */
  async createModel(payload: any) {
    return this.request("POST", "/admin/models", {
      body: payload,
      idempotencyKey: true,
    });
  }

  /**
   * 更新模型
   */
  async updateModel(modelId: string, payload: any) {
    return this.request("PUT", `/admin/models/${modelId}`, {
      body: payload,
      idempotencyKey: true,
    });
  }

  /**
   * 删除模型
   */
  async deleteModel(modelId: string) {
    return this.request("DELETE", `/admin/models/${modelId}`, {
      idempotencyKey: true,
    });
  }

  /**
   * 凭证列表
   */
  async listCredentials(filters?: { provider?: string; is_active?: boolean; limit?: number; offset?: number }) {
    const params = new URLSearchParams();
    if (filters?.provider) params.append("provider", filters.provider);
    if (filters?.is_active !== undefined) params.append("is_active", String(filters.is_active));
    if (filters?.limit) params.append("limit", String(filters.limit));
    if (filters?.offset) params.append("offset", String(filters.offset));

    return this.request("GET", `/admin/credentials?${params.toString()}`);
  }

  /**
   * 创建凭证
   */
  async createCredential(payload: any) {
    return this.request("POST", "/admin/credentials", {
      body: payload,
      idempotencyKey: true,
    });
  }

  /**
   * 更新凭证
   */
  async updateCredential(credentialId: string, payload: any) {
    return this.request("PUT", `/admin/credentials/${credentialId}`, {
      body: payload,
      idempotencyKey: true,
    });
  }

  /**
   * 删除凭证
   */
  async deleteCredential(credentialId: string) {
    return this.request("DELETE", `/admin/credentials/${credentialId}`, {
      idempotencyKey: true,
    });
  }

  /**
   * 配额列表
   */
  async listQuotas(filters?: { credential_id?: string; month?: string; limit?: number; offset?: number }) {
    const params = new URLSearchParams();
    if (filters?.credential_id) params.append("credential_id", filters.credential_id);
    if (filters?.month) params.append("month", filters.month);
    if (filters?.limit) params.append("limit", String(filters.limit));
    if (filters?.offset) params.append("offset", String(filters.offset));

    return this.request("GET", `/admin/quotas?${params.toString()}`);
  }

  /**
   * 创建配额
   */
  async createQuota(payload: any) {
    return this.request("POST", "/admin/quotas", {
      body: payload,
      idempotencyKey: true,
    });
  }

  /**
   * 更新配额
   */
  async updateQuota(quotaId: string, payload: any) {
    return this.request("PUT", `/admin/quotas/${quotaId}`, {
      body: payload,
      idempotencyKey: true,
    });
  }

  /**
   * 使用日志
   */
  async listUsageLogs(filters?: { credential_id?: string; date?: string; limit?: number; offset?: number }) {
    const params = new URLSearchParams();
    if (filters?.credential_id) params.append("credential_id", filters.credential_id);
    if (filters?.date) params.append("date", filters.date);
    if (filters?.limit) params.append("limit", String(filters.limit));
    if (filters?.offset) params.append("offset", String(filters.offset));

    return this.request("GET", `/admin/usage-logs?${params.toString()}`);
  }

  /**
   * 审计日志
   */
  async listAuditLogs(filters?: { admin_user?: string; action?: string; limit?: number; offset?: number }) {
    const params = new URLSearchParams();
    if (filters?.admin_user) params.append("admin_user", filters.admin_user);
    if (filters?.action) params.append("action", filters.action);
    if (filters?.limit) params.append("limit", String(filters.limit));
    if (filters?.offset) params.append("offset", String(filters.offset));

    return this.request("GET", `/admin/audit-logs?${params.toString()}`);
  }

  /**
   * 凭证统计
   */
  async getCredentialStats(credentialId: string, filters?: { date_from?: string; date_to?: string }) {
    const params = new URLSearchParams();
    if (filters?.date_from) params.append("date_from", filters.date_from);
    if (filters?.date_to) params.append("date_to", filters.date_to);

    return this.request("GET", `/admin/stats/credentials/${credentialId}?${params.toString()}`);
  }

  /**
   * 提供商统计
   */
  async getProviderStats(provider: string, filters?: { date_from?: string; date_to?: string }) {
    const params = new URLSearchParams();
    if (filters?.date_from) params.append("date_from", filters.date_from);
    if (filters?.date_to) params.append("date_to", filters.date_to);

    return this.request("GET", `/admin/stats/providers/${provider}?${params.toString()}`);
  }

  /**
   * 健康检查
   */
  async getHealth() {
    return this.request("GET", "/admin/health");
  }

  // ============ Data Plane API ============

  /**
   * Chat Completions (同步)
   */
  async chatCompletions(payload: any, signal?: AbortSignal) {
    return this.request("POST", "/v1/chat/completions", {
      body: payload,
      idempotencyKey: true,
      signal,
    });
  }

  /**
   * Chat Completions (流式 SSE)
   */
  async chatCompletionsStream(payload: any, signal?: AbortSignal) {
    return this.request("POST", "/v1/chat/completions-stream", {
      body: payload,
      signal,
    });
  }

  /**
   * Embeddings
   */
  async embeddings(payload: any) {
    return this.request("POST", "/v1/embeddings", {
      body: payload,
      idempotencyKey: true,
    });
  }

  /**
   * Images Generations
   */
  async imagesGenerations(payload: any) {
    return this.request("POST", "/v1/images/generations", {
      body: payload,
      idempotencyKey: true,
    });
  }

  /**
   * Playground (测试凭证)
   */
  async playground(payload: any) {
    return this.request("POST", "/v1/playground", {
      body: payload,
      idempotencyKey: true,
    });
  }
}

// 单例导出
export const gatewayAPI = new GatewayAPI();

// 工厂函数（支持自定义配置）
export function createGatewayAPI(options: GatewayAPIOptions) {
  return new GatewayAPI(options);
}
