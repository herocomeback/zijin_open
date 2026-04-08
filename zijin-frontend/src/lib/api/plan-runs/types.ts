/**
 * Plan Runs API 数据类型定义（基于 plan_runs 新表）
 */

export interface PlanRunRead {
  id: string;
  plan_version_id: string;
  site_id?: string;
  thread_id: string;
  status: PlanRunStatus;
  input_data?: Record<string, any>;
  output_data?: Record<string, any>;
  error_message?: string;
  error_type?: string;
  total_tokens?: number;
  total_cost_usd?: number;
  duration_ms?: number;
  metrics?: Record<string, any>;
  triggered_by?: string;
  triggered_at?: string;
  created_at?: string;
  started_at?: string;
  completed_at?: string;
}

export type PlanRunStatus = 'pending' | 'running' | 'completed' | 'failed' | 'canceled';

export interface PlanRunCreate {
  plan_version_id: string;
  site_id?: string;
  input_data?: Record<string, any>;
  triggered_by?: string;
}

export interface PlanRunEventRead {
  id: string;
  run_id: string;
  event_type: PlanRunEventType;
  node_id?: string;
  payload?: Record<string, any>;
  timestamp: string;
}

export type PlanRunEventType =
  | 'run_started'
  | 'run_completed'
  | 'run_failed'
  | 'run_canceled'
  | 'step_started'
  | 'step_completed'
  | 'step_failed'
  | 'budget_exceeded';

export interface PlanRunSummary {
  run_id: string;
  status: PlanRunStatus;
  started_at?: string;
  completed_at?: string;
  metrics?: Record<string, any>;
  event_counts: Record<string, number>;
  step_count: number;
  step_status: Record<string, 'pending' | 'running' | 'completed' | 'failed'>;
  output_keys: string[];
}

