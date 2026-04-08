'use client';

import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import ReactFlow, {
  Background,
  Controls,
  Edge,
  EdgeChange,
  MarkerType,
  Node,
  NodeChange,
  type NodeTypes,
  applyEdgeChanges,
  applyNodeChanges,
  useEdgesState,
  useNodesState,
} from 'reactflow';
import 'reactflow/dist/style.css';

import { CustomNode } from './CustomNode';
import type { PlanLinearGraph } from '../graph/transformer';

// 自定义 Start/End 节点样式
const startEndNodeStyles = `
  .plan-editor-flow .react-flow__node-input,
  .plan-editor-flow .react-flow__node-output {
    background: var(--card) !important;
    border: 2px solid var(--border) !important;
    border-radius: 8px !important;
    color: var(--foreground) !important;
    padding: 12px 16px !important;
    font-weight: 500 !important;
    min-width: 120px !important;
  }
  
  .plan-editor-flow .react-flow__node-input .react-flow__handle,
  .plan-editor-flow .react-flow__node-output .react-flow__handle {
    background: var(--primary) !important;
    border: 2px solid var(--primary) !important;
    width: 10px !important;
    height: 10px !important;
  }
  
  .plan-editor-flow .react-flow__node-input.selected,
  .plan-editor-flow .react-flow__node-output.selected {
    border-color: var(--primary) !important;
    box-shadow: 0 0 0 2px var(--primary) !important;
  }
  
  /* 暗色模式下的特殊处理 */
  .dark .plan-editor-flow .react-flow__node-input,
  .dark .plan-editor-flow .react-flow__node-output {
    background: var(--card) !important;
    border-color: var(--border) !important;
    color: var(--foreground) !important;
  }
  
  .dark .plan-editor-flow .react-flow__node-input .react-flow__handle,
  .dark .plan-editor-flow .react-flow__node-output .react-flow__handle {
    background: var(--primary) !important;
    border-color: var(--primary) !important;
  }
`;

// 注入样式
if (typeof document !== 'undefined') {
  const styleId = 'plan-editor-start-end-node-styles';
  if (!document.getElementById(styleId)) {
    const style = document.createElement('style');
    style.id = styleId;
    style.textContent = startEndNodeStyles;
    document.head.appendChild(style);
  }
}

const nodeTypes: NodeTypes = {
  custom: CustomNode,
};

const VERTICAL_GAP = 150;

interface InsertNodePayload {
  kind: 'agent' | 'approval';
  agentId?: string;
  label?: string;
  order: number;
}

interface PlanEditorCanvasProps {
  graph: PlanLinearGraph | null;
  selectedStepIndex: number | null;
  onSelectStep: (index: number | null) => void;
  onReorderSteps?: (orderedNodeIds: string[]) => void;
  onInsertNode?: (payload: InsertNodePayload) => void;
  nodeErrors?: Record<string, string[]>;
  onRequestDelete?: (stepId: string) => void;
  isDraggingAgent?: boolean;
  onDragEnd?: () => void;
  readOnly?: boolean; // 新增：只读模式
}

