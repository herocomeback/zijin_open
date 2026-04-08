/**
 * Agent 执行流程图渲染组件
 * 支持三种格式：
 * - LangGraph 格式：使用 React Flow 渲染（交互式）
 * - Simple 格式：使用 React Flow 渲染（从 llm_slots 生成的简化拓扑）
 * - Mermaid 格式：使用 Mermaid 渲染（静态可视化）
 *
 * 支持两种布局：
 * - stacked: 节点详情在图下方（默认）
 * - side-by-side: 节点详情在图右侧
 */
'use client';

import React, { useMemo, useState, useCallback, useEffect } from 'react';
import ReactFlow, {
  Background,
  Node,
  Edge,
  NodeTypes,
  MarkerType,
  Handle,
  Position,
  type NodeProps,
} from 'reactflow';
import 'reactflow/dist/style.css';

// 注入样式确保边可见
const agentGraphStyles = `
  .agent-graph-viewer .react-flow__edge-path {
    stroke: #3b82f6 !important;
    stroke-width: 3 !important;
    stroke-opacity: 1 !important;
  }
  .dark .agent-graph-viewer .react-flow__edge-path {
    stroke: #60a5fa !important;
  }
  .agent-graph-viewer .react-flow__edge.selected .react-flow__edge-path {
    stroke: #2563eb !important;
    stroke-width: 3.5 !important;
  }
  .agent-graph-viewer .react-flow__edge-marker {
    fill: #3b82f6 !important;
  }
  .dark .agent-graph-viewer .react-flow__edge-marker {
    fill: #60a5fa !important;
  }
`;

// 注入样式
if (typeof document !== 'undefined') {
  const styleId = 'agent-graph-viewer-styles';
  if (!document.getElementById(styleId)) {
    const style = document.createElement('style');
    style.id = styleId;
    style.textContent = agentGraphStyles;
    document.head.appendChild(style);
  }
}
import { MermaidViewer } from './MermaidViewer';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { Badge } from '@/components/ui/badge';
import Link from 'next/link';
import type { AgentBindingResponse } from '@/lib/api/registry/types';
import { FileText, Cpu, Thermometer, Hash, Info, ArrowRight, ArrowLeft } from 'lucide-react';

interface AgentGraphViewerProps {
  graphDefinition: any;
  bindings?: AgentBindingResponse | null;
  agentId?: string;
  agentVersion?: string;
  className?: string;
  layout?: 'stacked' | 'side-by-side';
}

interface NodeConfig {
  node_id: string;
  llm_route?: string;
  prompt_id?: string;
  prompt_version?: string;
  llm_temperature?: number;
  llm_max_tokens?: number;
}

interface NodeMetadata {
  slot?: string;
  input_schema?: Record<string, any>;
  output_schema?: Record<string, any>;
  description?: string;
}

interface AgentGraphNodeData {
  label: string;
  slotName?: string;
  config?: NodeConfig;
  agentId?: string;
  agentVersion?: string;
  isSelected?: boolean;
  metadata?: NodeMetadata;
}

// 自定义节点组件
function AgentGraphNode({ data }: NodeProps<AgentGraphNodeData>) {
  return (
    <div className="relative">
      <Handle
        type="target"
        position={Position.Top}
        className="h-2 w-4 !bg-primary/70 !border-none"
      />
      <div
        className={`px-4 py-3 bg-card border-2 rounded-lg shadow-sm min-w-[160px] transition-all ${
          data.isSelected
            ? 'border-primary ring-2 ring-primary/20'
            : 'border-border hover:border-primary/50'
        }`}
      >
        <div className="font-medium text-sm text-foreground">{data.label}</div>
        {data.slotName && (
          <div className="mt-1 text-xs text-muted-foreground">
            Slot: <span className="font-mono">{data.slotName}</span>
          </div>
        )}
        {data.config?.llm_route && (
          <div className="mt-1">
            <Badge variant="outline" className="text-xs">
              {data.config.llm_route}
            </Badge>
          </div>
        )}
      </div>
      <Handle
        type="source"
        position={Position.Bottom}
        className="h-2 w-4 !bg-primary/70 !border-none"
      />
    </div>
  );
}

