/**
 * Registry API 端点封装
 * Plans、Agents 等模块的统一端点定义
 * 使用独立的 registryApi 客户端，前缀：/api/v1/registry
 */

import { makeRequest } from './client';
import type {
  PlanRead,
  PlanCreate,
  PlanUpdate,
  PlanListResponse,
  PlansQueryParams,
  PlanValidationRequest,
  PlanValidationResponse,
  PlanGenerateRequest,
  PlanGenerateResponse,
  AgentRead,
  AgentCreate,
  AgentUpdate,
  AgentListResponse,
  AgentsQueryParams,
  SiteRead,
  SiteCreate,
  SiteUpdate,
  SiteListResponse,
  SitesQueryParams,
  PromptRead,
  PromptCreate,
  PromptUpdate,
  PromptListResponse,
  PromptsQueryParams,
  PromptBindingListResponse,
  AgentPromptListResponse,
  AgentBindingResponse,
  AgentConfigSetRead,
  AgentNodeConfigRead,
  AgentVersionCompareResponse,
  AgentLLMSlotsResponse,
  UpdateSlotConfigRequest,
  UpdateSlotConfigResponse,
  SitePlanListResponse,
  SitePlan,
  SitePlanVersion,
  SitePlanCreatePayload,
  AtomicAgent,
  AtomicAgentCreate,
  AtomicAgentVersion,
  AtomicAgentVersionCreate,
  AtomicAgentSchema,
  AtomicAgentNode,
  AgentStatus,
  AtomicParsePreview,
  SitePlanValidateResponse,
} from './types';

export * from './types';
export * from './agents';

/**
 * 获取计划列表
 */
export async function listPlans(params?: PlansQueryParams, signal?: AbortSignal): Promise<PlanListResponse> {
  const res = await makeRequest<SitePlanListResponse>('GET', '/site-plans', { params, signal });
  const plans = res.items.map(mapSitePlanToPlanRead);
  return {
    plans,
    total: res.total,
    limit: res.limit,
    offset: res.offset,
  };
}

export const getPlans = listPlans;

export async function listSitePlansRaw(
  params?: PlansQueryParams,
  signal?: AbortSignal,
): Promise<SitePlanListResponse> {
  return makeRequest<SitePlanListResponse>('GET', '/site-plans', { params, signal });
}

/**
 * 获取单个计划详情
 */
export async function getPlan(planIdOrKey: string): Promise<PlanRead> {
  const data = await makeRequest<SitePlan>('GET', `/site-plans/${planIdOrKey}`);
  const withVersions = data as SitePlan & { versions?: SitePlanVersion[] };
  const latest = withVersions.latest_version || withVersions.versions?.find((v) => v.is_latest);
  if (withVersions.versions && !withVersions.latest_version && latest) {
    data.latest_version = latest;
  }
  return mapSitePlanToPlanRead(data);
}

export async function getSitePlanRaw(planIdOrKey: string): Promise<SitePlan> {
  return makeRequest<SitePlan>('GET', `/site-plans/${planIdOrKey}`);
}

/**
 * 创建计划
 */
export async function createPlan(data: PlanCreate): Promise<PlanRead> {
  const body = {
    key: data.name,
    name: data.name,
    description: data.description,
    status: data.status || 'draft',
  };
  const plan = await makeRequest<SitePlan>('POST', '/site-plans', { body });
  // 创建首个版本，沿用旧模型的 version/definition
  await makeRequest<SitePlanVersion>('POST', `/site-plans/${plan.key}/versions`, {
    body: {
      version: data.version,
      definition: data.definition,
      status: data.status || 'draft',
      is_latest: true,
    },
  });
  const full = await makeRequest<SitePlan>('GET', `/site-plans/${plan.key}`);
  return mapSitePlanToPlanRead(full);
}

/**
 * 更新计划
 */
