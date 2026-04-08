/**
 * Insights API 数据结构
 */

export type InsightSeverity = 'info' | 'warning' | 'critical' | 'success';
export type InsightStatus = 'open' | 'resolved';

export interface InsightResourceRef {
  id: string;
  type: 'run' | 'plan' | 'site' | 'job';
}

export interface Insight {
  id: string;
  title: string;
  description: string;
  severity: InsightSeverity;
  status: InsightStatus;
  created_at: string;
  updated_at?: string;
  run_id?: string;
  plan_id?: string;
  site_id?: string;
  tags?: string[];
  primary_metric?: string;
  next_action?: string;
  references?: InsightResourceRef[];
}

export type InsightList = Insight[];

export interface InsightsQueryParams {
  severity?: InsightSeverity;
  status?: InsightStatus;
  search?: string;
  limit?: number;
  site_id?: string;
  plan_id?: string;
  run_id?: string;
}
