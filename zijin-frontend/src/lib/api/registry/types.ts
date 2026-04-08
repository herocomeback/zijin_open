/**
 * Registry API 数据类型定义
 * 用于 Plans、Agents 等模块
 */

/**
 * 计划基础信息（兼容旧 UI 的视图模型，数据来自新 site_plan_*）
 */
export interface PlanRead {
  id: string;
  key?: string;
  name: string;
  version: string;
  description?: string;
  definition: string;
  status: PlanStatus;
  created_by?: string;
  updated_at: string;
  created_at: string;
}

/**
 * 计划状态
 */
export type PlanStatus = 'draft' | 'published' | 'archived';

/**
 * 创建计划请求（旧接口兼容，尚未迁移到新表）
 */
export interface PlanCreate {
  name: string;
  version: string;
  description?: string;
  definition: string;
  status?: PlanStatus;
  created_by?: string;
}

/**
 * 更新计划请求（旧接口兼容，尚未迁移到新表）
 */
export interface PlanUpdate {
  name?: string;
  version?: string;
  description?: string;
  definition?: string;
  status?: PlanStatus;
}

/**
 * 计划列表响应（兼容旧 UI 的视图模型）
 */
export interface PlanListResponse {
  plans: PlanRead[];
  total: number;
  limit: number;
  offset: number;
}

/**
 * 查询参数
 */
export interface PlansQueryParams {
  limit?: number;
  offset?: number;
  status?: PlanStatus;
  search?: string;
  sort_by?: string;
  order?: 'asc' | 'desc';
}

/**
 * 新表 site_plan_* 返回结构（仅内部映射使用）
 */
export interface SitePlanVersion {
  id?: string;
  version: string;
  commit_hash?: string;
  status: PlanStatus;
  is_latest: boolean;
  definition: string;
  topology_snapshot?: any;
  global_input_schema?: Record<string, any>;
  global_output_schema?: Record<string, any>;
  input_schema?: Record<string, any>;
  output_schema?: Record<string, any>;
  fingerprint?: string;
  created_at?: string;
  published_at?: string;
  dependencies?: PlanDependency[];
}

export interface SitePlan {
  id: string;
  key: string;
  name: string;
  description?: string;
  site_id?: string;
  site_config?: Record<string, any>;
  cron_schedule?: string;
  repo_url?: string;
  status: PlanStatus;
  owner_id?: string;
  created_by?: string;
  created_at?: string;
  updated_at?: string;
  latest_version?: SitePlanVersion;
  versions?: SitePlanVersion[];
}

export interface SitePlanCreatePayload {
  key: string;
  name: string;
  description?: string;
  status?: PlanStatus;
  site_id?: string;
  site_config?: Record<string, any>;
  cron_schedule?: string;
  repo_url?: string;
  owner_id?: string;
  created_by?: string;
  version: string;
  definition: string;
}

export interface SitePlanListResponse {
  items: SitePlan[];
  total: number;
  limit: number;
  offset: number;
}

export interface PlanDependency {
  id: string;
  agent_id: string;
  agent_key?: string;
  agent_module?: string;
  agent_version_tag: string;
  alias_in_plan?: string;
  step_id?: string;
  step_order?: number;
  input_mapping?: Record<string, any>;
  output_mapping?: Record<string, any>;
  error?: string;
  error_detail?: string;
}

export interface SitePlanValidateResponse {
  errors: Array<{
    agent_key?: string;
    agent_version_tag?: string;
    alias_in_plan?: string;
    step_order?: string;
    error: string;
    detail?: string;
  }>;
}

export interface PlanValidationRequest {
  definition: string;
}

export interface PlanValidationResponse {
  valid: boolean;
  normalized?: string;
  errors?: string[];
  plan?: Record<string, any>;
}

export interface PlanGenerateRequest {
  prompt: string;
  topic?: string;
  tone?: string;
  include_images?: boolean;
}

export interface PlanGenerateResponse {
  definition: string;
  summary: string;
  plan: Record<string, any>;
}

/**
 * 代理基础信息
 */