const nodeTypes: NodeTypes = {
  agent: AgentGraphNode,
};

// Schema 简化展示组件
function SchemaPreview({ schema, maxItems = 5 }: { schema?: Record<string, any>; maxItems?: number }) {
  if (!schema) return <span className="text-muted-foreground">-</span>;

  // 处理 JSON Schema 格式
  const properties = schema.properties || schema;
  const required = schema.required || [];

  if (typeof properties !== 'object') {
    return <span className="text-muted-foreground">-</span>;
  }

  const entries = Object.entries(properties).slice(0, maxItems);
  const hasMore = Object.keys(properties).length > maxItems;

  return (
    <div className="space-y-1">
      {entries.map(([key, value]: [string, any]) => {
        const type = value?.type || typeof value;
        const isRequired = required.includes(key);
        return (
          <div key={key} className="flex items-center gap-1 text-xs">
            <span className="font-mono text-foreground">{key}</span>
            <span className="text-muted-foreground">:</span>
            <span className="text-blue-600 dark:text-blue-400">{type}</span>
            {isRequired && <span className="text-red-500">*</span>}
          </div>
        );
      })}
      {hasMore && (
        <div className="text-xs text-muted-foreground">
          +{Object.keys(properties).length - maxItems} more...
        </div>
      )}
    </div>
  );
}