export async function updatePlan(planKey: string, data: PlanUpdate): Promise<PlanRead> {
  // 更新元信息（非版本字段）
  await makeRequest<SitePlan>('PUT', `/site-plans/${planKey}`, {
    body: {
      name: data.name,
      description: data.description,
      status: data.status,
    },
  });

  if (data.definition && data.version) {
    await makeRequest<SitePlanVersion>('POST', `/site-plans/${planKey}/versions`, {
      body: {
        version: data.version,
        definition: data.definition,
        status: data.status || 'draft',
        is_latest: true,
      },
    });
  }

  const plan = await makeRequest<SitePlan>('GET', `/site-plans/${planKey}`);
  return mapSitePlanToPlanRead(plan);
}

export async function createSitePlanWithVersion(payload: SitePlanCreatePayload): Promise<SitePlan> {
  const plan = await makeRequest<SitePlan>('POST', '/site-plans', {
    body: {
      key: payload.key,
      name: payload.name,
      description: payload.description,
      status: payload.status || 'draft',
      site_id: payload.site_id,
      site_config: payload.site_config,
      cron_schedule: payload.cron_schedule,
      repo_url: payload.repo_url,
      owner_id: payload.owner_id,
      created_by: payload.created_by,
    },
  });

  await makeRequest<SitePlanVersion>('POST', `/site-plans/${plan.key}/versions`, {
    body: {
      version: payload.version,
      definition: payload.definition,
      status: payload.status || 'draft',
      is_latest: true,
    },
  });

  return makeRequest<SitePlan>('GET', `/site-plans/${plan.key}`);
}

/**
 * 删除计划
 */
export async function deletePlan(planIdOrKey: string): Promise<void> {
  return makeRequest<void>('DELETE', `/site-plans/${planIdOrKey}`);
}

export async function validatePlanDefinitionApi(
  payload: PlanValidationRequest,
): Promise<PlanValidationResponse> {
  return makeRequest<PlanValidationResponse>('POST', '/plans/validate', { body: payload });
}

export async function generatePlanDefinition(
  payload: PlanGenerateRequest,
  mode: 'template' | 'intelligent' = 'template',
): Promise<PlanGenerateResponse> {
  return makeRequest<PlanGenerateResponse>('POST', '/plans/generate', {
    body: payload,
    params: { mode },
  });
}

export async function getPlanVersions(planIdOrKey: string): Promise<PlanRead[]> {
  const data = await makeRequest<SitePlan>('GET', `/site-plans/${planIdOrKey}`);
  const versions = (data as SitePlan & { versions?: SitePlanVersion[] }).versions || [];
  return versions.map((v) => mapSitePlanVersionToPlanRead(data, v));
}

// ======== Atomic Agents (new) ========

export async function listAtomicAgents(signal?: AbortSignal): Promise<AtomicAgent[]> {
  return makeRequest<AtomicAgent[]>('GET', '/atomic-agents', { signal });
}

export async function getAtomicAgent(key: string): Promise<AtomicAgent> {
  return makeRequest<AtomicAgent>('GET', `/atomic-agents/${key}`);
}

export async function getAtomicAgentSchema(key: string): Promise<AtomicAgentSchema> {
  return makeRequest<AtomicAgentSchema>('GET', `/atomic-agents/${key}/schema`);
}

export async function getAtomicAgentNode(key: string, nodeKey: string): Promise<AtomicAgentNode> {
  return makeRequest<AtomicAgentNode>('GET', `/atomic-agents/${key}/nodes/${nodeKey}`);
}

export async function createAtomicAgent(payload: AtomicAgentCreate): Promise<AtomicAgent> {
  return makeRequest<AtomicAgent>('POST', '/atomic-agents', { body: payload });
}

export async function deleteAtomicAgent(key: string): Promise<void> {
  return makeRequest<void>('DELETE', `/atomic-agents/${key}`);
}

export async function createAtomicAgentVersion(
  key: string,
  payload: AtomicAgentVersionCreate,
): Promise<AtomicAgentVersion> {
  return makeRequest<AtomicAgentVersion>('POST', `/atomic-agents/${key}/versions`, { body: payload });
}

export interface AtomicIngestPayload {
  key: string;
  version: string;
  module?: string;
  repo_url?: string;
  repo_ref?: string;
  status?: AgentStatus;
  is_latest?: boolean;
  file?: File | null;
}