export interface AgentRead {
  id: string;
  module: string;
  agent_id: string;
  version: string;
  name?: string;
  description?: string;
  status: AgentStatus;
  source?: 'internal' | 'external';
  entry_point?: string;
  capabilities?: string[];
  dependencies?: string[];
  input_schema?: Record<string, any> | null;
  output_schema?: Record<string, any> | null;
  cost_tier?: string;
  metadata?: Record<string, any>;
  last_heartbeat_at?: string;
  health_status?: 'healthy' | 'degraded' | 'unhealthy';
  tags?: string[];
  // Agent 可见性扩展字段
  llm_config?: Record<string, any> | null;
  prompt_templates?: Record<string, any> | null;
  graph_definition?: {
    format?: 'mermaid' | 'langgraph' | 'simple';
    content?: string;
    nodes?: any[];
    edges?: any[];
  } | null;
  examples?: any[] | null;
  docs_url?: string | null;
  updated_at: string;
  created_at: string;
  llm_slots?: LLMSlotDefinition[] | null;
  fingerprint?: string | null;
}

/**
 * 代理状态
 */
export type AgentStatus = 'active' | 'inactive' | 'archived' | 'beta' | 'stable' | 'experimental' | 'draft' | 'pending_review' | 'published' | 'deprecated';

/**
 * 创建代理请求
 */
export interface AgentCreate {
  module: string;
  agent_id: string;
  version: string;
  status?: AgentStatus;
  name?: string;
  description?: string;
  entry_point: string;
  capabilities?: string[];
  dependencies?: string[];
  input_schema?: Record<string, any>;
  output_schema?: Record<string, any>;
  cost_tier?: string;
  metadata?: Record<string, any>;
  // Agent 可见性扩展字段
  llm_config?: Record<string, any> | null;
  prompt_templates?: Record<string, any> | null;
  graph_definition?: {
    format?: 'mermaid' | 'langgraph' | 'simple';
    content?: string;
    nodes?: any[];
    edges?: any[];
  } | null;
  examples?: any[] | null;
  docs_url?: string | null;
  node_configs_summary?: Record<string, any> | null;
  llm_gateway_token?: string | null;
  llm_slots?: LLMSlotDefinition[] | null;
}

/**
 * 更新代理请求
 */
export interface AgentUpdate {
  module?: string;
  agent_id?: string;
  version?: string;
  status?: AgentStatus;
  name?: string;
  description?: string;
  entry_point?: string;
  capabilities?: string[];
  dependencies?: string[];
  input_schema?: Record<string, any>;
  output_schema?: Record<string, any>;
  cost_tier?: string;
  metadata?: Record<string, any>;
}

/**
 * 代理列表响应
 */
export interface AgentListResponse {
  agents: AgentRead[];
  total: number;
  limit: number;
  offset: number;
}

// =============================
// New atomic_* registry schema
// =============================

export interface AtomicAgent {
  id: string;
  key: string;
  module?: string;
  name?: string;
  description?: string;
  repo_url?: string;
  owner_id?: string;
  created_at?: string;
  updated_at?: string;
  decision_id?: string; // 关联的 Meta-Agent 决策 ID（如果由 Meta-Agent 生成）
  latest_release_version?: string; // 最新发布版本号
  versions?: AtomicAgentVersion[];
}

export interface AtomicAgentVersion {
  id: string;
  version: string;
  commit_hash?: string;
  status: AgentStatus;
  is_latest: boolean;
  global_input_schema?: Record<string, any>;
  global_output_schema?: Record<string, any>;
  topology_json?: any;
  docker_image?: string;
  minio_snapshot_path?: string;
  fingerprint?: string;
  created_at?: string;
  published_at?: string;
  nodes?: AtomicAgentNode[];
  edges?: AtomicAgentEdge[];
}

export interface AtomicAgentCreate {
  key: string;
  module?: string;
  name?: string;
  description?: string;
  repo_url?: string;
  owner_id?: string;
}

export interface AtomicAgentVersionCreate {
  version: string;
  commit_hash?: string;
  status?: AgentStatus;
  is_latest?: boolean;
  global_input_schema?: Record<string, any>;
  global_output_schema?: Record<string, any>;
  topology_json?: any;
  docker_image?: string;
  minio_snapshot_path?: string;
  fingerprint?: string;
}

export interface AtomicAgentNodeIO {
  field_name: string;
  field_type: string;
  direction: string;
  is_required?: boolean;
  default_value?: Record<string, any> | null;
  description?: string | null;
  examples?: Record<string, any> | null;
}

export interface AtomicNodePrompt {
  prompt_type: string;
  content: string;
  variables?: string[] | null;
}

export interface AtomicNodeConfiguration {
  model_alias?: string | null;
  temperature?: number | null;
  max_tokens?: number | null;
  top_p?: number | null;
  extra_params?: Record<string, any> | null;
  enabled?: boolean;
}

