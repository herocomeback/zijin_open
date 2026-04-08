/**
 * Plan-Architect API 数据类型定义（对齐后端 schema）
 */

export interface AdapterNodeRead {
  id: string;
  key: string;
  name: string;
  description?: string;
  adapter_type: string;
  input_schema: Record<string, any>;
  output_schema: Record<string, any>;
  implementation_code: string;
  embedding_text?: string;
  is_builtin: boolean;
  is_active: boolean;
  created_at?: string;
}

export interface PlanArchitectSessionRead {
  id: string;
  user_request: string;
  user_id?: string;
  credential_id?: string;
  
  // 4 节点流程的新字段
  decomposed_tasks?: {
    understanding?: string;
    tasks?: Array<{
      id: string;
      description: string;
      required_capabilities: string[];
      expected_input_types?: string[];
      expected_output_types?: string[];
      depends_on?: string[];
    }>;
    notes?: string;
  };
  candidate_agents?: Record<string, Array<{
    agent_key: string;
    name: string;
    description: string;
    capabilities: string[];
    input_schema?: Record<string, any>;
    output_schema?: Record<string, any>;
    version: string;
    status: string;
    match_score: number;
    agent_id?: string;
    version_id?: string;
  }>>;
  select_result?: {
    selections?: Array<{
      task_id: string;
      selected_agent: {
        agent_key: string;
        version: string;
      };
      reason?: string;
      confidence?: 'high' | 'medium' | 'low';
      alternatives?: Array<{
        agent_key: string;
        version: string;
        why_not?: string;
      }>;
    }>;
    unmatched_tasks?: Array<{
      task_id: string;
      reason: string;
      suggestion?: string;
    }>;
    overall_confidence?: 'high' | 'medium' | 'low';
  };
  validate_result?: {
    is_compatible: boolean;
    compatibility_checks?: Array<{
      from_agent: string;
      to_agent: string;
      field_mappings?: Array<{
        source_field: string;
        target_field: string;
        compatibility: 'compatible' | 'needs_adapter' | 'incompatible';
        adapter_suggestion?: string;
      }>;
      missing_fields?: string[];
      issues?: string[];
    }>;
    suggested_adapters?: Array<{
      insert_after: string;
      adapter_type: string;
      adapter_config?: Record<string, any>;
    }>;
    overall_assessment?: string;
  };
  error_stage?: string;
  
  // 向后兼容的旧字段
  retrieval_results?: Record<string, any>;
  assembled_plan?: {
    plan_dsl?: Record<string, any> | string;  // 新格式：plan_dsl
    dsl?: Record<string, any> | string;  // 旧格式：dsl（向后兼容）
    metadata?: Record<string, any>;  // 旧格式：metadata（向后兼容）
    execution_order?: string[];
    parallel_groups?: string[][];
    estimated_duration_seconds?: number;
    notes?: string;
  };
  compatibility_issues?: Array<{
    source_node: string;
    target_node: string;
    source_output_type: string;
    target_input_type: string;
    adapter_key: string;
    reason: string;
  }>;
  inserted_adapters?: Array<{
    adapter_key: string;
    position: string;
    reason: string;
  }>;
  llm_calls?: Array<{
    stage: string;
    model: string;
    tokens_used?: number;
    tokens?: number;
    cost_usd?: number;
    timestamp?: number;
  }>;
  total_tokens?: number;
  total_cost_usd?: number;
  generation_time_ms?: number;
  status: 'created' | 'decomposing' | 'decomposed' | 'selecting' | 'selected' | 'validating' | 'validated' | 'assembling' | 'proposed' | 'thinking' | 'accepted' | 'rejected' | 'completed' | 'error';
  was_accepted?: boolean;
  user_modifications?: Record<string, any>;
  rejection_reason?: string;
  created_plan_id?: string;
  created_at?: string;
  completed_at?: string;
}

export interface SchemaCompatibilityRuleRead {
  id: string;
  source_type: string;
  target_type: string;
  is_compatible: boolean;
  adapter_key?: string;
  conversion_description?: string;
  created_at?: string;
}

export interface CompatibilityCheckResponse {
  is_compatible: boolean;
  adapter_key?: string;
  conversion_description?: string;
  alternative_adapters?: string[];
}

export interface PlanArchitectSessionCreate {
  user_request: string;
  user_id?: string;
  credential_id?: string;
}
