export interface ContentMetrics {
  pv: number;
  uv: number;
  avg_time_on_page: number;
  bounce_rate: number;
  conversion_rate: number;
  shares: number;
  comments: number;
}

export interface ContentPerformance {
  id: string;
  artifact_id?: string;
  run_id?: string;
  site_id: string;
  url: string;
  
  pv: number;
  uv: number;
  avg_time_on_page: number;
  bounce_rate: number;
  conversion_rate: number;
  shares: number;
  comments: number;
  
  performance_score?: number;
  
  period_start?: string;
  period_end?: string;
  created_at: string;
}

export interface CostReport {
  total_cost_usd: number;
  period_days: number;
  run_count: number;
  avg_cost_per_run: number;
  by_plan: Record<string, { cost: number; runs: number }>;
  by_day: Record<string, number>;
}