export interface AtomicAgentNode {
  id?: string;
  node_key: string;
  node_type: string;
  name?: string | null;
  description?: string | null;
  position_x?: number | null;
  position_y?: number | null;
  inputs?: AtomicAgentNodeIO[];
  outputs?: AtomicAgentNodeIO[];
  prompts?: AtomicNodePrompt[];
  configuration?: AtomicNodeConfiguration | null;
}

export interface AtomicAgentEdge {
  source_node: string;
  target_node: string;
  condition_expr?: string | null;
  edge_type?: string;
}

export interface AtomicParsePreview {
  metadata: Record<string, any>;
  global_input_schema?: Record<string, any>;
  global_output_schema?: Record<string, any>;
  nodes: AtomicAgentNode[];
  edges: AtomicAgentEdge[];
  topology_json?: any;
  docker_image?: string | null;
  minio_snapshot_path?: string | null;
  fingerprint?: string | null;
  warnings?: string[];
  variables_map?: Record<
    string,
    Array<{
      name: string;
      source?: string | null;
      required?: boolean;
      type?: string;
      default?: any;
    }>
  >;
}

export interface AtomicAgentSchema {
  input_schema?: Record<string, any>;
  output_schema?: Record<string, any>;
  version?: string;
}

export interface AgentHeartbeatRequest {
  agent_id: string;
  module: string;
  version: string;
  health_status?: 'healthy' | 'degraded' | 'unhealthy';
  metadata?: Record<string, any>;
}

/**
 * 代理查询参数
 */
export interface AgentsQueryParams {
  limit?: number;
  offset?: number;
  module?: string;
  status?: AgentStatus;
  source?: 'internal' | 'external';
  search?: string;
  health_status?: 'healthy' | 'degraded' | 'unhealthy';
}

/**
 * 站点状态
 */
export type SiteStatus = 'active' | 'paused' | 'archived';

/**
 * 站点信息
 */
export interface SiteRead {
  id: string;
  name: string;
  url: string;
  status: SiteStatus;
  constitution?: Record<string, any>;
  default_plan_id?: string | null;
  meta?: Record<string, any>;
  created_at: string;
  updated_at: string;
}

// Re-export as Site for backward compatibility if needed
export type Site = SiteRead;

/**
 * 创建站点请求
 */
export interface SiteCreate {
  name: string;
  url: string;
  status?: SiteStatus;
  constitution?: Record<string, any>;
  default_plan_id?: string | null;
  meta?: Record<string, any>;
}

/**
 * 更新站点请求
 */
export interface SiteUpdate {
  name?: string;
  url?: string;
  status?: SiteStatus;
  constitution?: Record<string, any>;
  default_plan_id?: string | null;
  meta?: Record<string, any>;
}

/**
 * 站点列表响应
 */
export interface SiteListResponse {
  sites: SiteRead[];
  total: number;
  limit: number;
  offset: number;
}

/**
 * 站点查询参数
 */
export interface SitesQueryParams {
  limit?: number;
  offset?: number;
  status?: SiteStatus;
  search?: string;
}

/**
 * Prompt 资产
 */
export interface PromptRead {
  id: string;
  name: string;
  version: string;
  status: 'draft' | 'active' | 'deprecated';
  system_prompt?: string;
  user_prompt_template: string;
  variables?: Array<{ name: string; type: string; required?: boolean }>;
  description?: string;
  category?: string;
  tags?: string[];
  created_by?: string;
  created_at: string;
  updated_at: string;
}

/**
 * 创建 Prompt 请求
 */
export interface PromptCreate {
  name: string;
  version: string;
  status?: 'draft' | 'active' | 'deprecated';
  system_prompt?: string;
  user_prompt_template: string;
  variables?: Array<{ name: string; type: string; required?: boolean }>;
  description?: string;
  category?: string;
  tags?: string[];
  created_by?: string;
}

/**
 * 更新 Prompt 请求
 */
export interface PromptUpdate {
  status?: 'draft' | 'active' | 'deprecated';
  system_prompt?: string;
  user_prompt_template?: string;
  variables?: Array<{ name: string; type: string; required?: boolean }>;
  description?: string;
  category?: string;
  tags?: string[];
}

/**
 * Prompt 列表响应
 */
export interface PromptListResponse {
  prompts: PromptRead[];
  total: number;
  limit: number;
  offset: number;
}

/**
 * Prompt 查询参数
 */
export interface PromptsQueryParams {
  limit?: number;
  offset?: number;
  category?: string;
  status?: string;
  search?: string;
}

