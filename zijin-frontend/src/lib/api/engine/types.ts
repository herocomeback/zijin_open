/**
 * Engine API 数据类型定义
 */

/**
 * 运行状态
 */
export type RunStatus = 'pending' | 'running' | 'completed' | 'failed' | 'canceled';

/**
 * 运行记录（列表与详情）
 */
export interface RunMetrics {
  total_cost_usd?: number;
  total_tokens?: number;
  latency_ms?: number;
  cost_by_module?: Record<string, number>;
  [key: string]: any;
}

export interface RunRead {
  id: string;
  site_id: string;
  plan_id: string;
  status: RunStatus;
  initial_input?: Record<string, any>;
  final_output?: Record<string, any>;
  metrics?: RunMetrics | null;
  error?: Record<string, any> | null;
  created_at: string;
  updated_at?: string;
  started_at?: string;
  finished_at?: string;
  duration_ms?: number;
  parent_run_id?: string;
  retry_from_node?: string;
}

/**
 * 运行记录列表响应
 * API 直接返回数组，不需要解包
 */
export type RunList = RunRead[];

export interface RunListResponse {
  runs: RunRead[];
  total: number;
}

/**
 * 运行事件
 */
export interface RunEventRead {
  id: string;
  run_id: string;
  event_type: string;
  timestamp: string;
  node_id?: string;
  agent?: string;
  node?: string;
  payload?: any;
}

/**
 * 运行事件列表响应
 * API 直接返回数组，不需要解包
 */
export type RunEventList = RunEventRead[];

/**
 * API 查询参数
 */
export interface RunsQueryParams {
  limit?: number;
  offset?: number;
  status?: RunStatus;
  q?: string;
  search?: string;
  sort?: 'created_at' | 'updated_at' | 'status';
  order?: 'asc' | 'desc';
}