// 节点详情面板组件
function NodeDetailPanel({
  nodeId,
  config,
  agentId,
  agentVersion,
  slotName,
  metadata,
}: {
  nodeId: string;
  config?: NodeConfig;
  agentId?: string;
  agentVersion?: string;
  slotName?: string;
  metadata?: NodeMetadata;
}) {
  if (!nodeId) {
    return (
      <div className="flex flex-col items-center justify-center h-full text-muted-foreground text-sm p-4 min-h-[200px]">
        <Info className="w-8 h-8 mb-2 opacity-50" />
        <p>点击节点查看详情</p>
      </div>
    );
  }

  // 检查是否有输入/输出 schema（支持 JSON Schema 格式和普通对象格式）
  const hasInputSchema = (() => {
    if (!metadata?.input_schema) return false;
    const schema = metadata.input_schema;
    // 如果是 JSON Schema 格式，检查 properties
    if (schema.properties && Object.keys(schema.properties).length > 0) return true;
    // 如果是普通对象格式，检查是否有键（排除 properties、required 等 JSON Schema 元字段）
    if (typeof schema === 'object') {
      const keys = Object.keys(schema).filter(
        (key) => !['properties', 'required', 'type', 'title', 'description'].includes(key)
      );
      if (keys.length > 0) return true;
    }
    return false;
  })();

  const hasOutputSchema = (() => {
    if (!metadata?.output_schema) return false;
    const schema = metadata.output_schema;
    // 如果是 JSON Schema 格式，检查 properties
    if (schema.properties && Object.keys(schema.properties).length > 0) return true;
    // 如果是普通对象格式，检查是否有键（排除 properties、required 等 JSON Schema 元字段）
    if (typeof schema === 'object') {
      const keys = Object.keys(schema).filter(
        (key) => !['properties', 'required', 'type', 'title', 'description'].includes(key)
      );
      if (keys.length > 0) return true;
    }
    return false;
  })();

  return (
    <div className="p-4 space-y-4">
      <div>
        <h3 className="font-semibold text-sm mb-1">{nodeId}</h3>
        {slotName && <p className="text-xs text-muted-foreground">Slot: {slotName}</p>}
        {metadata?.description && (
          <p className="text-xs text-muted-foreground mt-1">{metadata.description}</p>
        )}
      </div>

      {/* 输入 Schema */}
      {hasInputSchema && (
        <div className="space-y-1">
          <div className="flex items-center gap-1 text-xs font-medium text-muted-foreground">
            <ArrowRight className="w-3 h-3" />
            输入
          </div>
          <div className="bg-muted/50 rounded p-2">
            <SchemaPreview schema={metadata?.input_schema} />
          </div>
        </div>
      )}

      {/* 输出 Schema */}
      {hasOutputSchema && (
        <div className="space-y-1">
          <div className="flex items-center gap-1 text-xs font-medium text-muted-foreground">
            <ArrowLeft className="w-3 h-3" />
            输出
          </div>
          <div className="bg-muted/50 rounded p-2">
            <SchemaPreview schema={metadata?.output_schema} />
          </div>
        </div>
      )}

      {/* LLM 配置 */}
      {config && (
        <div className="space-y-3 pt-2 border-t">
          {config.llm_route && (
            <div className="flex items-start gap-2">
              <Cpu className="w-4 h-4 text-muted-foreground mt-0.5" />
              <div>
                <p className="text-xs text-muted-foreground">LLM 路由</p>
                <Badge variant="outline" className="mt-0.5">
                  {config.llm_route}
                </Badge>
              </div>
            </div>
          )}

          {config.llm_temperature !== undefined && (
            <div className="flex items-start gap-2">
              <Thermometer className="w-4 h-4 text-muted-foreground mt-0.5" />
              <div>
                <p className="text-xs text-muted-foreground">Temperature</p>
                <p className="text-sm font-medium">{config.llm_temperature}</p>
              </div>
            </div>
          )}

          {config.llm_max_tokens && (
            <div className="flex items-start gap-2">
              <Hash className="w-4 h-4 text-muted-foreground mt-0.5" />
              <div>
                <p className="text-xs text-muted-foreground">Max Tokens</p>
                <p className="text-sm font-medium">{config.llm_max_tokens}</p>
              </div>
            </div>
          )}

          {config.prompt_id && agentId && (
            <div className="flex items-start gap-2">
              <FileText className="w-4 h-4 text-muted-foreground mt-0.5" />
              <div>
                <p className="text-xs text-muted-foreground">Prompt 模板</p>
                <Link
                  href={`/agents/${agentId}/prompts${agentVersion ? `?version=${encodeURIComponent(agentVersion)}` : ''}${slotName ? `&slot=${encodeURIComponent(slotName)}` : ''}`}
                  className="text-sm text-blue-600 dark:text-blue-400 hover:underline"
                >
                  {config.prompt_version || '查看详情'} →
                </Link>
              </div>
            </div>
          )}
        </div>
      )}

      {/* 无配置时的提示 */}
      {!config && !hasInputSchema && !hasOutputSchema && (
        <div className="text-xs text-muted-foreground space-y-1">
          <p>暂无配置信息</p>
          <p className="text-[11px] opacity-70">
            提示：节点的输入/输出 Schema 需要在 Agent 注册时通过 graph_definition.nodes[].metadata 提供
          </p>
        </div>
      )}
    </div>
  );
}

