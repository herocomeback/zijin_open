/**
 * Meta-Agent API 数据类型定义（对齐后端 schema）
 */

// ============================
// Review types
// ============================

export interface ReviewIssue {
  id: string;
  severity: 'blocking' | 'warning' | 'info';
  category: string;
  title: string;
  description: string;
  location?: {
    file: string;
    line_start?: number;
    line_end?: number;
  };
  suggestion?: string;
  code_snippet?: string;
  suggested_fix?: string;
}

export interface ReviewSuggestion {
  id: string;
  category: string;
  title: string;
  description: string;
  priority?: 'high' | 'medium' | 'low';
}

export interface ReviewSummary {
  completeness_score: number;
  quality_score: number;
  ready_for_release?: boolean;
  blocking_issues_count: number;
  warning_issues_count: number;
  suggestion_count: number;
  overall_assessment?: string;
}

export interface MetaAgentReviewRead {
  id: string;
  agent_id: string;
  decision_id?: string;
  review_type: 'initial_review' | 'release_review' | 'manual_review';
  source: string;
  commit_sha?: string;
  code_snapshot?: Record<string, any>;
  summary: ReviewSummary;
  issues: ReviewIssue[];
  suggestions: ReviewSuggestion[];
  passed?: boolean;
  llm_model?: string;
  llm_tokens_used?: number;
  llm_cost_usd?: number;
  review_time_ms?: number;
  created_at: string;
}

export interface MetaAgentReviewRequest {
  source?: string;
  version?: string;
  commit_sha?: string;
  credential_id?: string;
}

export interface MetaAgentReviewResponse {
  review_id: string;
  agent_id: string;
  review_type: string;
  summary: ReviewSummary;
  issues: ReviewIssue[];
  suggestions: ReviewSuggestion[];
  passed?: boolean;
  llm_metadata?: {
    model: string;
    tokens_used: number;
    cost_usd: number;
    latency_ms: number;
  };
}

// ============================
// Agent Test Run types
// ============================

export interface AgentTestRunCreate {
  input: Record<string, any>;
  credential_id?: string;
  node_config_overrides?: Record<string, NodeLLMConfig>;
  timeout_seconds?: number;
  branch?: string;
  commit_sha?: string;
}

export interface NodeLLMConfig {
  credential_id?: string;
  model_alias?: string;
  temperature?: number;
  max_tokens?: number;
  top_p?: number;
  timeout_ms?: number;
}

export interface AgentTestRunResponse {
  id: string;
  status: string;
  message?: string;
  estimated_wait_seconds?: number;
}

export interface LLMCallRecord {
  call_id: string;
  slot: string;
  model: string;
  messages: Array<{ role: string; content: string }>;
  response_content: string;
  usage?: {
    prompt_tokens: number;
    completion_tokens: number;
    total_tokens: number;
  };
  cost_usd: number;
  latency_ms: number;
  timestamp: string;
}

export interface AgentTestRunRead {
  id: string;
  agent_id: string;
  version_id?: string;
  test_input: Record<string, any>;
  credential_id?: string;
  node_config_overrides?: Record<string, NodeLLMConfig>;
  timeout_seconds: number;
  commit_sha?: string;
  branch: string;
  status: string;
  started_at?: string;
  completed_at?: string;
  output?: Record<string, any>;
  error_message?: string;
  error_type?: string;
  stdout?: string;
  stderr?: string;
  llm_calls: LLMCallRecord[];
  total_tokens: number;
  total_cost_usd: number;
  execution_time_ms?: number;
  code_fetch_time_ms?: number;
  created_by?: string;
  created_at: string;
  updated_at: string;
}

export interface AgentTestRunSummary {
  id: string;
  status: string;
  commit_sha?: string;
  execution_time_ms?: number;
  total_tokens: number;
  total_cost_usd: number;
  error_message?: string;
  created_at: string;
}