function buildFlowElements(
  graph: PlanLinearGraph | null,
  selectedStepIndex: number | null,
  nodeErrors?: Record<string, string[]>,
  onRequestDelete?: (stepId: string) => void,
  readOnly: boolean = false,
) {
  if (!graph) {
    return { nodes: [] as Node[], edges: [] as Edge[] };
  }

  const linearCount = graph.nodes.filter(
    (node) => node.kind === 'agent' || node.kind === 'approval',
  ).length;

  const nodes: Node[] = graph.nodes.map((node) => {
    if (node.kind === 'start') {
      return {
        id: node.id,
        type: 'input',
        data: { 
          label: node.label,
          nodeKind: 'start', // Add nodeKind for readOnly mode click handling
        },
        position: { x: 0, y: 0 },
        selectable: false,
        className: 'plan-start-node', // 添加自定义类名用于样式覆盖
        style: {
          background: 'var(--card)',
          border: '2px solid var(--border)',
          borderRadius: '8px',
          color: 'var(--foreground)',
        },
      };
    }

    if (node.kind === 'end') {
      return {
        id: node.id,
        type: 'output',
        data: { 
          label: node.label,
          nodeKind: 'end', // Add nodeKind for readOnly mode click handling
        },
        position: { x: 0, y: (linearCount + 1) * VERTICAL_GAP },
        selectable: false,
        className: 'plan-end-node', // 添加自定义类名用于样式覆盖
        style: {
          background: 'var(--card)',
          border: '2px solid var(--border)',
          borderRadius: '8px',
          color: 'var(--foreground)',
        },
      };
    }

    const displayType =
      node.kind === 'agent'
        ? node.agentId
        : node.kind === 'parallel'
          ? 'parallel'
          : 'approval';

    return {
      id: node.id,
      type: 'custom',
      data: {
        label: node.label,
        type: displayType,
        description:
          node.kind === 'agent'
            ? node.step?.params?.description
            : node.kind === 'approval'
              ? node.step?.description
              : undefined,
        stepIndex: node.order,
        errorMessages: nodeErrors?.[node.id],
        onDelete: readOnly ? undefined : onRequestDelete ? () => onRequestDelete(node.id) : undefined,
        kind: node.kind,
        subSteps: node.kind === 'parallel' ? node.subSteps : undefined,
        ioStats:
          node.kind === 'agent'
            ? { inputs: node.inputsCount, outputs: node.outputsCount }
            : undefined,
        approvalMeta:
          node.kind === 'approval'
            ? {
                reviewers: node.reviewers,
                timeout_hours: node.timeout_hours,
                timeout_action: node.timeout_action,
              }
            : undefined,
      },
      position: { x: 0, y: (node.order + 1) * VERTICAL_GAP },
      selectable: true,
      selected: node.order === selectedStepIndex,
    };
  });

  const structuralEdges: Edge[] = graph.edges.map((edge) => ({
    id: edge.id,
    source: edge.source,
    target: edge.target,
  }));

  const ioEdges: Edge[] = (graph.ioEdges ?? []).map((edge) => ({
    id: edge.id,
    source: edge.source,
    target: edge.target,
    type: 'smoothstep',
    animated: true,
    label: edge.displayLabel,
    data: { isIoEdge: true, inputKey: edge.inputKey },
    markerEnd: {
      type: MarkerType.ArrowClosed,
      color: '#6366f1',
    },
    style: {
      stroke: '#6366f1',
      strokeDasharray: '6 3',
      strokeWidth: 1.5,
    },
    labelStyle: {
      fill: '#312e81',
      fontSize: 10,
    },
    labelBgPadding: [6, 2],
    labelBgBorderRadius: 4,
    labelBgStyle: {
      fill: '#eef2ff',
      stroke: '#c7d2fe',
      fillOpacity: 0.95,
    },
    className: 'dark:[&_path]:stroke-blue-400 dark:[&_text]:fill-blue-300 dark:[&_rect]:fill-blue-950/30 dark:[&_rect]:stroke-blue-800',
  }));

  return { nodes, edges: [...structuralEdges, ...ioEdges] };
}

