/**
 * 数据血缘可视化组件
 * 使用 React Flow 展示 Plan 和 Agent 之间的依赖关系
 */
'use client';

import React, { useMemo, useCallback } from 'react';
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  Node,
  Edge,
  NodeTypes,
  MarkerType,
  Position,
  type NodeProps,
  type EdgeProps,
} from 'reactflow';
import 'reactflow/dist/style.css';
import { Badge } from '@/components/ui/badge';
import Link from 'next/link';

interface DependencyNodeData {
  label: string;
  type: 'plan' | 'agent';
  key: string;
  version?: string;
  alias?: string;
  stepOrder?: number;
  href?: string;
}

interface DependencyGraphProps {
  planKey?: string;
  planVersion?: string;
  dependencies?: Array<{
    agent_key: string;
    agent_version_tag?: string;
    alias_in_plan?: string;
    step_order?: number;
  }>;
  impactedPlans?: Array<{
    plan_key: string;
    plan_name?: string;
    plan_version?: string;
    alias_in_plan?: string;
    step_order?: number;
  }>;
  agentKey?: string;
  className?: string;
  height?: string;
}

// Plan 节点组件
function PlanNode({ data }: NodeProps<DependencyNodeData>) {
  return (
    <div className="px-4 py-3 bg-blue-50 dark:bg-blue-950 border-2 border-blue-500 rounded-lg shadow-md min-w-[180px]">
      <div className="flex items-center gap-2 mb-1">
        <div className="w-3 h-3 rounded-full bg-blue-500"></div>
        <span className="text-xs font-semibold text-blue-700 dark:text-blue-300">PLAN</span>
      </div>
      <div className="font-semibold text-sm text-blue-900 dark:text-blue-100">{data.label}</div>
      {data.version && (
        <div className="mt-1">
          <Badge variant="outline" className="text-xs">
            {data.version}
          </Badge>
        </div>
      )}
      {data.href && (
        <Link
          href={data.href}
          className="mt-2 text-xs text-blue-600 dark:text-blue-400 hover:underline block"
          onClick={(e) => e.stopPropagation()}
        >
          查看详情 →
        </Link>
      )}
    </div>
  );
}

// Agent 节点组件
function AgentNode({ data }: NodeProps<DependencyNodeData>) {
  return (
    <div className="px-4 py-3 bg-green-50 dark:bg-green-950 border-2 border-green-500 rounded-lg shadow-md min-w-[180px]">
      <div className="flex items-center gap-2 mb-1">
        <div className="w-3 h-3 rounded-full bg-green-500"></div>
        <span className="text-xs font-semibold text-green-700 dark:text-green-300">AGENT</span>
      </div>
      <div className="font-semibold text-sm text-green-900 dark:text-green-100 font-mono">
        {data.label}
      </div>
      {data.version && (
        <div className="mt-1">
          <Badge variant="outline" className="text-xs">
            {data.version}
          </Badge>
        </div>
      )}
      {data.alias && (
        <div className="mt-1 text-xs text-muted-foreground">别名: {data.alias}</div>
      )}
      {data.stepOrder !== undefined && (
        <div className="mt-1 text-xs text-muted-foreground">顺序: {data.stepOrder}</div>
      )}
      {data.href && (
        <Link
          href={data.href}
          className="mt-2 text-xs text-green-600 dark:text-green-400 hover:underline block"
          onClick={(e) => e.stopPropagation()}
        >
          查看详情 →
        </Link>
      )}
    </div>
  );
}

const nodeTypes: NodeTypes = {
  plan: PlanNode,
  agent: AgentNode,
};

