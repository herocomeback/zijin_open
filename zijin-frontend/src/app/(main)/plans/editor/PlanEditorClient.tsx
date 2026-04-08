'use client';

import React, {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from 'react';
import { useRouter } from 'next/navigation';
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from '@/components/ui/tabs';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Button } from '@/components/ui/Button';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from '@/components/ui/Dialog';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Switch } from '@/components/ui/switch';

import {
  AgentPalette,
  type AgentPaletteItem,
} from './(components)/AgentPalette';
import {
  ConfigPanel,
  type StepConfigDraft,
} from './(components)/ConfigPanel';
import { PlanEditorCanvas } from './(components)/PlanEditorCanvas';
import { planToLinearGraph } from './graph/transformer';
import dynamic from 'next/dynamic';

const ReactDiffViewer = dynamic(() => import('react-diff-viewer-continued'), {
  ssr: false,
});
import { ParallelConfigPanel } from './(components)/ParallelConfigPanel';
import {
  PlanStepIndicator,
  buildPlanStepsFromDefinition,
  type PlanStep,
} from '@/components/ui/PlanStepIndicator';
import {
  DataFlowOverview,
  AIGenerateGuide,
} from '@/components/ui/IOMappingVisualizer';

import {
  getPlan,
  createPlan,
  updatePlan,
  getAgents,
  validatePlanDefinitionApi,
  generatePlanDefinition,
  validateSitePlanVersion,
} from '@/lib/api/registry/endpoints';
import { getModels } from '@/lib/api/gateway-admin/endpoints';
import type {
  PlanStatus,
  AgentRead,
  PlanRead,
  PlanDependency,
  SitePlanValidateResponse,
} from '@/lib/api/registry/types';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { Loader2 } from 'lucide-react';
import {
  clonePlanDefinition,
  createDefaultPlanDefinition,
  parsePlanDefinition,
  stringifyPlanDefinition,
  PlanDefinitionSchema,
  type PlanDefinition,
  type PlanDefinitionStep,
  type PlanDefinitionStepObject,
  type PlanDefinitionParallelBlock,
} from '@/lib/plan-definition/schema';
import type { ZodIssue } from 'zod';
import { useBreadcrumbData } from '@/components/ui/BreadcrumbContext';

const PLAN_STATUS_OPTIONS: { value: PlanStatus; label: string }[] = [
  { value: 'draft', label: '草稿' },
  { value: 'published', label: '已发布' },
  { value: 'archived', label: '已归档' },
];

const APPROVAL_NODE_PLACEHOLDER = '__system_approval__';

const APPROVAL_PALETTE_ITEM: AgentPaletteItem = {
  id: APPROVAL_NODE_PLACEHOLDER,
  name: '人工审核节点',
  type: 'system',
  description: '流程暂停等待人工审核',
  kind: 'approval',
};

const createGenerateFormState = () => ({
  prompt: '',
  topic: '',
  tone: '',
  includeImages: false,
  mode: 'intelligent' as 'template' | 'intelligent',
});

type MetadataState = {
  name: string;
  version: string;
  description: string;
  status: PlanStatus;
};

type ParallelConfigDraft = {
  id: string;
  on_error: 'fail_fast' | 'continue' | 'collect';
  branches: Array<{ id: string; agent: string }>;
};

interface PlanEditorClientProps {
  mode: 'create' | 'edit';
  planId?: string;
}

function ensureStepObject(
  step: PlanDefinitionStep,
  index: number
): PlanDefinitionStepObject | PlanDefinitionParallelBlock {
  if (typeof step === 'string') {
    return { agent: step, id: `step_${index + 1}` };
  }
  return {
    ...step,
    id: step.id ?? `step_${index + 1}`,
  };
}

function normalizeSteps(
  steps: PlanDefinitionStep[]
): (PlanDefinitionStepObject | PlanDefinitionParallelBlock)[] {
  return steps.map((step, index) => ensureStepObject(step, index));
}

function generateStepId(existing: Set<string>): string {
  let counter = existing.size + 1;
  let candidate = `step_${counter}`;
  while (existing.has(candidate)) {
    counter += 1;
    candidate = `step_${counter}`;
  }
  existing.add(candidate);
  return candidate;
}

function ensureLlmPolicies(definition: PlanDefinition, fallbackDefault = 'balanced') {
  if (!definition.llm_policies) {
    definition.llm_policies = { default: fallbackDefault, overrides: {} };
  }
  if (!definition.llm_policies.overrides) {
    definition.llm_policies.overrides = {};
  }
  return definition.llm_policies;
}

function getStepOutputKeys(step: PlanDefinitionStepObject, fallback = 'result'): string[] {
  if (step.outputs && Object.keys(step.outputs).length > 0) {
    return Object.keys(step.outputs);
  }
  return [fallback];
}