export interface AtomicIngestResult {
  version: AtomicAgentVersion;
}

// ======== Code Browser ========
export interface RepoTreeEntry {
  name: string;
  type: 'dir' | 'file';
  path: string;
  size?: number;
}

export interface RepoTreeResponse {
  ref: string;
  path: string;
  entries: RepoTreeEntry[];
}

export interface RepoFileResponse {
  type: 'file';
  path: string;
  name: string;
  size: number;
  encoding: string;
  content: string;
  ref: string;
  last_commit?: {
    sha: string;
    message: string;
    author: string;
    date: string;
  };
}

export interface RepoTreeResponseWithType {
  type: 'tree';
  ref: string;
  path: string;
  entries: RepoTreeEntry[];
}

export interface RepoRef {
  name: string;
  commit: string;
}

export interface RepoRefsResponse {
  branches: RepoRef[];
  tags: RepoRef[];
}

export async function getRepoTree(
  agentKey: string,
  ref: string = 'main',
  path: string = ''
): Promise<RepoTreeResponse> {
  return makeRequest<RepoTreeResponse>(
    'GET',
    `/atomic-agents/${agentKey}/repo/tree?ref=${encodeURIComponent(ref)}&path=${encodeURIComponent(path)}`
  );
}

export async function getRepoFile(
  agentKey: string,
  path: string,
  ref: string = 'main'
): Promise<RepoFileResponse> {
  return makeRequest<RepoFileResponse>(
    'GET',
    `/atomic-agents/${agentKey}/repo/blob/${encodeURIComponent(path)}?ref=${encodeURIComponent(ref)}`
  );
}

export async function getRepoRefs(agentKey: string): Promise<RepoRefsResponse> {
  return makeRequest<RepoRefsResponse>('GET', `/atomic-agents/${agentKey}/repo/refs`);
}

/**
 * 获取 Agent 代码（统一接口）
 * - 如果 path 为空，返回文件树
 * - 如果 path 不为空，返回文件内容
 */
export async function getAgentCode(
  agentKey: string,
  ref: string = 'main',
  path?: string
): Promise<RepoTreeResponseWithType | RepoFileResponse> {
  return makeRequest<RepoTreeResponseWithType | RepoFileResponse>(
    'GET',
    `/atomic-agents/${agentKey}/code`,
    {
      params: {
        ref,
        ...(path ? { path } : {}),
      },
    }
  );
}

export async function ingestAtomicAgent(payload: AtomicIngestPayload): Promise<AtomicAgentVersion> {
  const form = new FormData();
  form.set('key', payload.key);
  form.set('version', payload.version);
  form.set('status_value', payload.status || 'beta');
  form.set('is_latest', String(payload.is_latest ?? true));
  if (payload.module) form.set('module', payload.module);
  if (payload.repo_url) form.set('repo_url', payload.repo_url);
  if (payload.repo_ref) form.set('repo_ref', payload.repo_ref);
  if (payload.file) form.set('file', payload.file);
  return makeRequest<AtomicAgentVersion>('POST', '/atomic-agents/ingest', { body: form });
}

export async function previewAtomicAgent(payload: AtomicIngestPayload): Promise<AtomicParsePreview> {
  const form = new FormData();
  if (payload.repo_url) form.set('repo_url', payload.repo_url);
  if (payload.repo_ref) form.set('repo_ref', payload.repo_ref);
  if (payload.file) form.set('file', payload.file);
  return makeRequest<AtomicParsePreview>('POST', '/atomic-agents/ingest/preview', { body: form });
}

// ========== mapping helpers ==========

function mapSitePlanVersionToPlanRead(plan: SitePlan, version: SitePlanVersion): PlanRead {
  const updatedAt = version.created_at || plan.updated_at || plan.created_at || new Date().toISOString();
  return {
    id: plan.id,
    key: plan.key,
    name: plan.name,
    version: version.version,
    description: plan.description,
    definition: version.definition,
    status: version.status,
    created_by: plan.created_by,
    updated_at: updatedAt,
    created_at: plan.created_at || updatedAt,
  };
}

