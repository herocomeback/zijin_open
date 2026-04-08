/**
 * 平台 LLM 引擎配置类型定义
 */
export interface PlatformEngineConfig {
  id: string;
  key: string;
  engine_type: string; // 原 agent_type
  stage: string;
  name: string | null;
  description: string | null;
  system_prompt: string;
  user_prompt_template: string | null;
  model_alias: string;
  temperature: number;
  max_tokens: number;
  top_p: number | null; // 新增
  timeout_ms: number | null; // 新增
  credential_id: string | null; // 新增
  variables: Record<string, string> | null;
  is_active: boolean;
  updated_by: string | null; // 新增
  last_tested_at: string | null; // 新增
  created_at: string;
  updated_at: string;
}

export interface CreateEngineConfigRequest {
  engine_type: string;
  stage: string;
  key?: string;
  name?: string | null;
  description?: string | null;
  system_prompt: string;
  user_prompt_template?: string | null;
  model_alias?: string | null;
  temperature?: number | null;
  max_tokens?: number | null;
  top_p?: number | null;
  timeout_ms?: number | null;
  credential_id?: string | null;
  variables?: Record<string, string> | null;
  is_active?: boolean | null;
}

export interface UpdateEngineConfigRequest {
  name?: string | null;
  description?: string | null;
  system_prompt?: string | null;
  user_prompt_template?: string | null;
  model_alias?: string | null;
  temperature?: number | null;
  max_tokens?: number | null;
  top_p?: number | null;
  timeout_ms?: number | null;
  credential_id?: string | null;
  variables?: Record<string, string> | null;
  is_active?: boolean | null;
}

export interface EngineConfigListResponse {
  items: PlatformEngineConfig[];
  total: number;
}

export interface TestConfigRequest {
  test_input?: Record<string, any>;
  dry_run?: boolean;
}

export interface TestConfigResponse {
  success: boolean;
  response?: string | null;
  error?: string | null;
  usage?: Record<string, any> | null;
  latency_ms?: number | null;
}

export interface DefaultTemplate {
  engine_type: string;
  stage: string;
  name: string;
  description: string;
  system_prompt: string;
  user_prompt_template?: string;
  model_alias: string;
  temperature: number;
  max_tokens: number;
  top_p?: number;
  timeout_ms?: number;
  variables?: Record<string, string>;
}

export interface DefaultTemplatesResponse {
  templates: Record<string, DefaultTemplate>;
}

