export interface RouteEntry {
  provider: string;
  model: string;
  credential_id: string;  // 凭证 ID（必需）
  weight?: number;
}

export interface ModelRoute {
  id?: string;
  alias: string;
  display_name?: string;
  routes: RouteEntry[];
  fallback_chain?: RouteEntry[];
  policy_tags?: string[];
  enabled?: boolean;
  notes?: string;
  updated_at?: string;
  updated_by?: string;
}

export interface ModelRouteList {
  items: ModelRoute[];
  next_cursor?: string | null;
}

export interface TestRouteResponse {
  selected?: RouteEntry;
  fallback: RouteEntry[];
  reason?: string;
  trace?: Record<string, any>;
}

export interface CredentialMeta {
  id: string;
  provider: string;
  label: string;
  status: 'active' | 'disabled' | 'pending_rotation';
  scopes: string[];
  api_key_masked?: string;
  organization_id?: string | null;
  metadata?: Record<string, any>;
  created_at: string;
  updated_at: string;
  last_rotated_at?: string | null;
  created_by?: string | null;
}

export interface CredentialCreate {
  provider: string;
  label: string;
  secret: string;
  scopes: string[];
  metadata?: Record<string, any>;
  organization_id?: string;
}

export type CredentialPatch =
  | { op: 'disable' }
  | { op: 'enable' }
  | { op: 'rotate'; secret: string }
  | {
      op: 'update';
      label?: string;
      scopes?: string[];
      organization_id?: string;
      metadata?: Record<string, any>;
    };

export interface CredentialList {
  items: CredentialMeta[];
  next_cursor?: string | null;
}

export type QuotaSubjectType = 'agent' | 'site' | 'model';

export interface QuotaRule {
  id: string;
  subject_type: QuotaSubjectType;
  subject_id: string;
  limit_rpm?: number | null;
  limit_tpm?: number | null;
  daily_token_cap?: number | null;
  daily_cost_cap_usd?: number | null;
  enabled: boolean;
  notes?: string | null;
  created_at: string;
  updated_at: string;
}

export interface QuotaRuleCreate {
  subject_type: QuotaSubjectType;
  subject_id: string;
  limit_rpm?: number | null;
  limit_tpm?: number | null;
  daily_token_cap?: number | null;
  daily_cost_cap_usd?: number | null;
  enabled?: boolean;
  notes?: string | null;
}

export type QuotaRuleUpdate = Partial<Omit<QuotaRule, 'id' | 'subject_type' | 'subject_id' | 'created_at' | 'updated_at'>>;

export interface QuotaRuleList {
  items: QuotaRule[];
  next_cursor?: string | null;
}

export interface UsageBreakdown {
  prompt_tokens: number;
  completion_tokens: number;
  total_tokens: number;
}

export interface RouteDecisionAttempt {
  timestamp: string;
  provider: string;
  model: string;
  status: 'success' | 'error';
  latency_ms: number;
  error_code?: string | null;
}

export interface RouteDecision {
  selected: { provider: string; model: string };
  attempts: RouteDecisionAttempt[];
  fallback_path: Array<{ provider: string; model: string }>;
}

export interface LogItem {
  request_id: string;
  timestamp: string;
  agent?: string;
  site_id?: string;
  model_alias: string;
  routed_provider: string;
  routed_model: string;
  status: 'success' | 'error';
  latency_ms: number;
  usage: UsageBreakdown;
  cost_usd: number;
  error_code?: string | null;
}

export interface LogItemList {
  items: LogItem[];
  next_cursor?: string | null;
}

export interface LogDetail extends LogItem {
  metadata?: Record<string, any>;
  route_decision?: RouteDecision;
  provider_error?: string | null;
}

export interface LogsQueryParams {
  from?: string;
  to?: string;
  agent?: string;
  site_id?: string;
  model_alias?: string;
  provider?: string;
  status?: 'success' | 'error';
  q?: string;
  limit?: number;
  cursor?: string;
}

export interface StatsOverview {
  totals: {
    requests: number;
    tokens: number;
    cost_usd: number;
    error_rate: number;
  };
  top_models: Array<{ key: string; requests: number; cost_usd: number }>;
  top_agents: Array<{ key: string; requests: number; cost_usd: number }>;
  top_errors: Array<{ code: string; count: number }>;
}

export interface TimeseriesPoint {
  t: string;
  v: number;
}

export interface TimeseriesSeries {
  key: string;
  points: TimeseriesPoint[];
}

export interface TimeseriesResponse {
  series: TimeseriesSeries[];
}

export interface TimeseriesQueryParams {
  from?: string;
  to?: string;
  bucket?: '1m' | '5m' | '1h' | '1d';
  metric?: 'requests' | 'tokens' | 'cost' | 'latency' | 'error_rate';
  group_by?: 'model_alias' | 'agent' | 'provider';
}

export type ChatRole = 'system' | 'user' | 'assistant' | 'tool';

export interface ChatMessage {
  role: ChatRole;
  content: string;
}

export interface PlaygroundChatRequest {
  model: string;
  messages: ChatMessage[];
  temperature?: number;
  max_tokens?: number;
  stream?: boolean;
}

export interface PlaygroundChatResponse {
  route?: {
    provider: string;
    model: string;
  };
  response: Record<string, any>;
}

export interface PlaygroundEmbeddingsRequest {
  model: string;
  input: string | string[];
  dimensions?: number;
}

export interface PlaygroundEmbeddingsResponse {
  route?: {
    provider: string;
    model: string;
  };
  response: {
    data: Array<{ embedding: number[]; index: number; object: string }>;
    usage: {
      prompt_tokens: number;
      total_tokens: number;
      cost_usd: number;
    };
  };
}

export interface PlaygroundImagesRequest {
  model: string;
  prompt: string;
  n?: number;
  size?: string;
  quality?: string;
  style?: string;
}

export interface PlaygroundImagesResponse {
  route?: {
    provider: string;
    model: string;
  };
  response: {
    data: Array<{ url: string; revised_prompt?: string }>;
    usage: {
      cost_usd: number;
    };
  };
}
