/**
 * Plan 拓扑图查看器（只读模式）
 * 用于 Plan 详情页展示执行流程拓扑图
 */
'use client';

import React, { useMemo, useState, useCallback } from 'react';
import { PlanEditorCanvas } from '@/app/(main)/plans/editor/(components)/PlanEditorCanvas';
import { planToLinearGraph } from '@/app/(main)/plans/editor/graph/transformer';
import type { PlanDefinition } from '@/lib/plan-definition/schema';
import { PlanNodeDetailPanel } from './PlanNodeDetailPanel';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';

interface PlanGraphViewerProps {
  planDefinition: PlanDefinition | null;
  className?: string;
  planId?: string; // 用于跳转到编辑器
}

export function PlanGraphViewer({ planDefinition, className = '', planId }: PlanGraphViewerProps) {
  const [selectedNodeId, setSelectedNodeId] = useState<string | null>(null);

  const planGraph = useMemo(() => {
    if (!planDefinition) return null;
    try {
      return planToLinearGraph(planDefinition);
    } catch (error) {
      console.error('PlanGraphViewer: Failed to generate graph', error);
      return null;
    }
  }, [planDefinition]);

  const handleNodeClick = useCallback((stepIndex: number | null) => {
    if (stepIndex === null) {
      // 点击空白处，清除选择
      setSelectedNodeId(null);
      return;
    }

    // 处理 Start/End 节点的特殊标记
    if (stepIndex === -1) {
      // Start 节点
      const startNode = planGraph?.nodes.find((n) => n.kind === 'start');
      setSelectedNodeId(startNode?.id || null);
      return;
    }
    if (stepIndex === -2) {
      // End 节点
      const endNode = planGraph?.nodes.find((n) => n.kind === 'end');
      setSelectedNodeId(endNode?.id || null);
      return;
    }

    // 找到对应的节点（Agent/Parallel/Approval）
    const node = planGraph?.nodes.find(
      (n) =>
        (n.kind === 'agent' || n.kind === 'parallel' || n.kind === 'approval') &&
        n.order === stepIndex
    );
    setSelectedNodeId(node?.id || null);
  }, [planGraph]);

  const selectedNode = useMemo(() => {
    if (!selectedNodeId || !planGraph) return undefined;
    return planGraph.nodes.find((n) => n.id === selectedNodeId);
  }, [selectedNodeId, planGraph]);

  if (!planDefinition || !planGraph) {
    return (
      <Card className={className}>
        <CardContent className="py-8">
          <p className="text-sm text-muted-foreground text-center">
            Plan DSL 无法解析，无法显示拓扑图
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <div className={`space-y-4 ${className}`}>
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-4">
        {/* 拓扑图画布 */}
        <div className="xl:col-span-2">
          <Card>
            <CardHeader>
              <CardTitle>执行流程拓扑图</CardTitle>
              <p className="text-sm text-muted-foreground mt-1">
                提示：点击节点可查看详细信息
              </p>
            </CardHeader>
            <CardContent className="p-0">
              <div style={{ width: '100%', height: '600px', position: 'relative' }}>
                <PlanEditorCanvas
                  graph={planGraph}
                  selectedStepIndex={
                    selectedNode
                      ? selectedNode.kind === 'start'
                        ? -1
                        : selectedNode.kind === 'end'
                          ? -2
                          : (selectedNode.kind === 'agent' || selectedNode.kind === 'parallel' || selectedNode.kind === 'approval')
                            ? selectedNode.order
                            : null
                      : null
                  }
                  onSelectStep={handleNodeClick}
                  readOnly={true}
                />
              </div>
            </CardContent>
          </Card>
        </div>

        {/* 节点详情面板 */}
        <div className="xl:col-span-1">
          {selectedNode ? (
            <PlanNodeDetailPanel node={selectedNode} planDefinition={planDefinition} planId={planId} />
          ) : (
            <Card>
              <CardContent className="py-8">
                <p className="text-sm text-muted-foreground text-center">
                  点击节点查看详细信息
                </p>
              </CardContent>
            </Card>
          )}
        </div>
      </div>
    </div>
  );
}

