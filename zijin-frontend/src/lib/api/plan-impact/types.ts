/**
 * Plan Impact Analysis API 数据类型定义
 */

export interface PlanDependency {
  agent_key: string;
  agent_version_tag: string;
  alias_in_plan?: string;
  step_id?: string;
  step_order?: number;
}

export interface PlanDependenciesResponse {
  plan_key: string;
  plan_version_id: string;
  plan_version: string;
  dependencies: PlanDependency[];
}

export interface AgentImpactResponse {
  agent_key: string;
  impacted_plans: Array<{
    plan_key: string;
    plan_name?: string;
    plan_version: string;
    plan_version_id: string;
    alias_in_plan?: string;
    step_id?: string;
    step_order?: number;
  }>;
  impact_count: number;
}

