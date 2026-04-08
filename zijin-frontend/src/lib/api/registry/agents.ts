import { makeRequest } from './client';

export interface AgentHeartbeatPayload {
  agent_id: string;
  module: string;
  version: string;
  health_status?: 'healthy' | 'degraded' | 'unhealthy';
  metadata?: Record<string, any>;
}

export async function postAgentHeartbeat(
  agentId: string,
  payload: AgentHeartbeatPayload,
  token?: string,
): Promise<void> {
  const headers: Record<string, string> = {};
  const sharedToken = token || process.env.NEXT_PUBLIC_AGENT_SHARED_TOKEN;
  if (sharedToken) {
    headers['X-Zijin-Token'] = sharedToken;
  }
  // 心跳 API 路径格式：/agents/{module}/{agent_id}/{version}/heartbeat
  // 使用 payload 中的 module、agent_id、version 构建路径
  await makeRequest<void>(
    'POST',
    `/agents/${payload.module}/${payload.agent_id}/${payload.version}/heartbeat`,
    {
      body: {
        ...payload,
        health_status: payload.health_status || 'healthy',
      },
      headers,
    },
  );
}