export const PlanEditorCanvas: React.FC<PlanEditorCanvasProps> = ({
  graph,
  selectedStepIndex,
  onSelectStep,
  onReorderSteps,
  onInsertNode,
  nodeErrors,
  onRequestDelete,
  isDraggingAgent = false,
  onDragEnd,
  readOnly = false,
}) => {
  const canvasRef = useRef<HTMLDivElement>(null);

  const flowElements = useMemo(
    () => buildFlowElements(graph, selectedStepIndex, nodeErrors, onRequestDelete, readOnly),
    [graph, selectedStepIndex, nodeErrors, onRequestDelete, readOnly],
  );

  const [nodes, setNodes] = useNodesState(flowElements.nodes);
  const [edges, setEdges] = useEdgesState(flowElements.edges);

  useEffect(() => {
    setNodes(flowElements.nodes);
    setEdges(flowElements.edges);
  }, [flowElements.nodes, flowElements.edges, setNodes, setEdges]);

  const handleNodeClick = useCallback(
    (_: React.MouseEvent, node: Node) => {
      // 处理 Start/End 节点点击（只读模式下）
      if (readOnly && (node.data?.nodeKind === 'start' || node.data?.nodeKind === 'end')) {
        // 通过特殊标记让外部组件知道点击了 Start/End 节点
        // 使用 stepIndex = -1 表示 Start，-2 表示 End
        const specialIndex = node.data?.nodeKind === 'start' ? -1 : -2;
        onSelectStep(specialIndex);
        return;
      }

      if (typeof node.data?.stepIndex === 'number') {
        onSelectStep(node.data.stepIndex);
      } else {
        onSelectStep(null);
      }
    },
    [onSelectStep, readOnly],
  );

  const handleNodesChange = useCallback(
    (changes: NodeChange[]) => {
      setNodes((prevNodes) => {
        const nextNodes = applyNodeChanges(changes, prevNodes);

        // 只读模式下禁用拖拽重排序
        if (readOnly) {
          return nextNodes;
        }

        const finishedDrag = changes.some(
          (change) => change.type === 'position' && change.dragging === false,
        );
        if (finishedDrag && onReorderSteps) {
          const orderedIds = nextNodes
            .filter((node) => typeof node.data?.stepIndex === 'number')
            .sort((a, b) => a.position.y - b.position.y)
            .map((node) => node.id);
          if (orderedIds.length > 0) {
            onReorderSteps(orderedIds);
          }
        }

        return nextNodes;
      });
    },
    [setNodes, onReorderSteps, readOnly],
  );

  const handleEdgesChange = useCallback(
    (changes: EdgeChange[]) => {
      setEdges((prevEdges) => applyEdgeChanges(changes, prevEdges));
    },
    [setEdges],
  );

  const [isInternalDragOver, setIsInternalDragOver] = useState(false);

  // 只读模式下禁用拖拽
  const handleDragOver = useCallback(
    (event: React.DragEvent<HTMLDivElement>) => {
      if (readOnly) return;
      event.preventDefault();
      event.dataTransfer.dropEffect = 'copy';
      if (!isInternalDragOver) {
        setIsInternalDragOver(true);
      }
    },
    [readOnly, isInternalDragOver],
  );

  const handleDragLeave = useCallback(() => {
    setIsInternalDragOver(false);
  }, []);

  const handleDrop = useCallback(
    (event: React.DragEvent<HTMLDivElement>) => {
      if (readOnly) return;
      event.preventDefault();
      if (!graph || !onInsertNode) return;

      const raw = event.dataTransfer?.getData('application/plan-agent');
      if (!raw) return;

      let payload: { id: string; name?: string; kind?: string } | null = null;
      try {
        payload = JSON.parse(raw);
      } catch {
        payload = null;
      }
      if (!payload) return;

      const linearNodes = graph.nodes.filter(
        (node) => node.kind === 'agent' || node.kind === 'approval',
      );
      const linearCount = linearNodes.length;
      const bounds = canvasRef.current?.getBoundingClientRect();
      const offsetY = event.clientY - (bounds?.top ?? 0);
      const approximateIndex = Math.max(
        0,
        Math.min(linearCount, Math.floor(offsetY / VERTICAL_GAP)),
      );

      const derivedKind = (payload.kind as 'agent' | 'approval') ?? 'agent';
      onInsertNode({
        kind: derivedKind,
        agentId: payload.id,
        label: payload.name,
        order: approximateIndex,
      });
      setIsInternalDragOver(false);
      onDragEnd?.();
    },
    [graph, onInsertNode, onDragEnd, readOnly],
  );

  if (!graph) {
    return (
      <div className="flex-1 bg-card border border-border rounded-lg flex items-center justify-center text-sm text-red-500">
        Plan DSL 无法解析，请先修复右侧 DSL 文本。
      </div>
    );
  }

  const showDropIndicator = !readOnly && (isDraggingAgent || isInternalDragOver);

  return (
    <div
      ref={canvasRef}
      className="relative w-full h-full bg-card border border-border rounded-lg overflow-hidden"
      style={{ width: '100%', height: '100%' }}
      data-testid="plan-canvas"
      onDrop={handleDrop}
      onDragOver={handleDragOver}
      onDragLeave={handleDragLeave}
    >
      <ReactFlow
        nodes={nodes}
        edges={edges}
        fitView
        fitViewOptions={{ padding: 0.2, duration: 300 }}
        nodeTypes={nodeTypes}
        onNodeClick={handleNodeClick}
        onNodesChange={handleNodesChange}
        onEdgesChange={handleEdgesChange}
        nodesDraggable={!readOnly}
        nodesConnectable={false}
        elementsSelectable={!readOnly}
        className="dark:bg-background plan-editor-flow"
        minZoom={0.1}
        maxZoom={2}
      >
        <Background 
          gap={16} 
          size={1} 
          className="dark:opacity-20"
          color="currentColor"
        />
        <Controls 
          className="dark:[&_button]:bg-card dark:[&_button]:text-foreground dark:[&_button]:border-border"
        />
      </ReactFlow>
      {showDropIndicator && (
        <div className="pointer-events-none absolute inset-0 border-4 border-dashed border-primary bg-primary/10 flex items-center justify-center">
          <div className="bg-card border border-border px-4 py-2 rounded-lg text-foreground text-sm font-semibold shadow">
            释放以添加节点
          </div>
        </div>
      )}
    </div>
  );
};