/**
 * Prompt 绑定信息
 */
export interface PromptBindingInfo {
  agent_id: string;
  agent_name?: string;
  agent_version: string;
  node_id: string;
  binding_type: string;
}

/**
 * Prompt 绑定关系列表响应
 */
export interface PromptBindingListResponse {
  prompt: PromptRead;
  bindings: PromptBindingInfo[];
}

export interface PromptVariable {
  name: string;
  type?: string;
  description?: string;
  required?: boolean;
  default_value?: string;
}

export interface AgentPromptSnapshot {
  slot_name: string;
  system_prompt?: string | null;
  user_prompt_template: string;
  prompt_hash: string;
  semantic_hash?: string | null;
  variables?: PromptVariable[] | null;
}

/**
 * Agent Prompt 快照响应
 */
export interface AgentPromptListResponse {
  agent_id: string;
  agent_key: string;
  version: string;
  prompts: Record<string, AgentPromptSnapshot>;
}

/**
 * Agent 节点配置
 */
export interface AgentNodeConfigRead {
  id: string;
  agent_id: string;
  node_id: string;
  llm_route?: string;
  llm_temperature?: number;
  llm_top_p?: number;
  llm_max_tokens?: number;
  llm_provider?: string;
  llm_model?: string;
  credential_id?: string;
  llm_timeout_ms?: number;
  enabled?: boolean;
  prompt_id?: string;
  prompt_version?: string;
  config?: Record<string, any>;
}

/**
 * Agent 配置集
 */
export interface AgentConfigSetRead {
  id: string;
  agent_id: string;
  name: string;
  description?: string;
  node_overrides?: Record<string, any>;
}

/**
 * Agent 资源绑定响应
 */
export interface AgentBindingResponse {
  agent_id: string;
  agent_name?: string;
  agent_version: string;
  node_configs: AgentNodeConfigRead[];
  config_sets: AgentConfigSetRead[];
  prompts: Array<{
    prompt_id: string;
    prompt_name: string;
    prompt_version: string;
    node_id: string;
    binding_type: string;
  }>;
}

/**
 * Agent 版本差异项
 */
export interface AgentVersionDiff {
  field: string;
  path: string;
  old_value?: any;
  new_value?: any;
  change_type: 'added' | 'removed' | 'modified';
}

export interface PromptVersionDiff {
  changed: boolean;
  from_hash?: string | null;
  to_hash?: string | null;
  diff?: {
    removed: string[];
    added: string[];
  } | null;
}

/**
 * Agent 版本对比响应
 */
export interface AgentVersionCompareResponse {
  agent_id: string;
  version1: string;
  version2: string;
  agent1?: AgentRead;
  agent2?: AgentRead;
  diffs: AgentVersionDiff[];
  node_config_diffs: Array<{
    node_id: string;
    change_type: 'added' | 'removed' | 'modified';
    config?: any;
    old_config?: any;
    new_config?: any;
  }>;
  prompt_binding_diffs: Array<{
    node_id: string;
    prompt_id: string;
    prompt_name: string;
    change_type: 'added' | 'removed' | 'modified';
    old_version?: string;
    new_version?: string;
  }>;
  prompt_changes?: Record<string, PromptVersionDiff>;
}

// ===== LLM Slot Types =====

export interface LLMSlotDefinition {
  name: string;
  description?: string;
  required?: boolean;
  default_model?: string;
  default_temperature?: number;
  default_max_tokens?: number;
  default_top_p?: number;
  capabilities?: string[];
  min_context_length?: number;
  supports_streaming?: boolean;
}

export interface LLMSlotConfig {
  provider?: string;
  model?: string;
  credential_id?: string;
  temperature?: number;
  max_tokens?: number;
  top_p?: number;
  timeout_ms?: number;
  enabled?: boolean;
}

export interface LLMSlotWithConfig extends LLMSlotDefinition {
  current_config?: LLMSlotConfig;
  configured: boolean;
}

export interface AgentLLMSlotsResponse {
  agent_id: string;
  agent_name: string;
  llm_slots: LLMSlotWithConfig[];
}

export interface UpdateSlotConfigRequest {
  slots: Record<string, LLMSlotConfig>;
}

export interface UpdateSlotConfigResponse {
  success: boolean;
  updated_slots: string[];
  config_version: string;
}

export interface AgentLLMConfigResponse {
  agent_id: string;
  agent_name: string;
  slots: Record<string, LLMSlotConfig>;
  config_version: string;
  gateway_url: string;
}