function mapSitePlanToPlanRead(plan: SitePlan): PlanRead {
  const latest = plan.latest_version || (plan as SitePlan & { versions?: SitePlanVersion[] }).versions?.find((v) => v.is_latest);
  if (!latest && !(plan as SitePlan & { versions?: SitePlanVersion[] }).versions?.length) {
    // 无版本时填充空白占位，避免前端崩溃
    const now = plan.updated_at || plan.created_at || new Date().toISOString();
    return {
      id: plan.id,
      key: plan.key,
      name: plan.name,
      version: '',
      description: plan.description,
      definition: '{}',
      status: plan.status,
      created_by: plan.created_by,
      updated_at: now,
      created_at: plan.created_at || now,
    };
  }
  const ver = latest || (plan as SitePlan & { versions?: SitePlanVersion[] }).versions![0];
  return mapSitePlanVersionToPlanRead(plan, ver);
}

/**
 * 获取代理列表
 */
export async function getAgents(params?: AgentsQueryParams, signal?: AbortSignal): Promise<AgentListResponse> {
  return makeRequest<AgentListResponse>('GET', '/agents', { params, signal });
}

/**
 * 获取单个代理详情
 */
export async function getAgent(agentId: string): Promise<AgentRead> {
  return makeRequest<AgentRead>('GET', `/agents/${agentId}`);
}

/**
 * 创建代理
 */
export async function createAgent(data: AgentCreate): Promise<AgentRead> {
  return makeRequest<AgentRead>('POST', '/agents', { body: data });
}

/**
 * 更新代理
 */
export async function updateAgent(agentId: string, data: AgentUpdate): Promise<AgentRead> {
  return makeRequest<AgentRead>('PUT', `/agents/${agentId}`, { body: data });
}

/**
 * 删除代理
 */
export async function deleteAgent(agentId: string): Promise<void> {
  return makeRequest<void>('DELETE', `/agents/${agentId}`);
}

/**
 * 获取 Agent LLM Slots
 */
export async function getAgentLLMSlots(agentId: string): Promise<AgentLLMSlotsResponse> {
  return makeRequest<AgentLLMSlotsResponse>('GET', `/agents/${agentId}/llm-slots`);
}

/**
 * 更新 Agent LLM Slot 配置
 */
export async function updateAgentLLMConfig(
  agentId: string,
  data: UpdateSlotConfigRequest,
): Promise<UpdateSlotConfigResponse> {
  return makeRequest<UpdateSlotConfigResponse>('PUT', `/agents/${agentId}/llm-config`, { body: data });
}

/**
 * 获取站点列表
 */
export async function listSites(params?: SitesQueryParams): Promise<SiteListResponse> {
  return makeRequest<SiteListResponse>('GET', '/sites', { params });
}

// Alias for backward compatibility
export const getSites = listSites;

/**
 * 获取单个站点
 */
export async function getSite(siteId: string): Promise<SiteRead> {
  return makeRequest<SiteRead>('GET', `/sites/${siteId}`);
}

/**
 * 创建站点
 */
export async function createSite(data: SiteCreate): Promise<SiteRead> {
  return makeRequest<SiteRead>('POST', '/sites', { body: data });
}

/**
 * 更新站点
 */
export async function updateSite(siteId: string, data: SiteUpdate): Promise<SiteRead> {
  return makeRequest<SiteRead>('PUT', `/sites/${siteId}`, { body: data });
}

// ============ Prompt API ============

/**
 * 获取 Prompt 列表
 */
export async function listPrompts(
  params?: PromptsQueryParams,
  signal?: AbortSignal,
): Promise<PromptListResponse> {
  return makeRequest<PromptListResponse>('GET', '/prompts', { params, signal });
}

/**
 * 获取单个 Prompt 详情
 */
export async function getPrompt(promptId: string): Promise<PromptRead> {
  return makeRequest<PromptRead>('GET', `/prompts/${promptId}`);
}

/**
 * 创建 Prompt
 */
export async function createPrompt(data: PromptCreate): Promise<PromptRead> {
  return makeRequest<PromptRead>('POST', '/prompts', { body: data });
}

