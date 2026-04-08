/**
 * Scheduler API 数据结构
 */

export type SchedulerJobStatus = 'active' | 'paused';
export type SchedulerRunStatus = 'idle' | 'running' | 'success' | 'failed';

export interface DynamicFrequencyConfig {
  window_days?: number;
  high_threshold?: number;
  medium_threshold?: number;
  high_cron?: string;
  medium_cron?: string;
  low_cron?: string;
  fallback_cron?: string;
}

export interface SchedulerJob {
  id: string;
  name: string;
  description?: string;
  site_id: string;
  plan_id: string;
  priority: number;
  
  trigger_type: 'cron' | 'event';
  cron?: string;
  dependency_config?: {
    on_plan_completed?: string;
    dynamic_frequency?: DynamicFrequencyConfig;
  };
  
  enabled: boolean;
  status: string; // Adjusted to be generic string or specific union if known
  next_run_at?: string;
  last_run_at?: string;
  last_run_status?: string;
  created_at: string;
  updated_at: string;
}

export type SchedulerJobList = SchedulerJob[];

export interface SchedulerJobsQueryParams {
  site_id?: string;
  plan_id?: string;
  search?: string;
}

export interface SchedulerJobCreateRequest {
  name: string;
  description?: string;
  site_id: string;
  plan_id: string;
  priority?: number;
  
  trigger_type: 'cron' | 'event';
  cron?: string;
  dependency_config?: {
    on_plan_completed?: string;
    dynamic_frequency?: DynamicFrequencyConfig;
  };
  
  enabled?: boolean;
}

export interface SchedulerJobUpdateRequest {
  name?: string;
  description?: string;
  priority?: number;
  site_id?: string;
  plan_id?: string;
  
  trigger_type?: 'cron' | 'event';
  cron?: string;
  dependency_config?: {
    on_plan_completed?: string;
    dynamic_frequency?: DynamicFrequencyConfig;
  };
  
  enabled?: boolean;
  status?: string;
}
