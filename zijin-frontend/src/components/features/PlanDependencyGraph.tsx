/**
 * Plan 依赖关系可视化组件（多层级）
 * 展示 Plan 及其依赖的 Agent 的完整依赖关系图
 */
'use client';

import React, { useMemo } from 'react';
import ReactFlow, {
  Background,
  Controls,
  MiniMap,
  Node,
  Edge,
  NodeTypes,
  MarkerType,
  Position,
  Handle,
  type NodeProps,
} from 'reactflow';
import 'reactflow/dist/style.css';
import { Badge } from '@/components/ui/badge';
import Link from 'next/link';
import type { PlanDependency } from '@/lib/api/registry/types';

interface PlanDependencyGraphProps {
  planKey: string;
  planVersion?: string;
  dependencies: PlanDependency[];
  className?: string;
  height?: string;
}

interface DependencyNodeData {
  label: string;
  type: 'plan' | 'agent';
  key: string;
  version?: string;
  alias?: string;
  stepOrder?: number;
  stepId?: string;
  hasError?: boolean;
  error?: string;
  href?: string;
}

// Plan 节点组件
function PlanNode({ data }: NodeProps<DependencyNodeData>) {
  return (
    <div className="px-4 py-3 bg-blue-50 dark:bg-blue-950 border-2 border-blue-500 rounded-lg shadow-lg min-w-[200px]">
      <Handle type="target" position={Position.Top} className="!w-3 !h-3 !bg-blue-500" />
      <div className="space-y-2">
        <div className="flex items-center gap-2">
          <div className="w-3 h-3 rounded-full bg-blue-500"></div>
          <span className="text-xs font-semibold text-blue-700 dark:text-blue-300">PLAN</span>
        </div>
        <div className="font-semibold text-sm text-blue-900 dark:text-blue-100">{data.label}</div>
        {data.version && (
          <Badge variant="outline" className="text-xs">
            {data.version}
          </Badge>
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
      <Handle type="source" position={Position.Bottom} className="!w-3 !h-3 !bg-blue-500" />
    </div>
  );
}

// Agent 节点组件
function AgentNode({ data }: NodeProps<DependencyNodeData>) {
  return (
    <div
      className={`px-4 py-3 border-2 rounded-lg shadow-lg min-w-[200px] ${
        data.hasError
          ? 'bg-red-50 dark:bg-red-950 border-red-500'
          : 'bg-green-50 dark:bg-green-950 border-green-500'
      }`}
    >
      <Handle type="target" position={Position.Top} className="!w-3 !h-3" />
      <div className="space-y-2">
        <div className="flex items-center gap-2">
          <div
            className={`w-3 h-3 rounded-full ${data.hasError ? 'bg-red-500' : 'bg-green-500'}`}
          ></div>
          <span
            className={`text-xs font-semibold ${
              data.hasError
                ? 'text-red-700 dark:text-red-300'
                : 'text-green-700 dark:text-green-300'
            }`}
          >
            AGENT
          </span>
        </div>
        <div
          className={`font-semibold text-sm font-mono ${
            data.hasError
              ? 'text-red-900 dark:text-red-100'
              : 'text-green-900 dark:text-green-100'
          }`}
        >
          {data.label}
        </div>
        {data.version && (
          <Badge variant="outline" className="text-xs">
            {data.version}
          </Badge>
        )}
        {data.alias && (
          <div className="text-xs text-muted-foreground">别名: {data.alias}</div>
        )}
        {data.stepOrder !== undefined && (
          <div className="text-xs text-muted-foreground">顺序: {data.stepOrder}</div>
        )}
        {data.hasError && data.error && (
          <div className="text-xs text-red-600 dark:text-red-400 mt-1 p-1 bg-red-100 dark:bg-red-900 rounded">
            {data.error}
          </div>
        )}
        {data.href && !data.hasError && (
          <Link
            href={data.href}
            className="mt-2 text-xs text-green-600 dark:text-green-400 hover:underline block"
            onClick={(e) => e.stopPropagation()}
          >
            查看详情 →
          </Link>
        )}
      </div>
      <Handle type="source" position={Position.Bottom} className="!w-3 !h-3" />
    </div>
  );
}

const nodeTypes: NodeTypes = {
  plan: PlanNode,
  agent: AgentNode,
};

export function PlanDependencyGraph({
  planKey,
  planVersion,
  dependencies = [],
  className = '',
  height = '600px',
}: PlanDependencyGraphProps) {
  const { flowNodes, flowEdges } = useMemo(() => {
    const flowNodes: Node<DependencyNodeData>[] = [];
    const flowEdges: Edge[] = [];

    // 中心节点：Plan
    flowNodes.push({
      id: `plan-${planKey}`,
      type: 'plan',
      position: { x: 400, y: 50 },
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
    const spacing = Math.min(800 / Math.max(agentCount, 1), 300);
    dependencies.forEach((dep, idx) => {
      const x = 100 + idx * spacing;
      const y = 350;
      const agentKey = dep.agent_key || dep.agent_id || `agent-${idx}`;
      const hasError = !!dep.error;

      flowNodes.push({
        id: `agent-${agentKey}`,
        type: 'agent',
        position: { x, y },
        data: {
          label: agentKey,
          type: 'agent',
          key: agentKey,
          version: dep.agent_version_tag,
          alias: dep.alias_in_plan,
          stepOrder: dep.step_order,
          stepId: dep.step_id,
          hasError,
          error: dep.error,
          href: hasError ? undefined : `/atomic-agents/${agentKey}`,
        },
      });

      // Plan -> Agent 边
      flowEdges.push({
        id: `edge-${planKey}-${agentKey}`,
        source: `plan-${planKey}`,
        target: `agent-${agentKey}`,
        type: 'smoothstep',
        markerEnd: {
          type: MarkerType.ArrowClosed,
          color: hasError ? '#ef4444' : '#3b82f6',
        },
        style: {
          stroke: hasError ? '#ef4444' : '#3b82f6',
          strokeWidth: hasError ? 3 : 2,
          strokeDasharray: hasError ? '5,5' : undefined,
        },
        label: dep.alias_in_plan || dep.step_order?.toString() || '',
        labelStyle: {
          fill: hasError ? '#ef4444' : '#3b82f6',
          fontWeight: 600,
          fontSize: 10,
        },
      });
    });

    return { flowNodes, flowEdges };
  }, [planKey, planVersion, dependencies]);

  if (flowNodes.length === 0) {
    return (
      <div className={`flex items-center justify-center border rounded-lg ${className}`} style={{ height }}>
        <div className="text-muted-foreground text-sm">暂无依赖数据</div>
      </div>
    );
  }

  return (
    <div className={`border rounded-lg bg-background ${className}`} style={{ height }}>
      <ReactFlow
        nodes={flowNodes}
        edges={flowEdges}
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
            const data = node.data as DependencyNodeData;
            return data.hasError ? '#ef4444' : '#10b981';
          }}
          className="bg-background border"
        />
      </ReactFlow>
    </div>
  );
}