/**
 * 更新 Prompt
 */
export async function updatePrompt(promptId: string, data: PromptUpdate): Promise<PromptRead> {
  return makeRequest<PromptRead>('PUT', `/prompts/${promptId}`, { body: data });
}

/**
 * 获取 Prompt 的绑定关系
 */
export async function getPromptBindings(promptId: string): Promise<PromptBindingListResponse> {
  return makeRequest<PromptBindingListResponse>('GET', `/prompts/${promptId}/bindings`);
}

/**
 * 批量更新 Prompts
 */
export async function batchUpdatePrompts(updates: Array<{ id: string; [key: string]: any }>): Promise<{
  updated: PromptRead[];
  failed: Array<{ id: string; error: string }>;
}> {
  return makeRequest('PUT', '/prompts/batch', { body: { updates } });
}

/**
 * 批量删除 Prompts
 */
export async function batchDeletePrompts(ids: string[]): Promise<{
  deleted: string[];
  failed: Array<{ id: string; error: string }>;
}> {
  return makeRequest('DELETE', '/prompts/batch', { body: { ids } });
}

/**
 * 对比两个 Prompt 版本的差异
 */
export async function comparePromptVersions(promptId1: string, promptId2: string): Promise<{
  prompt1: PromptRead;
  prompt2: PromptRead;
  differences: Record<string, { old: any; new: any; changed: boolean }>;
}> {
  return makeRequest('POST', '/prompts/compare', { body: { prompt_id1: promptId1, prompt_id2: promptId2 } });
}

/**
 * 获取 Agent Prompt 快照
 */
export async function getAgentPrompts(agentId: string, version?: string): Promise<AgentPromptListResponse> {
  return makeRequest<AgentPromptListResponse>('GET', `/agents/${agentId}/prompts`, {
    params: version ? { version } : undefined,
  });
}

/**
 * 获取 Agent 的资源绑定（节点配置、配置集、Prompt 绑定）
 */
export async function getAgentBindings(agentId: string): Promise<AgentBindingResponse> {
  return makeRequest<AgentBindingResponse>('GET', `/agents/${agentId}/bindings`);
}

/**
 * 获取 Agent 的配置集
 */
export async function getAgentConfigSets(agentId: string): Promise<AgentConfigSetRead[]> {
  return makeRequest<AgentConfigSetRead[]>('GET', `/agents/${agentId}/config-sets`);
}

/**
 * 对比 Agent 的两个版本
 */
export async function compareAgentVersions(
  agentId: string,
  version1: string,
  version2: string
): Promise<AgentVersionCompareResponse> {
  return makeRequest<AgentVersionCompareResponse>(
    'GET',
    `/agents/${agentId}/versions/compare?version1=${version1}&version2=${version2}`
  );
}

// ======== Site plan validate ========
export async function validateSitePlanVersion(payload: {
  version: string;
  dependencies?: any[];
  definition?: any;
  topology_snapshot?: any;
}): Promise<SitePlanValidateResponse> {
  return makeRequest<SitePlanValidateResponse>('POST', '/site-plans/validate', { body: payload });
}

// ======== Atomic Agent Node Configuration ========
export interface AtomicNodeConfiguration {
  id?: string;
  node_id: string;
  model_alias?: string;
  temperature?: number;
  max_tokens?: number;
  top_p?: number;
  extra_params?: Record<string, any>;
  enabled?: boolean;
}

/**
 * 获取节点配置
 */
export async function getNodeConfiguration(nodeId: string): Promise<AtomicNodeConfiguration> {
  return makeRequest<AtomicNodeConfiguration>('GET', `/atomic-agents/nodes/${nodeId}/configuration`);
}

/**
 * 更新节点配置
 */
export async function updateNodeConfiguration(
  nodeId: string,
  config: Partial<AtomicNodeConfiguration>
): Promise<AtomicNodeConfiguration> {
  return makeRequest<AtomicNodeConfiguration>('PUT', `/atomic-agents/nodes/${nodeId}/configuration`, {
    body: config,
  });
}