export const PlanEditorClient: React.FC<PlanEditorClientProps> = ({ mode, planId }) => {
  const router = useRouter();
  const { setData: setBreadcrumbData } = useBreadcrumbData();
  const [metadata, setMetadata] = useState<MetadataState>({
    name: 'imperial_content_plan',
    version: '1.0.0',
    description: '',
    status: 'draft',
  });
  const [definitionText, setDefinitionText] = useState(() =>
    stringifyPlanDefinition(createDefaultPlanDefinition()),
  );

  const [initialSnapshot, setInitialSnapshot] = useState<{
    meta: MetadataState;
    definition: string;
  } | null>(null);
  const [selectedStepIndex, setSelectedStepIndex] = useState<number | null>(null);
  const [activeTab, setActiveTab] = useState<'visual' | 'dsl'>('visual');
  const [isSaving, setIsSaving] = useState(false);
  const [isValidating, setIsValidating] = useState(false);
  const [validationErrors, setValidationErrors] = useState<SitePlanValidateResponse['errors']>([]);
  
  const validationErrorList = useMemo(() => validationErrors || [], [validationErrors]);
  const [agents, setAgents] = useState<AgentPaletteItem[]>([]);
  const [agentsLoading, setAgentsLoading] = useState(false);
  const [loadingPlan, setLoadingPlan] = useState(mode === 'edit');
  const [loadedPlan, setLoadedPlan] = useState<PlanRead | null>(null);
  const [generateDialogOpen, setGenerateDialogOpen] = useState(false);
  const [generateForm, setGenerateForm] = useState(createGenerateFormState());
  const [isGenerating, setIsGenerating] = useState(false);
  const [generationProgress, setGenerationProgress] = useState<string>('');
  const [modelOptions, setModelOptions] = useState<string[]>(['balanced', 'powerful', 'economical']);
  const [modelsLoading, setModelsLoading] = useState(false);
  const [modelsError, setModelsError] = useState<string | null>(null);
  const [isDraggingAgent, setIsDraggingAgent] = useState(false);
  const [showAIGuide, setShowAIGuide] = useState(mode === 'create'); // 新建时显示 AI 引导

  const lastValidDefinitionRef = useRef<PlanDefinition | null>(null);
  const generateDialogWasOpenRef = useRef(false);
  
  const paletteAgents = useMemo(() => [...agents, APPROVAL_PALETTE_ITEM], [agents]);

  const parseResult = useMemo(() => {
    try {
      const parsed = parsePlanDefinition(definitionText);
      return { plan: parsed, error: null as string | null };
    } catch (error) {
      return {
        plan: null,
        error: error instanceof Error ? error.message : 'Plan DSL 解析失败',
      };
    }
  }, [definitionText]);

  const validationErrorsByAlias = useMemo(() => {
    const map: Record<string, string[]> = {};
    validationErrorList.forEach((err) => {
      // 优先使用 alias_in_plan，其次使用 step_order，最后使用 agent_key
      let key = err.alias_in_plan;
      if (!key && err.step_order !== undefined) {
        // 尝试通过 step_order 找到对应的步骤 ID
        const stepIndex = parseInt(err.step_order.toString(), 10);
        if (!isNaN(stepIndex) && parseResult.plan?.steps) {
          const step = parseResult.plan.steps[stepIndex];
          if (step && typeof step === 'object' && 'id' in step && step.id) {
            key = step.id;
          } else {
            key = `step_${stepIndex + 1}`;
          }
        } else {
          key = `step_${err.step_order}`;
        }
      }
      if (!key) {
        key = err.agent_key || 'global';
      }
      if (!map[key]) map[key] = [];
      // 构建更详细的错误消息，包含字段信息
      let errorMsg = err.detail || err.error;
      if (err.error === 'input_mapping_not_object') {
        errorMsg = `输入映射 (inputs) 必须是对象类型: ${err.detail || ''}`;
      } else if (err.error === 'output_mapping_not_object') {
        errorMsg = `输出映射 (outputs) 必须是对象类型: ${err.detail || ''}`;
      } else if (err.error === 'duplicate_alias') {
        errorMsg = `步骤别名重复: ${err.detail || ''}`;
      } else if (err.error === 'duplicate_step_order') {
        errorMsg = `步骤顺序重复: ${err.detail || ''}`;
      } else if (err.agent_version_tag) {
        errorMsg = `[${err.agent_key}@${err.agent_version_tag}] ${errorMsg}`;
      } else if (err.agent_key) {
        errorMsg = `[${err.agent_key}] ${errorMsg}`;
      }
      map[key].push(errorMsg);
    });
    return map;
  }, [validationErrorList, parseResult.plan]);

  useEffect(() => {
    if (parseResult.plan) {
      lastValidDefinitionRef.current = parseResult.plan;
    }
  }, [parseResult.plan]);

  useEffect(() => {
    if (mode === 'edit' && loadedPlan?.name) {
      setBreadcrumbData({ name: loadedPlan.name });
    } else if (mode === 'create') {
      setBreadcrumbData({ name: '新建计划' });
    }
    return () => {
      setBreadcrumbData(null);
    };
  }, [mode, loadedPlan?.name, setBreadcrumbData]);

  const planGraph = useMemo(
    () => (parseResult.plan ? planToLinearGraph(parseResult.plan) : null),
    [parseResult.plan],
  );

  const validationSnapshot = useMemo((): { issues: ZodIssue[]; rawSteps: PlanDefinitionStep[] } => {
    try {
      const parsed = JSON.parse(definitionText);
      const safe = PlanDefinitionSchema.safeParse(parsed);
      return {
        issues: safe.success ? [] : safe.error.issues,
        rawSteps: Array.isArray(parsed.steps) ? (parsed.steps as PlanDefinitionStep[]) : [],
      };
    } catch {
      return { issues: [], rawSteps: [] };
    }
  }, [definitionText]);

  const runPlanValidation = useCallback(async () => {
    if (!parseResult.plan) return;
    setIsValidating(true);
    setValidationErrors([]);
    try {
      const deps: PlanDependency[] =
        parseResult.plan.steps?.flatMap((step, idx) => {
          if (typeof step === 'string') {
            return [{ agent_id: '', agent_key: step, agent_version_tag: 'latest', alias_in_plan: `step_${idx + 1}` }] as any;
          }
          const obj = step as PlanDefinitionStepObject;
          // 从 agent 字段中提取版本（格式：agent_key:version 或 agent_key）
          const agentStr = obj.agent || '';
          const [agentKey, agentVersion] = agentStr.includes(':') 
            ? agentStr.split(':', 2) 
            : [agentStr, undefined];
          return [
            {
              agent_id: '',
              agent_key: agentKey,
              agent_version_tag: agentVersion || 'latest',
              alias_in_plan: obj.id || `step_${idx + 1}`,
              step_id: obj.id,
              step_order: idx,
              input_mapping: obj.inputs as any,
              output_mapping: obj.outputs as any,
            } as any,
          ];
        }) || [];
      const res = await validateSitePlanVersion({
        version: metadata.version,
        dependencies: deps,
        definition: stringifyPlanDefinition(parseResult.plan),
        topology_snapshot: planGraph || undefined,
      });
      setValidationErrors(res.errors || []);
      if (!res.errors?.length) {
        showSuccessToast('Plan 校验通过');
      } else {
        showErrorToast(new Error('存在依赖校验错误'), 'Plan 校验未通过');
      }
    } catch (err) {
      showErrorToast(err, 'Plan 校验失败');
    } finally {
      setIsValidating(false);
    }
  }, [metadata.version, parseResult.plan, planGraph, showErrorToast, showSuccessToast]);

  const nodeErrorMap = useMemo(() => {
    if (!validationSnapshot.issues.length) {
      return {} as Record<string, string[]>;
    }
    const stepsSource =
      parseResult.plan?.steps ??
      (validationSnapshot.rawSteps && validationSnapshot.rawSteps.length > 0
        ? validationSnapshot.rawSteps
        : []);
    const map: Record<string, string[]> = {};

    validationSnapshot.issues.forEach((issue) => {
      if (issue.path[0] !== 'steps' || typeof issue.path[1] !== 'number') return;
      const stepIndex = issue.path[1] as number;
      const stepObject = ensureStepObject(stepsSource[stepIndex] ?? { agent: '' }, stepIndex);
      const key = stepObject.id ?? `step_${stepIndex + 1}`;
      if (!map[key]) {
        map[key] = [];
      }
      map[key].push(issue.message);
    });

    return map;
  }, [validationSnapshot, parseResult.plan]);

  const bootWithDefinition = useCallback(
    (plan: PlanDefinition, snapshotMeta: MetadataState) => {
      const canonical = stringifyPlanDefinition(plan);
      setDefinitionText(canonical);
      lastValidDefinitionRef.current = plan;
      setInitialSnapshot({
        meta: { ...snapshotMeta },
        definition: canonical,
      });
    },
    [],
  );

  useEffect(() => {
    async function fetchPlan() {
      if (mode !== 'edit' || !planId) {
        const defaults = createDefaultPlanDefinition();
        const defaultMeta: MetadataState = {
          name: defaults.name,
          version: defaults.version,
          description: defaults.description ?? '',
          status: 'draft',
        };
        setMetadata(defaultMeta);
        bootWithDefinition(defaults, defaultMeta);
        setLoadingPlan(false);
        return;
      }
      setLoadingPlan(true);
      try {
        const plan = await getPlan(planId);
        setLoadedPlan(plan);
        const parsedDefinition = parsePlanDefinition(plan.definition);
        
        // 优先使用 plan.name，如果为空或空字符串则使用 definition 中的 name
        const planName = (plan.name && plan.name.trim()) || 
                        (parsedDefinition?.name && parsedDefinition.name.trim()) || 
                        '未命名计划';
        const planVersion = (plan.version && plan.version.trim()) || 
                           (parsedDefinition?.version && parsedDefinition.version.trim()) || 
                           '1.0.0';
        const planDescription = (plan.description && plan.description.trim()) || 
                               (parsedDefinition?.description && parsedDefinition.description.trim()) || 
                               '';
        
        const meta: MetadataState = {
          name: planName,
          version: planVersion,
          description: planDescription,
          status: plan.status || 'draft',
        };
        
        console.log('PlanEditorClient: Loading plan', { 
          planId, 
          planName, 
          planVersion, 
          'plan.name': plan.name,
          'parsedDefinition.name': parsedDefinition?.name,
          meta 
        });
        
        setMetadata(meta);
        
        // 确保 definition 中的 name 也被设置
        if (parsedDefinition) {
          if (!parsedDefinition.name || parsedDefinition.name.trim() === '') {
            parsedDefinition.name = planName;
          }
          if (!parsedDefinition.version || parsedDefinition.version.trim() === '') {
            parsedDefinition.version = planVersion;
          }
        }
        
        bootWithDefinition(parsedDefinition || createDefaultPlanDefinition(), meta);
      } catch (error) {
        showErrorToast(error, '加载计划失败');
      } finally {
        setLoadingPlan(false);
      }
    }
    fetchPlan();
  }, [bootWithDefinition, mode, planId]);

  useEffect(() => {
    async function loadAgents() {
      setAgentsLoading(true);
      try {
        const response = await getAgents({ limit: 100 });
        const items: AgentPaletteItem[] = response.agents.map((agent: AgentRead) => ({
          id: `${agent.module}_${agent.agent_id}:${agent.version}`.toLowerCase(),
          name: agent.name || `${agent.module}/${agent.agent_id}`,
          type: `${agent.module}:${agent.version}`,
          description: agent.description,
        }));
        setAgents(items);
      } catch (error) {
        showErrorToast(error, '加载神祇列表失败');
      } finally {
        setAgentsLoading(false);
      }
    }
    loadAgents();
  }, []);

  useEffect(() => {
    let cancelled = false;
    async function loadModels() {
      setModelsLoading(true);
      setModelsError(null);
      try {
        const response = await getModels({ limit: 100, enabled: true });
        if (cancelled) return;
        const aliases = response.items?.map((route) => route.alias).filter(Boolean) ?? [];
        if (aliases.length) {
          setModelOptions((prev) => Array.from(new Set([...prev, ...aliases])));
        }
      } catch (error) {
        if (!cancelled) {
          setModelsError('无法加载 Gateway 模型列表，已回退为基础选项');
        }
      } finally {
        if (!cancelled) {
          setModelsLoading(false);
        }
      }
    }
    loadModels();
    return () => {
      cancelled = true;
    };
  }, []);

  const mutateDefinition = useCallback(
    (updater: (definition: PlanDefinition) => void) => {
      const base = parseResult.plan ?? lastValidDefinitionRef.current;
      if (!base) return;
      const draft = clonePlanDefinition(base);
      updater(draft);
      lastValidDefinitionRef.current = draft;
      setDefinitionText(stringifyPlanDefinition(draft));
    },
    [parseResult.plan],
  );

  const handleReorderStepsFromGraph = useCallback(
    (orderedNodeIds: string[]) => {
      if (orderedNodeIds.length === 0) return;
      mutateDefinition((definition) => {
        const normalized = normalizeSteps(definition.steps);
        if (orderedNodeIds.length !== normalized.length) {
          return;
        }

        const stepMap = new Map<string, PlanDefinitionStepObject | PlanDefinitionParallelBlock>();
        normalized.forEach((step) => {
          if (step.id) {
            stepMap.set(step.id, step);
          }
        });

        const nextSteps: (PlanDefinitionStepObject | PlanDefinitionParallelBlock)[] = [];
        for (const id of orderedNodeIds) {
          const step = stepMap.get(id);
          if (!step) {
            return;
          }
          nextSteps.push(step);
        }

        definition.steps = nextSteps;

        if (selectedStepIndex != null) {
          const selectedId = normalized[selectedStepIndex]?.id;
          if (selectedId) {
            const newIndex = nextSteps.findIndex((step) => step.id === selectedId);
            setSelectedStepIndex(newIndex === -1 ? null : newIndex);
          } else {
            setSelectedStepIndex(null);
          }
        }
      });
    },
    [mutateDefinition, selectedStepIndex],
  );

  const handleRemoveStepById = useCallback(
    (stepId: string) => {
      let removedIndex: number | null = null;
      mutateDefinition((definition) => {
        const normalized = normalizeSteps(definition.steps);
        const index = normalized.findIndex((step) => step.id === stepId);
        if (index === -1) {
          return;
        }
        removedIndex = index;
        normalized.splice(index, 1);
        definition.steps = normalized;
        if (definition.llm_policies?.overrides && definition.llm_policies.overrides[stepId]) {
          delete definition.llm_policies.overrides[stepId];
          if (Object.keys(definition.llm_policies.overrides).length === 0) {
            delete definition.llm_policies.overrides;
          }
        }
      });

      if (removedIndex !== null) {
        const removedAt = removedIndex;
        setSelectedStepIndex((prev) => {
          if (prev == null) return prev;
          if (prev === removedAt) return null;
          if (prev > removedAt) return prev - 1;
          return prev;
        });
      }
    },
    [mutateDefinition],
  );

  const insertAgentStepAt = useCallback(
    ({ agentId, label, order }: { agentId: string; label?: string; order: number }) => {
      mutateDefinition((definition) => {
        const normalized = normalizeSteps(definition.steps);
        const usedIds = new Set<string>();
        normalized.forEach((step) => {
          if (step.id) {
            usedIds.add(step.id);
          }
        });
        const insertIndex = Math.max(0, Math.min(order, normalized.length));
        const newStep: PlanDefinitionStepObject = {
          id: generateStepId(usedIds),
          agent: agentId,
          params: {},
        };
        normalized.splice(insertIndex, 0, newStep);
        definition.steps = normalized;
        setSelectedStepIndex(insertIndex);
      });
      showSuccessToast('节点已添加', `${label || agentId} 已加入流程`);
    },
    [mutateDefinition, showSuccessToast],
  );

  const insertApprovalStepAt = useCallback(
    (order: number) => {
      mutateDefinition((definition) => {
        const normalized = normalizeSteps(definition.steps);
        const usedIds = new Set<string>();
        normalized.forEach((step) => {
          if (step.id) {
            usedIds.add(step.id);
          }
        });
        const insertIndex = Math.max(0, Math.min(order, normalized.length));
        const newStep: PlanDefinitionStepObject = {
          id: generateStepId(usedIds),
          type: 'approval',
          title: '人工审核',
          description: '请人工复核上一节点输出',
          reviewers: [],
          timeout_hours: 24,
          timeout_action: 'reject',
        };
        normalized.splice(insertIndex, 0, newStep);
        definition.steps = normalized;
        setSelectedStepIndex(insertIndex);
      });
      showSuccessToast('审核节点已添加', '人工审核节点已加入流程');
    },
    [mutateDefinition, showSuccessToast],
  );

  const handleInsertNodeFromCanvas = useCallback(
    ({
      kind,
      agentId,
      label,
      order,
    }: {
      kind: 'agent' | 'approval';
      agentId?: string;
      label?: string;
      order: number;
    }) => {
      if (kind === 'approval' || agentId === APPROVAL_NODE_PLACEHOLDER) {
        insertApprovalStepAt(order);
        return;
      }
      if (!agentId) return;
      insertAgentStepAt({ agentId, label, order });
    },
    [insertAgentStepAt, insertApprovalStepAt],
  );

  const upstreamOutputHints = useMemo(() => {
    if (!parseResult.plan || selectedStepIndex == null) return [];
    const hints: { label: string; path: string }[] = [];
    const seen = new Set<string>();
    const normalized = normalizeSteps(parseResult.plan.steps);

    const addHint = (stepId: string, key: string) => {
      const label = `${stepId}.${key}`;
      if (seen.has(label)) return;
      seen.add(label);
      hints.push({
        label,
        path: `$.steps.${stepId}.outputs.${key}`,
      });
    };

    normalized.forEach((step, idx) => {
      if (idx >= selectedStepIndex) {
        return;
      }

      if (typeof step === 'object' && 'parallel' in step) {
        step.parallel?.forEach((subStep, subIdx) => {
          const stepObj =
            typeof subStep === 'string'
              ? { agent: subStep, id: `${step.id || `parallel_${idx + 1}`}_sub_${subIdx + 1}` }
              : subStep;
          const stepId = stepObj.id || `${step.id || `parallel_${idx + 1}`}_sub_${subIdx + 1}`;
          const keys = getStepOutputKeys(stepObj, 'result');
          keys.forEach((key) => addHint(stepId, key));
        });
      } else {
        const stepObj =
          typeof step === 'string'
            ? { agent: step, id: `step_${idx + 1}` }
            : (step as PlanDefinitionStepObject);
        const stepId = stepObj.id || `step_${idx + 1}`;
        const keys = getStepOutputKeys(stepObj, 'result');
        keys.forEach((key) => addHint(stepId, key));
      }
    });

    return hints;
  }, [parseResult.plan, selectedStepIndex]);

  const selectedStepDraft: StepConfigDraft | null = useMemo(() => {
    if (selectedStepIndex == null || !parseResult.plan) return null;
    const step = parseResult.plan.steps[selectedStepIndex];
    
    // Handle ParallelBlock (skip config panel for now or handle differently)
    if (typeof step === 'object' && 'parallel' in step) {
      return null;
    }

    const stepObject =
      typeof step === 'string' ? { agent: step, id: `step_${selectedStepIndex + 1}` } : step;

    // At this point stepObject must be a StepObject (has agent)
    // We already filtered out ParallelBlock above

    // Resolve LLM Policy override
    const stepId = stepObject.id ?? `step_${selectedStepIndex + 1}`;
    const agentName = (stepObject as any).agent;
    const policies = parseResult.plan.llm_policies;
    let currentPolicy: string | undefined = undefined;
    if (policies && policies.overrides) {
      if (policies.overrides[stepId]) {
        currentPolicy = policies.overrides[stepId];
      } else if (policies.overrides[agentName]) {
        currentPolicy = policies.overrides[agentName];
      }
    }

    const isApproval = stepObject.type === 'approval';
    return {
      id: stepId,
      agent: agentName,
      type: isApproval ? 'approval' : 'agent',
      paramsText:
        !isApproval && stepObject.params ? JSON.stringify(stepObject.params, null, 2) : '',
      timeout_sec: !isApproval ? stepObject.timeout_sec ?? '' : '',
      on_error: stepObject.on_error ?? 'fail',
      // Convert null to undefined for StepConfigDraft compatibility
      inputs: stepObject.inputs ?? undefined,
      outputs: stepObject.outputs ?? undefined,
      llm_policy: !isApproval ? currentPolicy : undefined,
      title: stepObject.title ?? undefined,
      description: stepObject.description ?? undefined,
      reviewers: stepObject.reviewers ?? undefined,
      timeout_hours: isApproval ? stepObject.timeout_hours ?? '' : '',
      timeout_action: isApproval ? stepObject.timeout_action ?? 'reject' : undefined,
    };
  }, [parseResult.plan, selectedStepIndex]);

  const selectedParallelDraft: ParallelConfigDraft | null = useMemo(() => {
    if (selectedStepIndex == null || !parseResult.plan) return null;
    const step = parseResult.plan.steps[selectedStepIndex];
    if (typeof step !== 'object' || !('parallel' in step)) return null;
    const blockId = step.id || `parallel_${selectedStepIndex + 1}`;
    const branches =
      (step.parallel || []).map((sub, idx) => {
        const subObj = typeof sub === 'string' ? { agent: sub, id: `${blockId}_sub_${idx + 1}` } : sub;
        return {
          id: subObj.id || `${blockId}_sub_${idx + 1}`,
          agent: subObj.agent || 'unknown',
        };
      }) ?? [];
    return {
      id: blockId,
      on_error: step.on_error ?? 'fail_fast',
      branches,
    };
  }, [parseResult.plan, selectedStepIndex]);
  const selectedStepErrors =
    selectedStepDraft && nodeErrorMap[selectedStepDraft.id]
      ? nodeErrorMap[selectedStepDraft.id]
      : undefined;
  const selectedDepErrors =
    selectedStepDraft && validationErrorsByAlias[selectedStepDraft.id || selectedStepDraft.agent || '']
      ? validationErrorsByAlias[selectedStepDraft.id || selectedStepDraft.agent || '']
      : undefined;

  // 为 PlanStepIndicator 构建步骤状态列表
  const planStepsForIndicator: PlanStep[] = useMemo(() => {
    if (!parseResult.plan) return [];
    const normalized = normalizeSteps(parseResult.plan.steps);
    const selectedId = selectedStepIndex != null && normalized[selectedStepIndex]
      ? normalized[selectedStepIndex].id
      : null;
    return buildPlanStepsFromDefinition(
      normalized as Array<{ id?: string; agent?: string; type?: string; parallel?: unknown[] }>,
      selectedId || null,
      nodeErrorMap
    );
  }, [parseResult.plan, selectedStepIndex, nodeErrorMap]);

  // 为 DataFlowOverview 构建步骤列表
  const dataFlowSteps = useMemo(() => {
    if (!parseResult.plan) return [];
    return normalizeSteps(parseResult.plan.steps).map((step) => ({
      id: step.id || '',
      name: (step as any).title || undefined,
      agent: (step as any).agent,
      type: 'parallel' in step ? 'parallel' as const : (step as any).type === 'approval' ? 'approval' as const : 'agent' as const,
      inputs: (step as any).inputs,
      outputs: (step as any).outputs,
    }));
  }, [parseResult.plan]);

  // 处理从 PlanStepIndicator 选择步骤
  const handleSelectStepById = useCallback((stepId: string) => {
    if (!parseResult.plan) return;
    const normalized = normalizeSteps(parseResult.plan.steps);
    const index = normalized.findIndex((step) => step.id === stepId);
    if (index !== -1) {
      setSelectedStepIndex(index);
    }
  }, [parseResult.plan]);

  useEffect(() => {
    if (!parseResult.plan) return;
    if (selectedStepIndex != null && selectedStepIndex >= parseResult.plan.steps.length) {
      setSelectedStepIndex(
        parseResult.plan.steps.length === 0 ? null : parseResult.plan.steps.length - 1,
      );
    }
  }, [parseResult.plan, selectedStepIndex]);

  const handleMetadataChange = (field: keyof MetadataState, value: string | PlanStatus) => {
    setMetadata((prev) => ({ ...prev, [field]: value }));
    if (['name', 'version', 'description'].includes(field)) {
      mutateDefinition((definition) => {
        if (field === 'name') definition.name = value as string;
        if (field === 'version') definition.version = value as string;
        if (field === 'description') definition.description = (value as string) || undefined;
      });
    }
  };
  
  // 同步 definition 中的 name/version/description 到 metadata（仅在初始加载时）
  useEffect(() => {
    if (parseResult.plan && parseResult.plan.name) {
      // 如果 metadata.name 是初始值或者是空的，则从 definition 同步
      const isInitialValue = !metadata.name || 
                            metadata.name === 'imperial_content_plan' || 
                            metadata.name === '未命名计划' ||
                            metadata.name.trim() === '';
      
      if (isInitialValue && parseResult.plan.name !== metadata.name) {
        setMetadata((prev) => ({ 
          ...prev, 
          name: parseResult.plan!.name || '未命名计划',
          version: parseResult.plan!.version || prev.version,
          description: parseResult.plan!.description || prev.description,
        }));
      }
    }
  }, [parseResult.plan?.name, parseResult.plan?.version, parseResult.plan?.description]);

  const handleAddPaletteItem = (item: AgentPaletteItem) => {
    const currentLength =
      parseResult.plan?.steps.length ?? lastValidDefinitionRef.current?.steps.length ?? 0;
    if (item.id === APPROVAL_NODE_PLACEHOLDER || item.kind === 'approval') {
      insertApprovalStepAt(currentLength);
      return;
    }
    insertAgentStepAt({
      agentId: item.id,
      label: item.name,
      order: currentLength,
    });
  };

  const handleStepUpdate = (draft: StepConfigDraft) => {
    if (selectedStepIndex == null) return;
    const isApproval = draft.type === 'approval';
    let paramsObject: Record<string, any> | undefined;
    const trimmed = draft.paramsText.trim();
    if (!isApproval && trimmed.length > 0) {
      try {
        paramsObject = JSON.parse(draft.paramsText);
      } catch (error) {
        showErrorToast(error, 'Params 不是合法 JSON');
        return;
      }
    }

    mutateDefinition((definition) => {
      const current = definition.steps[selectedStepIndex];
      if (typeof current === 'object' && 'parallel' in current) {
        return;
      }

      const next: PlanDefinitionStepObject =
        typeof current === 'string'
          ? { agent: current }
          : { ...(current as PlanDefinitionStepObject) };

      next.id = draft.id || undefined;
      next.type = isApproval ? 'approval' : undefined;
      if (isApproval) {
        next.agent = undefined;
        next.params = undefined;
        next.timeout_sec = undefined;
        next.on_error = undefined;
        next.title = draft.title || undefined;
        next.description = draft.description || undefined;
        next.reviewers =
          draft.reviewers && draft.reviewers.length > 0 ? draft.reviewers : undefined;
        next.timeout_hours =
          draft.timeout_hours === '' ? undefined : Number(draft.timeout_hours);
        next.timeout_action = draft.timeout_action || undefined;
      } else {
        next.agent = draft.agent;
        next.params = paramsObject;
        next.timeout_sec = draft.timeout_sec === '' ? undefined : Number(draft.timeout_sec);
        next.on_error = draft.on_error === 'fail' ? undefined : draft.on_error;
        next.title = undefined;
        next.description = undefined;
        next.reviewers = undefined;
        next.timeout_hours = undefined;
        next.timeout_action = undefined;
      }
      next.inputs =
        draft.inputs && Object.keys(draft.inputs || {}).length > 0 ? draft.inputs : undefined;
      next.outputs =
        draft.outputs && Object.keys(draft.outputs || {}).length > 0 ? draft.outputs : undefined;

      definition.steps[selectedStepIndex] = next;

      const stepId = next.id || `step_${selectedStepIndex + 1}`;
      if (!isApproval) {
        if (draft.llm_policy) {
          if (!definition.llm_policies) {
            definition.llm_policies = { default: 'balanced', overrides: {} };
          }
          if (!definition.llm_policies.overrides) {
            definition.llm_policies.overrides = {};
          }
          definition.llm_policies.overrides[stepId] = draft.llm_policy;
        } else if (definition.llm_policies?.overrides) {
          delete definition.llm_policies.overrides[stepId];
          if (Object.keys(definition.llm_policies.overrides).length === 0) {
            delete definition.llm_policies.overrides;
          }
        }
      } else if (definition.llm_policies?.overrides) {
        delete definition.llm_policies.overrides[stepId];
        if (Object.keys(definition.llm_policies.overrides).length === 0) {
          delete definition.llm_policies.overrides;
        }
      }
    });
  };

  const handleParallelUpdate = (draft: ParallelConfigDraft) => {
    if (selectedStepIndex == null) return;
    mutateDefinition((definition) => {
      const current = definition.steps[selectedStepIndex];
      if (typeof current !== 'object' || !('parallel' in current)) {
        return;
      }
      current.id = draft.id || undefined;
      current.on_error = draft.on_error;
      definition.steps[selectedStepIndex] = current;
    });
  };

  const handleRemoveStep = () => {
    if (selectedStepIndex == null) return;
    const step = selectedStepDraft;
    if (!step) return;
    handleRemoveStepById(step.id);
  };

  const handleValidate = () => {
    setIsValidating(true);
    validatePlanDefinitionApi({ definition: definitionText })
      .then((result) => {
        if (!result.valid) {
          throw new Error(result.errors?.join('; ') || 'Plan DSL 校验失败');
        }
        if (result.normalized) {
          setDefinitionText(result.normalized);
          try {
            const normalizedPlan = parsePlanDefinition(result.normalized);
            lastValidDefinitionRef.current = normalizedPlan;
          } catch (parseError) {
            showErrorToast(parseError, '解析服务器返回的 DSL 失败');
          }
        }
        showSuccessToast('Plan DSL 校验通过');
      })
      .catch((error) => {
        showErrorToast(error, 'Plan DSL 校验失败');
      })
      .finally(() => setIsValidating(false));
  };

  const handleFormat = () => {
    const base = parseResult.plan ?? lastValidDefinitionRef.current;
    if (!base) return;
    const synchronized: PlanDefinition = {
      ...base,
      name: metadata.name,
      version: metadata.version,
      description: metadata.description || undefined,
    };
    setDefinitionText(stringifyPlanDefinition(synchronized));
    lastValidDefinitionRef.current = synchronized;
  };

  const handleGenerateDialogChange = (open: boolean) => {
    setGenerateDialogOpen(open);
    if (!open && generateDialogWasOpenRef.current) {
      setGenerateForm(createGenerateFormState());
    }
    generateDialogWasOpenRef.current = open;
  };

  const handleGenerateSubmit = async () => {
    if (!generateForm.prompt.trim()) {
      showErrorToast(new Error('提示词不能为空'), '生成计划失败');
      return;
    }
    setIsGenerating(true);
    setGenerationProgress('');
    try {
      // 根据模式显示不同的进度提示
      if (generateForm.mode === 'intelligent') {
        setGenerationProgress('正在分析需求...');
        // 模拟进度更新（实际进度由后端控制）
        setTimeout(() => setGenerationProgress('正在匹配 Agent...'), 500);
        setTimeout(() => setGenerationProgress('正在构建执行拓扑...'), 1000);
        setTimeout(() => setGenerationProgress('正在生成 Plan DSL...'), 1500);
      } else {
        setGenerationProgress('正在生成计划草案...');
      }

      const response = await generatePlanDefinition({
        prompt: generateForm.prompt.trim(),
        topic: generateForm.topic.trim() || undefined,
        tone: generateForm.tone.trim() || undefined,
        include_images: generateForm.includeImages,
      }, generateForm.mode);
      
      setGenerationProgress('生成完成！');
      
      setDefinitionText(response.definition);
      const generatedPlan = parsePlanDefinition(response.definition);
      lastValidDefinitionRef.current = generatedPlan;
      setMetadata((prev) => ({
        ...prev,
        name: generatedPlan.name,
        version: generatedPlan.version,
        description: generatedPlan.description || '',
      }));
      setSelectedStepIndex(null);
      showSuccessToast('计划草案已生成', response.summary);
      handleGenerateDialogChange(false);
    } catch (error: any) {
      // 更友好的错误提示
      const errorMessage = error?.message || '生成失败，请检查配置或重试';
      const isConfigError = errorMessage.includes('config') || errorMessage.includes('配置');
      const isNetworkError = errorMessage.includes('network') || errorMessage.includes('网络');
      
      let userFriendlyMessage = errorMessage;
      if (isConfigError) {
        userFriendlyMessage = 'Pangu 配置未启用或配置错误，请前往「平台引擎配置中心」检查配置';
      } else if (isNetworkError) {
        userFriendlyMessage = '网络错误，请检查连接后重试';
      }
      
      showErrorToast(new Error(userFriendlyMessage), '生成计划失败');
    } finally {
      setIsGenerating(false);
      setGenerationProgress('');
    }
  };

  const handleSave = async () => {
    setIsSaving(true);
    try {
      const parsed = parsePlanDefinition(definitionText);
      const normalized: PlanDefinition = {
        ...parsed,
        name: metadata.name,
        version: metadata.version,
        description: metadata.description || undefined,
      };
      const payload = {
        name: metadata.name,
        version: metadata.version,
        description: metadata.description || undefined,
        status: metadata.status,
        definition: stringifyPlanDefinition(normalized),
      };

      if (mode === 'create') {
        const created = await createPlan(payload);
        showSuccessToast('计划创建成功', created.name);
        setInitialSnapshot({
          meta: { ...metadata },
          definition: payload.definition,
        });
        router.replace(`/plans/editor/${created.id}`);
      } else if (planId) {
        const updated = await updatePlan(planId, payload);
        setLoadedPlan(updated);
        showSuccessToast('计划已保存', updated.name);
        setInitialSnapshot({
          meta: { ...metadata },
          definition: payload.definition,
        });
      }
      setDefinitionText(payload.definition);
      lastValidDefinitionRef.current = parsePlanDefinition(payload.definition);
    } catch (error) {
      showErrorToast(error, '保存计划失败');
    } finally {
      setIsSaving(false);
    }
  };

  const isDirty = useMemo(() => {
    if (!initialSnapshot) return true;
    return (
      initialSnapshot.definition !== definitionText ||
      initialSnapshot.meta.name !== metadata.name ||
      initialSnapshot.meta.version !== metadata.version ||
      initialSnapshot.meta.description !== metadata.description ||
      initialSnapshot.meta.status !== metadata.status
    );
  }, [definitionText, initialSnapshot, metadata]);

  const stats = useMemo(() => {
    if (!parseResult.plan) {
      return { steps: 0, agents: 0, finalize: false };
    }
    const agentSet = new Set<string>();
    parseResult.plan.steps.forEach((step) => {
      if (typeof step === 'object' && 'parallel' in step) {
        // Parallel block
        step.parallel.forEach((subStep) => {
           if (subStep.agent) {
             agentSet.add(subStep.agent);
           }
        });
      } else {
        const agent = typeof step === 'string' ? step : step.agent;
        if (agent) {
            agentSet.add(agent);
        }
      }
    });
    return {
      steps: parseResult.plan.steps.length,
      agents: agentSet.size,
      finalize: Boolean(parseResult.plan.finalize),
    };
  }, [parseResult.plan]);

  const planLevelLlmDefault =
    parseResult.plan?.llm_policies?.default ?? modelOptions[0] ?? 'balanced';
  const planLevelOverrides = parseResult.plan?.llm_policies?.overrides ?? {};
  const planLevelOverrideEntries = Object.entries(planLevelOverrides);
  const mergedModelOptions = useMemo(() => {
    const extras = [
      planLevelLlmDefault,
      ...Object.values(planLevelOverrides ?? {}),
    ].filter(Boolean) as string[];
    return Array.from(new Set([...modelOptions, ...extras]));
  }, [modelOptions, planLevelLlmDefault, planLevelOverrides]);

  const handlePlanDefaultPolicyChange = (alias: string) => {
    mutateDefinition((definition) => {
      const policies = ensureLlmPolicies(definition, alias);
      policies.default = alias;
    });
  };

  const handleAddLlmOverride = () => {
    mutateDefinition((definition) => {
      const policies = ensureLlmPolicies(definition, planLevelLlmDefault);
      const overrides = { ...(policies.overrides ?? {}) };
      const baseKey = 'step_override';
      let suffix = Object.keys(overrides).length + 1;
      let candidate = `${baseKey}_${suffix}`;
      while (overrides[candidate]) {
        suffix += 1;
        candidate = `${baseKey}_${suffix}`;
      }
      overrides[candidate] = mergedModelOptions[0] || planLevelLlmDefault;
      policies.overrides = overrides;
    });
  };

  const handleLlmOverrideKeyChange = (oldKey: string, newKey: string) => {
    if (oldKey === newKey) return;
    mutateDefinition((definition) => {
      const policies = ensureLlmPolicies(definition, planLevelLlmDefault);
      const overrides = { ...(policies.overrides ?? {}) };
      if (!(oldKey in overrides)) {
        return;
      }
      const value = overrides[oldKey];
      delete overrides[oldKey];
      overrides[newKey] = value;
      policies.overrides = overrides;
    });
  };

  const handleLlmOverrideValueChange = (key: string, value: string) => {
    mutateDefinition((definition) => {
      const policies = ensureLlmPolicies(definition, planLevelLlmDefault);
      if (!policies.overrides) {
        policies.overrides = {};
      }
      policies.overrides[key] = value;
    });
  };

  const handleRemoveLlmOverride = (key: string) => {
    mutateDefinition((definition) => {
      const policies = ensureLlmPolicies(definition, planLevelLlmDefault);
      if (!policies.overrides || !(key in policies.overrides)) {
        return;
      }
      delete policies.overrides[key];
      if (Object.keys(policies.overrides).length === 0) {
        delete policies.overrides;
      }
    });
  };

  if (loadingPlan) {
    return (
      <div className="p-8 text-sm text-muted-foreground">正在加载计划详情...</div>
    );
  }

  // 新建模式下显示 AI 引导界面
  if (showAIGuide && mode === 'create') {
    const handleAIGenerate = async (prompt: string, aiMode: 'template' | 'intelligent') => {
      setIsGenerating(true);
      try {
        const result = await generatePlanDefinition(
          {
            prompt,
            topic: '',
            tone: '',
            include_images: false,
          },
          aiMode
        );
        if (result.definition) {
          setDefinitionText(result.definition);
          const parsed = parsePlanDefinition(result.definition);
          if (parsed) {
            setMetadata({
              name: parsed.name || 'ai_generated_plan',
              version: parsed.version || '1.0.0',
              description: parsed.description || '',
              status: 'draft',
            });
          }
        }
        setShowAIGuide(false);
        showSuccessToast('计划已生成', '您可以在编辑器中进行调整');
      } catch (error) {
        showErrorToast(error, '生成失败');
      } finally {
        setIsGenerating(false);
      }
    };

    return (
      <div className="p-8">
        <AIGenerateGuide
          onSkip={() => setShowAIGuide(false)}
          onGenerate={handleAIGenerate}
        />
      </div>
    );
  }

  return (
    <Dialog open={generateDialogOpen} onOpenChange={handleGenerateDialogChange}>
      <div className="p-8 space-y-6">
        <div className="flex flex-col gap-4">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <p className="text-sm text-muted-foreground">计划编辑器</p>
              <h1 className="text-3xl font-semibold">{metadata.name || '未命名计划'}</h1>
              {loadedPlan && (
                <p className="text-xs text-muted-foreground">
                  ID: <span className="font-mono">{loadedPlan.id}</span> · 更新于{' '}
                  {new Date(loadedPlan.updated_at).toLocaleString('zh-CN')}
                </p>
              )}
            </div>
            <div className="flex gap-2 items-center">
              <span
                className={`text-xs px-3 py-1 rounded-full ${
                  metadata.status === 'published'
                    ? 'bg-green-100 text-green-700'
                    : metadata.status === 'archived'
                      ? 'bg-gray-200 text-muted-foreground'
                      : 'bg-yellow-100 text-yellow-700'
                }`}
              >
                {PLAN_STATUS_OPTIONS.find((option) => option.value === metadata.status)?.label}
              </span>
              <span className="text-xs text-muted-foreground">{isDirty ? '未保存变更' : '已保存'}</span>
              <DialogTrigger asChild>
                <Button variant="outline">盘古生成</Button>
              </DialogTrigger>
              <Button variant="outline" onClick={handleValidate} disabled={isValidating}>
                {isValidating ? '校验中…' : '校验 DSL'}
              </Button>
              <Button variant="outline" onClick={runPlanValidation} disabled={isValidating || !!parseResult.error}>
                {isValidating ? '校验中…' : '校验依赖'}
              </Button>
              <Button variant="outline" onClick={handleFormat}>
                格式化
              </Button>
              <Button
                onClick={handleSave}
                disabled={isSaving || (mode === 'edit' && !isDirty)}
              >
                {mode === 'create' ? '创建计划' : isSaving ? '保存中...' : '保存变更'}
              </Button>
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-4 gap-4 bg-card border border-border rounded-lg p-4">
            <div>
              <p className="text-xs text-muted-foreground">步骤数量</p>
              <p className="text-2xl font-semibold">{stats.steps}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">独立 Agent</p>
              <p className="text-2xl font-semibold">{stats.agents}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">Finalize 状态</p>
              <p className="text-2xl font-semibold">{stats.finalize ? '已配置' : '缺失'}</p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">模式</p>
              <p className="text-2xl font-semibold">{activeTab === 'visual' ? '可视化' : 'DSL'}</p>
            </div>
          </div>
          {validationErrorList.length > 0 && (
            <div className="rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
              <div className="font-medium">依赖校验未通过</div>
              <ul className="mt-1 list-disc list-inside text-[12px] space-y-0.5">
                {validationErrorList.map((err, idx) => (
                  <li key={idx}>
                    {err.detail ||
                      err.error ||
                      `${err.alias_in_plan || err.agent_key || ''} ${err.agent_version_tag || ''}`}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <div className="bg-card border border-border rounded-lg p-4 space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <Label className="text-xs text-muted-foreground">计划名称</Label>
              <Input value={metadata.name} onChange={(e) => handleMetadataChange('name', e.target.value)} />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">版本</Label>
              <Input value={metadata.version} onChange={(e) => handleMetadataChange('version', e.target.value)} />
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">状态</Label>
              <Select
                value={metadata.status}
                onValueChange={(value) => handleMetadataChange('status', value as PlanStatus)}
              >
                <SelectTrigger>
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  {PLAN_STATUS_OPTIONS.map((option) => (
                    <SelectItem key={option.value} value={option.value}>
                      {option.label}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div className="md:col-span-2">
              <Label className="text-xs text-muted-foreground">描述</Label>
              <Textarea
                value={metadata.description}
                onChange={(e) => handleMetadataChange('description', e.target.value)}
                rows={2}
              />
            </div>
          </div>
        </div>

        <div className="bg-card border border-border rounded-lg p-4 space-y-4">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs text-muted-foreground uppercase tracking-wide">LLM 策略</p>
              <h2 className="text-lg font-semibold text-foreground">Gateway 模型配置</h2>
            </div>
            {modelsLoading ? (
              <span className="text-xs text-muted-foreground">加载模型…</span>
            ) : modelsError ? (
              <span className="text-xs text-red-500">{modelsError}</span>
            ) : null}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <Label className="text-xs text-muted-foreground">Plan 默认模型</Label>
              <Select
                value={planLevelLlmDefault}
                onValueChange={handlePlanDefaultPolicyChange}
              >
                <SelectTrigger className="mt-1">
                  <SelectValue placeholder="选择模型别名" />
                </SelectTrigger>
                <SelectContent>
                  {mergedModelOptions.map((alias) => (
                    <SelectItem key={alias} value={alias}>
                      {alias}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              <p className="text-[11px] text-muted-foreground mt-1">
                未设置 override 的步骤会继承该模型策略。
              </p>
            </div>
            <div className="bg-muted/50 border border-dashed border-border rounded p-3 text-[11px] text-foreground">
              <p className="font-semibold text-foreground">提示</p>
              <p className="mt-1 text-foreground">
                override 键支持 Step ID（如 <code className="bg-muted px-1 py-0.5 rounded">draft_cn</code>）或 Agent 名（如 <code className="bg-muted px-1 py-0.5 rounded">scribe_writer</code>）。
              </p>
            </div>
          </div>
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <Label className="text-xs text-muted-foreground">Override 列表</Label>
              <Button variant="ghost" size="sm" onClick={handleAddLlmOverride}>
                + 添加 Override
              </Button>
            </div>
            {planLevelOverrideEntries.length === 0 ? (
              <p className="text-[11px] text-muted-foreground">尚未配置 override，所有步骤沿用默认模型。</p>
            ) : (
              planLevelOverrideEntries.map(([target, alias], index) => (
                <div
                  key={`${target}-${index}`}
                  className="flex flex-col md:flex-row gap-2 items-start md:items-center"
                >
                  <Input
                    className="flex-1 font-mono text-xs"
                    placeholder="Step ID 或 Agent 名"
                    value={target}
                    onChange={(e) => handleLlmOverrideKeyChange(target, e.target.value)}
                  />
                  <Select
                    value={alias}
                    onValueChange={(value) => handleLlmOverrideValueChange(target, value)}
                  >
                    <SelectTrigger className="w-full md:w-48">
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      {mergedModelOptions.map((model) => (
                        <SelectItem key={model} value={model}>
                          {model}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <Button
                    variant="ghost"
                    size="sm"
                    className="text-muted-foreground hover:text-red-500"
                    onClick={() => handleRemoveLlmOverride(target)}
                  >
                    删除
                  </Button>
                </div>
              ))
            )}
          </div>
        </div>

        <Tabs
          value={activeTab}
          onValueChange={(value) => setActiveTab(value as 'visual' | 'dsl')}
          className="space-y-4"
        >
          <TabsList>
            <TabsTrigger value="visual">可视化编排</TabsTrigger>
            <TabsTrigger value="dsl">Plan DSL</TabsTrigger>
          </TabsList>

          <TabsContent value="visual">
            {/* 步骤指示器 - 快速导航 */}
            <PlanStepIndicator
              steps={planStepsForIndicator}
              currentStepId={selectedStepIndex != null && planStepsForIndicator[selectedStepIndex]
                ? planStepsForIndicator[selectedStepIndex].id
                : null}
              onSelectStep={handleSelectStepById}
              className="mb-4"
            />

            {/* 数据流概览 */}
            {dataFlowSteps.length > 0 && (
              <DataFlowOverview
                steps={dataFlowSteps}
                className="mb-4 bg-card border border-border rounded-lg"
              />
            )}

            <div className="flex gap-4 min-h-[540px]">
              <AgentPalette
                agents={paletteAgents}
                loading={agentsLoading}
                onAdd={handleAddPaletteItem}
                onDragStart={() => setIsDraggingAgent(true)}
                onDragEnd={() => setIsDraggingAgent(false)}
              />
              <PlanEditorCanvas
                graph={planGraph}
                selectedStepIndex={selectedStepIndex}
                onSelectStep={setSelectedStepIndex}
                onReorderSteps={handleReorderStepsFromGraph}
                onInsertNode={handleInsertNodeFromCanvas}
                nodeErrors={nodeErrorMap}
                onRequestDelete={handleRemoveStepById}
                isDraggingAgent={isDraggingAgent}
                onDragEnd={() => setIsDraggingAgent(false)}
              />
            {selectedParallelDraft ? (
              <ParallelConfigPanel
                config={selectedParallelDraft}
                onChange={handleParallelUpdate}
                onRemove={handleRemoveStep}
              />
            ) : (
              <ConfigPanel
                selectedStep={selectedStepDraft}
                onChange={handleStepUpdate}
                onRemove={handleRemoveStep}
                errors={selectedStepErrors}
                modelOptions={mergedModelOptions}
                outputHints={upstreamOutputHints}
              />
            )}
          </div>
        </TabsContent>

          <TabsContent value="dsl">
            <div className="space-y-4">
              <div className="space-y-2">
                <Textarea
                  value={definitionText}
                  onChange={(e) => setDefinitionText(e.target.value)}
                  rows={20}
                  className="font-mono text-sm"
                  spellCheck={false}
                  data-testid="dsl-textarea"
                />
                {parseResult.error ? (
                  <p className="text-sm text-red-500">{parseResult.error}</p>
                ) : (
                  <p className="text-xs text-green-600">DSL 校验通过</p>
                )}
              </div>
              {initialSnapshot?.definition && initialSnapshot.definition !== definitionText && (
                <div className="border border-border rounded-lg overflow-hidden">
                  <div className="px-4 py-2 bg-muted/50 border-b border-border flex items-center justify-between text-sm text-foreground">
                    <span>Plan Diff（与最近一次保存的版本对比）</span>
                    <span className="text-xs text-muted-foreground">绿色：新增 · 红色：删除</span>
                  </div>
                  <div className="max-h-[400px] overflow-auto text-sm">
                    <ReactDiffViewer
                      oldValue={initialSnapshot.definition}
                      newValue={definitionText}
                      splitView
                      useDarkTheme={false}
                      showDiffOnly={false}
                      hideLineNumbers
                    />
                  </div>
                </div>
              )}
            </div>
          </TabsContent>
        </Tabs>
      </div>

      <DialogContent className="sm:max-w-lg">
        <DialogHeader>
          <DialogTitle>盘古生成计划草案</DialogTitle>
          <DialogDescription>输入提示词，系统会自动生成一份 Plan DSL 初稿，您可以再进行微调。</DialogDescription>
        </DialogHeader>
        <div className="space-y-4">
          <div>
            <Label className="text-xs text-muted-foreground">提示词 *</Label>
            <Textarea
              value={generateForm.prompt}
              onChange={(e) =>
                setGenerateForm((prev) => ({
                  ...prev,
                  prompt: e.target.value,
                }))
              }
              rows={4}
              placeholder="例如：为医药站点生成一篇高血压科普文章"
              spellCheck={false}
            />
          </div>

          <Tabs
            value={generateForm.mode}
            onValueChange={(value) =>
              setGenerateForm((prev) => ({ ...prev, mode: value as 'template' | 'intelligent' }))
            }
            className="w-full"
          >
            <TabsList className="grid w-full grid-cols-2 mb-4">
              <TabsTrigger value="template">模板模式</TabsTrigger>
              <TabsTrigger value="intelligent">智能编排 ✨</TabsTrigger>
            </TabsList>

            <TabsContent value="template" className="space-y-4">
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                <div>
                  <Label className="text-xs text-muted-foreground">主题（可选）</Label>
                  <Input
                    value={generateForm.topic}
                    onChange={(e) =>
                      setGenerateForm((prev) => ({
                        ...prev,
                        topic: e.target.value,
                      }))
                    }
                    placeholder="例如：hypertension"
                  />
                </div>
                <div>
                  <Label className="text-xs text-muted-foreground">语气（可选）</Label>
                  <Input
                    value={generateForm.tone}
                    onChange={(e) =>
                      setGenerateForm((prev) => ({
                        ...prev,
                        tone: e.target.value,
                      }))
                    }
                    placeholder="professional / friendly"
                  />
                </div>
              </div>
              <div className="flex items-center gap-2">
                <Switch
                  checked={generateForm.includeImages}
                  onCheckedChange={(checked) =>
                    setGenerateForm((prev) => ({
                      ...prev,
                      includeImages: checked,
                    }))
                  }
                />
                <Label className="text-sm text-muted-foreground">包含插图节点</Label>
              </div>
            </TabsContent>

            <TabsContent value="intelligent">
              <div className="bg-muted/50 p-4 rounded-lg border border-border text-sm text-foreground leading-relaxed">
                <p>
                  盘古将深度分析您的提示词需求，自动执行以下操作：
                </p>
                <ul className="list-disc list-inside mt-2 space-y-1 ml-1">
                  <li>智能匹配最适合的 Agent 能力</li>
                  <li>构建最优执行拓扑（并行/串行）</li>
                  <li>自动推导 Step 间的 IO 数据流映射</li>
                </ul>
              </div>
            </TabsContent>
          </Tabs>
        </div>
        {/* 生成进度提示 */}
        {isGenerating && generationProgress && (
          <div className="px-6 py-3 bg-muted/50 border-t border-border">
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="h-4 w-4 animate-spin" />
              <span>{generationProgress}</span>
            </div>
          </div>
        )}
        <DialogFooter className="gap-2">
          <Button variant="outline" onClick={() => handleGenerateDialogChange(false)} disabled={isGenerating}>
            取消
          </Button>
          <Button onClick={handleGenerateSubmit} disabled={isGenerating}>
            {isGenerating ? (
              <>
                <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                生成中…
              </>
            ) : (
              '生成草案'
            )}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
};

export default PlanEditorClient;
