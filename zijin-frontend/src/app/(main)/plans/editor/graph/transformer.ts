/**
 * Graph ⇄ Plan DSL 转换器（线性模式）
 *
 * 约束：
 * - 固定 Start / End 节点
 * - Agent 节点按顺序串联（无分支、无并行）
 * - React Flow 等画布层只需操作此处定义的 PlanLinearGraph
 */
import {
  clonePlanDefinition,
  type PlanDefinition,
  type PlanDefinitionStep,
  type PlanDefinitionStepObject,
} from '@/lib/plan-definition/schema';

export type PlanGraphNodeKind = 'start' | 'agent' | 'parallel' | 'approval' | 'end';

interface PlanGraphBaseNode {
  id: string;
  kind: PlanGraphNodeKind;
  label: string;
}

export interface PlanGraphStartNode extends PlanGraphBaseNode {
  kind: 'start';
}

export interface PlanGraphEndNode extends PlanGraphBaseNode {
  kind: 'end';
}

export interface PlanGraphAgentNode extends PlanGraphBaseNode {
  kind: 'agent';
  /** 线性顺序（0 开始） */
  order: number;
  /** Step ID（若 DSL 未提供，则为 transformer 生成） */
  stepId: string;
  /** Agent 标识（module.agent 或 manifest id） */
  agentId: string;
  /** 完整 Step 对象（含 params/on_error 等） */
  step: PlanDefinitionStepObject;
  inputsCount: number;
  outputsCount: number;
}

export interface PlanGraphParallelNode extends PlanGraphBaseNode {
  kind: 'parallel';
  order: number;
  stepId: string;
  subSteps: PlanDefinitionStepObject[];
  originalBlock: any;
}

export interface PlanGraphApprovalNode extends PlanGraphBaseNode {
  kind: 'approval';
  order: number;
  stepId: string;
  step: PlanDefinitionStepObject;
  reviewers?: string[];
  timeout_hours?: number;
  timeout_action?: string;
}

export type PlanGraphNode =
  | PlanGraphStartNode
  | PlanGraphAgentNode
  | PlanGraphParallelNode
  | PlanGraphApprovalNode
  | PlanGraphEndNode;

export interface PlanGraphEdge {
  id: string;
  source: string;
  target: string;
}

export interface PlanGraphIoEdge extends PlanGraphEdge {
  inputKey: string;
  expression: string;
  sourceStepId: string;
  sourceOutputPath?: string;
  displayLabel: string;
}

export interface PlanLinearGraph {
  nodes: PlanGraphNode[];
  edges: PlanGraphEdge[];
  ioEdges: PlanGraphIoEdge[];
}

export interface LinearGraphToPlanOptions {
  /**
   * 作为模板的 Plan Definition（保留 finalize/policies 等全局配置）
   */
  basePlan?: PlanDefinition;
  /**
   * 当 basePlan 不存在时用于生成 name/version
   */
  fallbackMeta?: {
    name: string;
    version: string;
    description?: string;
  };
}

function createStartNode(): PlanGraphStartNode {
  return {
    id: 'start',
    kind: 'start',
    label: 'Start',
  };
}

function createEndNode(agentCount: number): PlanGraphEndNode {
  return {
    id: 'end',
    kind: 'end',
    label: 'Finalize',
  };
}

function toStepObject(step: PlanDefinitionStep, index: number): PlanDefinitionStepObject {
  // Parallel block handling moved to planToLinearGraph
  const base: PlanDefinitionStepObject =
    typeof step === 'string' ? { agent: step } : { ...(step as PlanDefinitionStepObject) };
  if (!base.id) {
    base.id = `step_${index + 1}`;
  }
  // JSON 序列化深拷贝，避免引用原对象导致 UI 修改污染 source
  return JSON.parse(JSON.stringify(base)) as PlanDefinitionStepObject;
}

function ensureUniqueStepId(existingIds: Set<string>, proposed: string): string {
  if (!existingIds.has(proposed)) {
    existingIds.add(proposed);
    return proposed;
  }
  let suffix = 1;
  let nextId = `${proposed}_${suffix}`;
  while (existingIds.has(nextId)) {
    suffix += 1;
    nextId = `${proposed}_${suffix}`;
  }
  existingIds.add(nextId);
  return nextId;
}