export function AgentGraphViewer({
  graphDefinition,
  bindings,
  agentId,
  agentVersion,
  className = '',
  layout = 'stacked',
}: AgentGraphViewerProps) {
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);
  const [isClient, setIsClient] = useState(false);

  useEffect(() => {
    setIsClient(true);
  }, []);

  // 构建节点配置映射
  const nodeConfigMap = useMemo(() => {
    if (!bindings?.node_configs) return new Map<string, NodeConfig>();
    const map = new Map<string, NodeConfig>();
    bindings.node_configs.forEach((config) => {
      map.set(config.node_id, config);
    });
    return map;
  }, [bindings]);

  // 节点元数据映射（包含 slot、input_schema、output_schema）
  const nodeMetadataMap = useMemo(() => {
    const map = new Map<string, NodeMetadata>();
    if (!graphDefinition?.nodes) return map;
    graphDefinition.nodes.forEach((node: any) => {
      const metadata: NodeMetadata = {
        slot: node.metadata?.slot || node.slot,
        input_schema: node.metadata?.input_schema || node.input_schema,
        output_schema: node.metadata?.output_schema || node.output_schema,
        description: node.metadata?.description || node.description,
      };
      map.set(node.id, metadata);
    });
    return map;
  }, [graphDefinition]);

  // 将 LangGraph/Simple 格式转换为 React Flow 格式
  const { nodes, edges } = useMemo(() => {
    const supportedFormats = ['langgraph', 'simple'];
    if (!graphDefinition) {
      return { nodes: [], edges: [] };
    }
    
    if (!supportedFormats.includes(graphDefinition.format)) {
      return { nodes: [], edges: [] };
    }

    const graphNodes = graphDefinition.nodes || [];
    let graphEdges = graphDefinition.edges || [];

    // 收集所有有效的节点 ID
    const validNodeIds = new Set(graphNodes.map((node: any) => node.id));

    // 规范化边的格式：支持 from/to 和 source/target 两种格式
    graphEdges = graphEdges
      .map((edge: any) => ({
        from: edge.from || edge.source,
        to: edge.to || edge.target,
        label: edge.label,
      }))
      .filter((edge: any) => edge.from && edge.to); // 过滤掉无效的边

    // 检查是否需要 start/end 节点
    let hasStartNode = graphEdges.some(
      (edge: any) => edge.from === '__start__' || edge.to === '__start__'
    );
    let hasEndNode = graphEdges.some(
      (edge: any) => edge.from === '__end__' || edge.to === '__end__'
    );

    // 如果没有边数据或所有边都被过滤掉，自动生成顺序连接的边
    if (graphEdges.length === 0 && graphNodes.length > 0) {
      hasStartNode = true;
      hasEndNode = true;

      // Start -> 第一个节点
      graphEdges.push({ from: '__start__', to: graphNodes[0].id });

      // 节点间顺序连接
      for (let i = 0; i < graphNodes.length - 1; i++) {
        graphEdges.push({ from: graphNodes[i].id, to: graphNodes[i + 1].id });
      }

      // 最后一个节点 -> End
      graphEdges.push({ from: graphNodes[graphNodes.length - 1].id, to: '__end__' });
    } else if (graphEdges.length > 0 && graphNodes.length > 0) {
      // 如果有边数据，检查是否需要补充 Start 和 End 连线
      // 找出所有有入边的节点和有出边的节点
      const nodesWithIncoming = new Set(graphEdges.map((e: any) => e.to));
      const nodesWithOutgoing = new Set(graphEdges.map((e: any) => e.from));

      // 找出没有入边的节点（可能是起始节点）
      const startNodes = graphNodes
        .map((n: any) => n.id)
        .filter((id: string) => !nodesWithIncoming.has(id) && id !== '__start__' && id !== '__end__');

      // 找出没有出边的节点（可能是结束节点）
      const endNodes = graphNodes
        .map((n: any) => n.id)
        .filter((id: string) => !nodesWithOutgoing.has(id) && id !== '__start__' && id !== '__end__');

      // 如果没有 Start 连线，添加 Start -> 第一个起始节点
      if (!hasStartNode && startNodes.length > 0) {
        hasStartNode = true;
        graphEdges.unshift({ from: '__start__', to: startNodes[0] });
      } else if (!hasStartNode && graphNodes.length > 0) {
        // 如果没有明确的起始节点，连接到第一个节点
        hasStartNode = true;
        graphEdges.unshift({ from: '__start__', to: graphNodes[0].id });
      }

      // 如果没有 End 连线，添加最后一个结束节点 -> End
      if (!hasEndNode && endNodes.length > 0) {
        hasEndNode = true;
        graphEdges.push({ from: endNodes[endNodes.length - 1], to: '__end__' });
      } else if (!hasEndNode && graphNodes.length > 0) {
        // 如果没有明确的结束节点，从最后一个节点连接
        hasEndNode = true;
        graphEdges.push({ from: graphNodes[graphNodes.length - 1].id, to: '__end__' });
      }
    }

    // 计算节点位置（垂直布局）
    const nodePositions = new Map<string, { x: number; y: number }>();
    const spacing = 120;

    if (hasStartNode) {
      nodePositions.set('__start__', { x: 100, y: 0 });
      validNodeIds.add('__start__');
    }

    graphNodes.forEach((node: any, index: number) => {
      nodePositions.set(node.id, { x: 100, y: (index + (hasStartNode ? 1 : 0)) * spacing });
    });

    if (hasEndNode) {
      nodePositions.set('__end__', {
        x: 100,
        y: (graphNodes.length + (hasStartNode ? 1 : 0)) * spacing,
      });
      validNodeIds.add('__end__');
    }

    // 构建 React Flow 节点
    const flowNodes: Node[] = [];

    if (hasStartNode) {
      flowNodes.push({
        id: '__start__',
        type: 'input',
        position: nodePositions.get('__start__')!,
        data: { label: 'Start' },
        style: {
          background: 'var(--card)',
          border: '2px solid var(--border)',
          color: 'var(--foreground)',
          borderRadius: '8px',
          padding: '8px 16px',
          fontSize: '12px',
        },
      });
    }

    graphNodes.forEach((node: any) => {
      const config = nodeConfigMap.get(node.id);
      const metadata = nodeMetadataMap.get(node.id);
      flowNodes.push({
        id: node.id,
        type: 'agent',
        position: nodePositions.get(node.id) || { x: 0, y: 0 },
        data: {
          label: node.id,
          config,
          slotName: metadata?.slot,
          agentId,
          agentVersion,
          isSelected: selectedNodeId === node.id,
          metadata,
        },
      });
    });

    if (hasEndNode) {
      flowNodes.push({
        id: '__end__',
        type: 'output',
        position: nodePositions.get('__end__')!,
        data: { label: 'End' },
        style: {
          background: 'var(--card)',
          border: '2px solid var(--border)',
          color: 'var(--foreground)',
          borderRadius: '8px',
          padding: '8px 16px',
          fontSize: '12px',
        },
      });
    }

    // 构建边
    const flowEdges: Edge[] = graphEdges
      .filter((edge: any) => {
        const fromValid = validNodeIds.has(edge.from);
        const toValid = validNodeIds.has(edge.to);
        if (!fromValid || !toValid) {
          console.warn(`Invalid edge: ${edge.from} -> ${edge.to}`, { fromValid, toValid, validNodeIds: Array.from(validNodeIds) });
        }
        return fromValid && toValid;
      })
      .map((edge: any, index: number) => ({
        id: `edge-${edge.from}-${edge.to}-${index}`,
        source: String(edge.from),
        target: String(edge.to),
        type: 'smoothstep' as const,
        animated: false,
        style: {
          stroke: '#3b82f6', // 使用明确的蓝色，在深色和浅色主题下都可见
          strokeWidth: 3,
          strokeOpacity: 1,
        },
        markerEnd: {
          type: MarkerType.ArrowClosed,
          width: 24,
          height: 24,
          color: '#3b82f6',
        },
        label: edge.label,
      }));
    
    // 调试：输出边的信息
    if (flowEdges.length > 0) {
      console.log('AgentGraphViewer: Generated edges', flowEdges.length, flowEdges);
    } else {
      console.warn('AgentGraphViewer: No edges generated', { graphEdges, validNodeIds: Array.from(validNodeIds) });
    }

    return { nodes: flowNodes, edges: flowEdges };
  }, [graphDefinition, nodeConfigMap, nodeMetadataMap, selectedNodeId, agentId, agentVersion]);

  const onNodeClick = useCallback((_event: React.MouseEvent, node: Node) => {
    // 不选择 start/end 节点
    if (node.id === '__start__' || node.id === '__end__') {
      return;
    }
    setSelectedNodeId((prev) => (prev === node.id ? null : node.id));
  }, []);

  const onPaneClick = useCallback(() => {
    setSelectedNodeId(null);
  }, []);

  // 无图定义
  if (!graphDefinition) {
    return (
      <div className={`text-muted-foreground text-sm ${className}`}>暂无执行流程图定义</div>
    );
  }

  // Mermaid 格式
  if (graphDefinition.format === 'mermaid' && typeof graphDefinition.content === 'string') {
    return (
      <div className={className}>
        <MermaidViewer content={graphDefinition.content} />
      </div>
    );
  }

  // LangGraph/Simple 格式
  if (graphDefinition.format === 'langgraph' || graphDefinition.format === 'simple') {
    const selectedMetadata = selectedNodeId ? nodeMetadataMap.get(selectedNodeId) : undefined;
    const selectedConfig = selectedNodeId ? nodeConfigMap.get(selectedNodeId) : undefined;
    const selectedSlot = selectedMetadata?.slot;

    if (!isClient) {
      const placeholderHeightClass = layout === 'stacked' ? 'h-[500px]' : 'h-[400px]';
      return (
        <div
          className={`flex items-center justify-center rounded-lg border bg-muted/20 text-sm text-muted-foreground ${placeholderHeightClass} ${className}`}
        >
          流程图渲染中...
        </div>
      );
    }

    // 左右布局
    if (layout === 'side-by-side') {
      return (
        <div className={`flex gap-4 ${className}`}>
          {/* 左侧：流程图 */}
          <div className="flex-1 min-w-0">
            <div
              style={{ width: '100%', height: '400px' }}
              className="border rounded-lg bg-muted/20 agent-graph-viewer"
            >
              <ReactFlow
                nodes={nodes}
                edges={edges}
                nodeTypes={nodeTypes}
                onNodeClick={onNodeClick}
                onPaneClick={onPaneClick}
                fitView
                fitViewOptions={{ padding: 0.3 }}
                proOptions={{ hideAttribution: true }}
                defaultEdgeOptions={{
                  type: 'smoothstep',
                  style: { 
                    stroke: '#3b82f6', 
                    strokeWidth: 3,
                    strokeOpacity: 1,
                  },
                  markerEnd: {
                    type: MarkerType.ArrowClosed,
                    width: 24,
                    height: 24,
                    color: '#3b82f6',
                  },
                }}
              >
                <Background gap={16} size={1} color="var(--border)" />
              </ReactFlow>
            </div>
          </div>

          {/* 右侧：节点详情 */}
          <div className="w-64 flex-shrink-0 border rounded-lg bg-card overflow-auto max-h-[400px]">
            <NodeDetailPanel
              nodeId={selectedNodeId || ''}
              config={selectedConfig}
              agentId={agentId}
              agentVersion={agentVersion}
              slotName={selectedSlot}
              metadata={selectedMetadata}
            />
          </div>
        </div>
      );
    }

    // 堆叠布局（默认）
    return (
      <div className={`space-y-4 ${className}`}>
        <div style={{ width: '100%', height: '500px' }} className="border rounded-lg bg-muted/20 agent-graph-viewer">
          <ReactFlow
            nodes={nodes}
            edges={edges}
            nodeTypes={nodeTypes}
            onNodeClick={onNodeClick}
            onPaneClick={onPaneClick}
            fitView
            fitViewOptions={{ padding: 0.3 }}
            proOptions={{ hideAttribution: true }}
            defaultEdgeOptions={{
              type: 'smoothstep',
              style: { 
                stroke: '#3b82f6', 
                strokeWidth: 3,
                strokeOpacity: 1,
              },
              markerEnd: {
                type: MarkerType.ArrowClosed,
                width: 24,
                height: 24,
                color: '#3b82f6',
              },
            }}
          >
            <Background gap={16} size={1} color="var(--border)" />
          </ReactFlow>
        </div>

        {selectedNodeId && (
          <div className="border rounded-lg bg-card">
            <NodeDetailPanel
              nodeId={selectedNodeId}
              config={selectedConfig}
              agentId={agentId}
              agentVersion={agentVersion}
              slotName={selectedSlot}
              metadata={selectedMetadata}
            />
          </div>
        )}
      </div>
    );
  }

  // 其他格式：显示 JSON
  return (
    <div className={className}>
      <p className="text-sm text-muted-foreground mb-2">图形定义（JSON 格式）:</p>
      <JsonViewer data={graphDefinition} />
    </div>
  );
}