export interface AgentTestRunHistoryResponse {
  items: AgentTestRunSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface AtomicAgentTemplateRead {
  id: string;
  key: string;
  name: string;
  description?: string;
  template_content: string;
  category?: string;
  required_variables?: Record<string, any>;
  supported_tools?: string[];
  example_config?: Record<string, any>;
  example_output?: string;
  is_builtin: boolean;
  is_active: boolean;
  created_at?: string;
  updated_at?: string;
}

export interface StandardToolRead {
  id: string;
  key: string;
  name: string;
  description?: string;
  package_name: string;
  import_path: string;
  class_name: string;
  config_schema?: Record<string, any>;
  default_config?: Record<string, any>;
  category?: string;
  tags?: string[];
  embedding_text?: string;
  compatible_templates?: string[];
  requires_api_key: boolean;
  is_active: boolean;
  created_at?: string;
}

export interface MetaAgentPromptRead {
  id: string;
  key: string;
  name?: string;
  description?: string;
  system_prompt: string;
  user_prompt_template?: string;
  version: string;
  is_active: boolean;
  traffic_weight: number;
  avg_acceptance_rate?: number;
  avg_confidence_score?: number;
  total_uses: number;
  created_at?: string;
  updated_at?: string;
}

export interface MetaAgentDecisionRead {
  id: string;
  agent_id?: string;
  user_request: string;
  conversation_context?: Record<string, any>;
  selected_template?: string;
  generated_config?: Record<string, any>;
  selected_tools?: string[];
  llm_model?: string;
  llm_prompt?: string;
  llm_response?: string;
  llm_tokens_used?: number;
  llm_cost_usd?: number;
  decision_time_ms?: number;
  confidence_score?: number;
  was_accepted?: boolean;
  user_feedback?: string;
  rejection_reason?: string;
  created_at?: string;
}

export interface MetaAgentGenerateRequest {
  user_request: string;
  conversation_context?: Record<string, any>;
  preferred_template?: string;
  preferred_tools?: string[];
  credential_id?: string;
}

export interface MetaAgentGenerateResponse {
  decision_id: string;
  selected_template?: string;
  generated_config?: Record<string, any>;
  selected_tools?: string[];
  confidence_score?: number;
  generated_code?: string;
  code_files?: Record<string, string>;
  gitea?: {
    repo_url: string;
    clone_url: string;
    web_url: string;
    owner: string;
    name: string;
    full_name: string;
  };
  agent_id?: string;
  agent_key?: string;
  code_preview?: {
    main_file?: string;
    files?: string[];
  };
  initial_review?: {
    review_id?: string;
    summary: ReviewSummary;
    issues: ReviewIssue[];
    suggestions: ReviewSuggestion[];
  };
}

// ============================
// Version Management types
// ============================

export interface SnapshotRead {
  id: string;
  agent_id: string;
  version: string;
  snapshot_type: 'design' | 'release';
  git_tag: string;
  git_commit_sha: string;
  topology_snapshot: TopologySnapshot;
  input_schema?: Record<string, any> | null;
  output_schema?: Record<string, any> | null;
  dependencies?: Dependencies | null;
  code_stats?: CodeStats | null;
  description?: string | null;
  source: 'ai_generated' | 'human_refined';
  created_by?: string | null;
  created_at: string;
}

export interface TopologySnapshot {
  nodes: TopologyNode[];
  edges: TopologyEdge[];
  entry_node?: string | null;
  exit_node?: string | null;
}

export interface TopologyNode {
  id: string;
  type: 'agent' | 'tool' | 'llm_call' | 'adapter' | 'unknown';
  name: string;
  config: Record<string, any>;
  position?: { x: number; y: number };
}

export interface TopologyEdge {
  from: string;
  to: string;
  label?: string;
}

export interface Dependencies {
  agents?: AgentDependency[];
  tools?: ToolDependency[];
  external_apis?: ExternalAPIDependency[];
  python_packages?: string[];
}

export interface AgentDependency {
  agent_key: string;
  version?: string;
  usage?: string;
}

export interface ToolDependency {
  tool_key: string;
  version?: string;
  usage?: string;
}

export interface ExternalAPIDependency {
  name: string;
  endpoint?: string;
  auth_type?: string;
}

export interface CodeStats {
  total_files: number;
  total_lines: number;
  by_language?: Record<string, { files: number; lines: number }>;
  entry_file?: string | null;
  last_modified?: string | null;
}

export interface RuntimeInfo {
  agent_id: string;
  agent_key: string;
  repo_url: string;
  branch: string;
  latest_commit: {
    sha: string;
    message: string;
    author: string;
    date: string;
  };
  current_topology?: TopologySnapshot | null;
  current_input_schema?: Record<string, any> | null;
  current_output_schema?: Record<string, any> | null;
  latest_release?: {
    snapshot_id: string;
    version: string;
    git_tag: string;
    released_at: string;
    commit_hash?: string;  // 发布版本的 commit hash
  } | null;
}

export interface SnapshotSummary {
  snapshot_id: string;
  version: string;
  snapshot_type: string;
  git_tag: string;
}

export interface VersionDiff {
  left: SnapshotSummary;
  right: SnapshotSummary;
  diff: {
    topology: TopologyDiff;
    input_schema: SchemaDiff;
    output_schema: SchemaDiff;
    dependencies: DependenciesDiff;
    code_stats: CodeStatsDiff;
  };
  summary: string;
}

export interface TopologyDiff {
  added_nodes: TopologyNode[];
  removed_nodes: TopologyNode[];
  modified_nodes: Array<{ id: string; left: TopologyNode; right: TopologyNode }>;
  added_edges: TopologyEdge[];
  removed_edges: TopologyEdge[];
}

export interface SchemaDiff {
  added_fields: Array<{ name: string; schema: any }>;
  removed_fields: Array<{ name: string; schema: any }>;
  modified_fields: Array<{ name: string; left: any; right: any }>;
}

export interface DependenciesDiff {
  changed: boolean;
  left: Dependencies;
  right: Dependencies;
}

export interface CodeStatsDiff {
  files_diff: number;
  lines_diff: number;
  left: CodeStats;
  right: CodeStats;
}

export interface SnapshotListResponse {
  items: SnapshotRead[];
  total: number;
  page: number;
  page_size: number;
}

export interface DesignVersionCreate {
  version: string;
  description?: string;
  source?: 'ai_generated' | 'human_refined';
  topology?: Record<string, any>;
  input_schema?: Record<string, any>;
  output_schema?: Record<string, any>;
}

export interface ReleaseVersionCreate {
  version: string;
  description: string;
  base_commit?: string;
}