/**
 * 将 Plan Definition 转换为线性 Graph（供 React Flow 使用）
 */
export function planToLinearGraph(plan: PlanDefinition | null | undefined): PlanLinearGraph {
  const start = createStartNode();
  const end = createEndNode(plan?.steps.length ?? 0);

  if (!plan) {
    return {
      nodes: [start, end],
      edges: [
        {
          id: 'start->end',
          source: 'start',
          target: 'end',
        },
      ],
      ioEdges: [],
    };
  }

  const nodes: PlanGraphNode[] = [start];
  const edges: PlanGraphEdge[] = [];
  const idSet = new Set<string>(['start', 'end']);

  const linearNodes: (PlanGraphAgentNode | PlanGraphParallelNode | PlanGraphApprovalNode)[] = plan.steps.map((step, index) => {
    // Check for Parallel Block
    if (typeof step === 'object' && 'parallel' in step) {
      const nodeId = ensureUniqueStepId(idSet, step.id || `step_${index + 1}`);
      const subSteps: PlanDefinitionStepObject[] = (step.parallel as any[]).map((sub, subIdx) => {
        const subBase = typeof sub === 'string' ? { agent: sub } : { ...sub };
        return {
          ...subBase,
          id: subBase.id || `${nodeId}_sub_${subIdx}`,
          agent: subBase.agent, // Explicitly copy agent
        };
      });

      return {
        id: nodeId,
        kind: 'parallel',
        label: step.id || 'Parallel Group',
        order: index,
        stepId: nodeId,
        subSteps: subSteps,
        originalBlock: step,
      };
    }

    const normalized = toStepObject(step, index);
    const nodeId = ensureUniqueStepId(idSet, normalized.id ?? `step_${index + 1}`);
    const inputsCount = normalized.inputs ? Object.keys(normalized.inputs).length : 0;
    const outputsCount = normalized.outputs ? Object.keys(normalized.outputs).length : 0;

    if (normalized.type === 'approval') {
      return {
        id: nodeId,
        kind: 'approval',
        label: normalized.title || normalized.id || 'Manual Review',
        order: index,
        stepId: normalized.id ?? nodeId,
        step: normalized,
        // Convert null to undefined for type compatibility
        reviewers: normalized.reviewers ?? undefined,
        timeout_hours: normalized.timeout_hours ?? undefined,
        timeout_action: normalized.timeout_action ?? undefined,
      };
    }

    return {
      id: nodeId,
      kind: 'agent',
      label: normalized.id ?? normalized.agent ?? 'unknown',
      order: index,
      stepId: normalized.id ?? nodeId,
      agentId: normalized.agent ?? '',
      step: normalized,
      inputsCount,
      outputsCount,
    };
  });

  const nodeIdByStepId = new Map<string, string>();
  linearNodes.forEach((node) => {
    nodeIdByStepId.set(node.stepId, node.id);
  });

  linearNodes.forEach((node, index) => {
    nodes.push(node);
    const prevId = index === 0 ? start.id : linearNodes[index - 1].id;
    edges.push({
      id: `${prevId}->${node.id}`,
      source: prevId,
      target: node.id,
    });
  });

  nodes.push(end);
  const tailId = linearNodes.length > 0 ? linearNodes[linearNodes.length - 1].id : start.id;
  edges.push({
    id: `${tailId}->end`,
    source: tailId,
    target: end.id,
  });

  const ioEdges = buildIoEdges(linearNodes, nodeIdByStepId);

  return {
    nodes,
    edges,
    ioEdges,
  };
}

function sortLinearNodes(
  nodes: PlanGraphNode[],
): (PlanGraphAgentNode | PlanGraphParallelNode | PlanGraphApprovalNode)[] {
  return nodes
    .filter(
      (node): node is PlanGraphAgentNode | PlanGraphParallelNode | PlanGraphApprovalNode =>
        node.kind === 'agent' || node.kind === 'parallel' || node.kind === 'approval',
    )
    .sort((a, b) => {
      if (a.order === b.order) {
        return a.id.localeCompare(b.id);
      }
      return a.order - b.order;
    });
}