export function DependencyGraph({
  planKey,
  planVersion,
  dependencies = [],
  impactedPlans = [],
  agentKey,
  className = '',
  height = '600px',
}: DependencyGraphProps) {
  const { nodes, edges } = useMemo(() => {
    const nodes: Node<DependencyNodeData>[] = [];
    const edges: Edge[] = [];

    // 场景1: Plan 依赖查询（Plan -> Agents）
    if (planKey && dependencies.length > 0) {
      // 中心节点：Plan
      nodes.push({
        id: `plan-${planKey}`,
        type: 'plan',
        position: { x: 400, y: 100 },
        data: {
          label: planKey,
          type: 'plan',
          key: planKey,
          version: planVersion,
          href: `/site-plans/${planKey}`,
        },
      });

      // 依赖的 Agent 节点（水平排列）
      const agentCount = dependencies.length;
      const spacing = 800 / Math.max(agentCount, 1);
      dependencies.forEach((dep, idx) => {
        const x = 100 + idx * spacing;
        const y = 400;
        nodes.push({
          id: `agent-${dep.agent_key}`,
          type: 'agent',
          position: { x, y },
          data: {
            label: dep.agent_key,
            type: 'agent',
            key: dep.agent_key,
            version: dep.agent_version_tag,
            alias: dep.alias_in_plan,
            stepOrder: dep.step_order,
            href: `/atomic-agents/${dep.agent_key}`,
          },
        });

        // Plan -> Agent 边
        edges.push({
          id: `edge-${planKey}-${dep.agent_key}`,
          source: `plan-${planKey}`,
          target: `agent-${dep.agent_key}`,
          type: 'smoothstep',
          markerEnd: {
            type: MarkerType.ArrowClosed,
            color: '#3b82f6',
          },
          style: { stroke: '#3b82f6', strokeWidth: 2 },
          label: dep.alias_in_plan || dep.step_order?.toString(),
          labelStyle: { fill: '#3b82f6', fontWeight: 600 },
        });
      });
    }

    // 场景2: Agent 影响分析（Agent -> Plans）
    if (agentKey && impactedPlans.length > 0) {
      // 中心节点：Agent
      nodes.push({
        id: `agent-${agentKey}`,
        type: 'agent',
        position: { x: 400, y: 100 },
        data: {
          label: agentKey,
          type: 'agent',
          key: agentKey,
          href: `/atomic-agents/${agentKey}`,
        },
      });

      // 受影响的 Plan 节点（水平排列）
      const planCount = impactedPlans.length;
      const spacing = 800 / Math.max(planCount, 1);
      impactedPlans.forEach((plan, idx) => {
        const x = 100 + idx * spacing;
        const y = 400;
        nodes.push({
          id: `plan-${plan.plan_key}`,
          type: 'plan',
          position: { x, y },
          data: {
            label: plan.plan_name || plan.plan_key,
            type: 'plan',
            key: plan.plan_key,
            version: plan.plan_version,
            alias: plan.alias_in_plan,
            stepOrder: plan.step_order,
            href: `/site-plans/${plan.plan_key}`,
          },
        });

        // Agent -> Plan 边
        edges.push({
          id: `edge-${agentKey}-${plan.plan_key}`,
          source: `agent-${agentKey}`,
          target: `plan-${plan.plan_key}`,
          type: 'smoothstep',
          markerEnd: {
            type: MarkerType.ArrowClosed,
            color: '#10b981',
          },
          style: { stroke: '#10b981', strokeWidth: 2 },
          label: plan.alias_in_plan || plan.step_order?.toString(),
          labelStyle: { fill: '#10b981', fontWeight: 600 },
        });
      });
    }

    return { nodes, edges };
  }, [planKey, planVersion, dependencies, agentKey, impactedPlans]);

  if (nodes.length === 0) {
    return (
      <div className={`flex items-center justify-center border rounded-lg ${className}`} style={{ height }}>
        <div className="text-muted-foreground text-sm">暂无数据可展示</div>
      </div>
    );
  }

  return (
    <div className={`border rounded-lg bg-background ${className}`} style={{ height }}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        nodeTypes={nodeTypes}
        fitView
        fitViewOptions={{ padding: 0.2, duration: 300 }}
        minZoom={0.1}
        maxZoom={2}
        defaultEdgeOptions={{
          type: 'smoothstep',
          animated: true,
        }}
      >
        <Background gap={16} size={1} className="opacity-20" />
        <Controls className="dark:[&_button]:bg-card dark:[&_button]:text-foreground dark:[&_button]:border-border" />
        <MiniMap
          nodeColor={(node) => {
            if (node.type === 'plan') return '#3b82f6';
            if (node.type === 'agent') return '#10b981';
            return '#gray';
          }}
          className="bg-background border"
        />
      </ReactFlow>
    </div>
  );
}