/**
 * 将线性 Graph 回写为 Plan Definition
 */
export function linearGraphToPlan(
  graph: PlanLinearGraph,
  options?: LinearGraphToPlanOptions,
): PlanDefinition {
  const linearNodes = sortLinearNodes(graph.nodes);

  if (linearNodes.length === 0) {
    throw new Error('线性计划必须至少包含一个 Agent 节点');
  }

  const steps: PlanDefinitionStep[] = linearNodes.map((node, index) => {
    if (node.kind === 'parallel') {
      // Keep parallel block structure
      return node.originalBlock; 
      // Ideally we should reconstruct from node.subSteps if edited, 
      // but for now we just pass through since parallel editing inside visual editor is limited
    }

    if (node.kind === 'approval') {
      return JSON.parse(JSON.stringify(node.step)) as PlanDefinitionStepObject;
    }

    const cloned = JSON.parse(JSON.stringify(node.step)) as PlanDefinitionStepObject;
    cloned.id = cloned.id ?? node.stepId ?? `step_${index + 1}`;
    cloned.agent = cloned.agent || node.agentId;
    return cloned;
  });

  let nextPlan: PlanDefinition;
  if (options?.basePlan) {
    nextPlan = clonePlanDefinition(options.basePlan);
    nextPlan.steps = steps;
  } else {
    const fallbackName = options?.fallbackMeta?.name ?? 'linear_plan';
    const fallbackVersion = options?.fallbackMeta?.version ?? '1.0.0';
    nextPlan = {
      name: fallbackName,
      version: fallbackVersion,
      description: options?.fallbackMeta?.description,
      steps,
    };
  }

  return nextPlan;
}

/**
 * 提供一个空白 Graph（Start → End）
 */
export function createEmptyLinearGraph(): PlanLinearGraph {
  const start = createStartNode();
  const end = createEndNode(0);
  return {
    nodes: [start, end],
    edges: [{ id: 'start->end', source: start.id, target: end.id }],
    ioEdges: [],
  };
}

const STEP_OUTPUT_REF = /^\$\.steps\.([^.]+)\.outputs(?:\.(.+))?$/;

function parseStepOutputReference(expression: unknown):
  | {
      stepId: string;
      outputPath?: string;
      displayLabel: string;
    }
  | null {
  if (typeof expression !== 'string') {
    return null;
  }
  const trimmed = expression.trim();
  const match = STEP_OUTPUT_REF.exec(trimmed);
  if (!match) {
    return null;
  }
  const stepId = match[1];
  const outputPath = match[2] ?? undefined;
  const displayLabel = outputPath ? `${stepId}.${outputPath}` : `${stepId}.outputs`;
  return { stepId, outputPath, displayLabel };
}

function buildIoEdges(
  nodes: (PlanGraphAgentNode | PlanGraphParallelNode | PlanGraphApprovalNode)[],
  nodeIdByStepId: Map<string, string>,
): PlanGraphIoEdge[] {
  const edges: PlanGraphIoEdge[] = [];

  nodes.forEach((node) => {
    const step =
      node.kind === 'agent'
        ? node.step
        : node.kind === 'approval'
          ? node.step
          : null;
    if (!step?.inputs) {
      return;
    }

    Object.entries(step.inputs).forEach(([inputKey, expression]) => {
      const ref = parseStepOutputReference(expression);
      if (!ref) {
        return;
      }
      const sourceNodeId = nodeIdByStepId.get(ref.stepId);
      if (!sourceNodeId) {
        return;
      }
      const expressionText = typeof expression === 'string' ? expression : String(expression);
      edges.push({
        id: `io:${sourceNodeId}->${node.id}:${inputKey}`,
        source: sourceNodeId,
        target: node.id,
        inputKey,
        expression: expressionText,
        sourceStepId: ref.stepId,
        sourceOutputPath: ref.outputPath,
        displayLabel: `${inputKey} ← ${ref.displayLabel}`,
      });
    });
  });

  return edges;
}
