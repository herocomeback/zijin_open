/**
 * 自定义节点组件 - React Flow 中的 Agent 节点样式
 */
import React from 'react';
import type { NodeProps } from 'reactflow';
import { Handle, Position } from 'reactflow';

const TIMEOUT_ACTION_LABELS: Record<string, string> = {
  auto_approve: '自动通过',
  reject: '自动拒绝',
  escalate: '升级通知',
};

export interface CustomNodeData {
  label: string;
  type?: string;
  description?: string;
  errorMessages?: string[];
  onDelete?: () => void;
  kind?: 'agent' | 'parallel' | 'approval';
  subSteps?: any[];
  ioStats?: {
    inputs: number;
    outputs: number;
  };
  approvalMeta?: {
    reviewers?: string[];
    timeout_hours?: number;
    timeout_action?: string;
  };
}

type CustomNodeProps = NodeProps<CustomNodeData>;

export const CustomNode: React.FC<CustomNodeProps> = ({ data, selected }) => {
  const hasError = Boolean(data.errorMessages && data.errorMessages.length);

  const baseBackground =
    data.kind === 'parallel'
      ? 'bg-purple-50 dark:bg-purple-950/40 dark:border-purple-800/50'
      : data.kind === 'approval'
        ? 'bg-amber-50 dark:bg-amber-950/40 dark:border-amber-800/50'
        : 'bg-card dark:bg-card';
  let borderClass = 'border-border dark:border-border';
  if (data.kind === 'parallel') {
    borderClass = 'border-dashed border-purple-400 dark:border-purple-500';
  } else if (data.kind === 'approval') {
    borderClass = 'border-amber-300 dark:border-amber-500';
  }
  if (hasError) {
    borderClass = 'border-red-500 dark:border-red-500';
  } else if (selected) {
    borderClass = 'border-primary dark:border-primary';
  }
  const containerClass = `${borderClass} ${baseBackground} ${selected && !hasError ? 'shadow-lg dark:shadow-lg' : ''}`;

  const handleDeleteClick = (event: React.MouseEvent<HTMLButtonElement>) => {
    event.preventDefault();
    event.stopPropagation();
    data.onDelete?.();
  };

  if (data.kind === 'parallel') {
    return (
      <div className={`px-4 py-3 border-2 rounded-lg transition-all ${containerClass} min-w-[200px] hover:shadow-md cursor-pointer`}>
        <Handle type="target" position={Position.Top} />
        <div className="flex flex-col gap-2">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-purple-700 dark:text-purple-300 uppercase tracking-wider">Parallel Group</span>
            {data.onDelete && (
              <button
                type="button"
                onClick={handleDeleteClick}
                className="text-xs text-purple-400 dark:text-purple-500 hover:text-destructive px-1 transition-colors"
              >
                ×
              </button>
            )}
          </div>
          
          {/* Render sub-steps preview */}
          <div className="flex flex-col gap-1 bg-card/50 dark:bg-muted/50 rounded p-1">
            {data.subSteps?.map((step: any, idx: number) => (
              <div key={idx} className="text-xs border border-purple-200 dark:border-purple-800 bg-card px-2 py-1 rounded text-foreground flex justify-between">
                <span>{step.agent}</span>
                <span className="text-[10px] text-muted-foreground font-mono">{step.id}</span>
              </div>
            ))}
          </div>
        </div>
        <Handle type="source" position={Position.Bottom} />
      </div>
    );
  }

  if (data.kind === 'approval') {
    const reviewers =
      data.approvalMeta?.reviewers && data.approvalMeta.reviewers.length > 0
        ? data.approvalMeta.reviewers.join(', ')
        : '未指定';
    const timeoutHint = data.approvalMeta?.timeout_hours
      ? `${data.approvalMeta.timeout_hours}h · ${
          TIMEOUT_ACTION_LABELS[data.approvalMeta.timeout_action ?? ''] ?? '超时通知'
        }`
      : null;
    return (
      <div className={`px-4 py-3 border-2 rounded-lg transition-all ${containerClass} min-w-[220px] hover:shadow-md cursor-pointer`}>
        <Handle type="target" position={Position.Top} />
        <div className="flex items-center justify-between mb-1">
          <span className="text-xs font-bold text-amber-700 dark:text-amber-300 uppercase tracking-wider">
            Manual Review
          </span>
          {data.onDelete && (
            <button
              type="button"
              onClick={handleDeleteClick}
              className="text-xs text-amber-500 dark:text-amber-400 hover:text-destructive px-1 transition-colors"
            >
              ×
            </button>
          )}
        </div>
        <p className="font-semibold text-sm text-foreground">{data.label}</p>
        {data.description && (
          <p className="text-xs text-muted-foreground mt-1 line-clamp-3">{data.description}</p>
        )}
        <div className="mt-2 text-[11px] text-muted-foreground space-y-1">
          <div>审核人：{reviewers}</div>
          {timeoutHint && <div>超时：{timeoutHint}</div>}
        </div>
        <Handle type="source" position={Position.Bottom} />
      </div>
    );
  }

  return (
    <div className={`px-4 py-3 border-2 rounded-lg transition-all ${containerClass} hover:shadow-md cursor-pointer`}>
      <Handle type="target" position={Position.Top} />
      <div className="flex items-start justify-between gap-2">
        <div className="text-left flex-1">
          <p className="font-semibold text-sm text-foreground">{data.label}</p>
          {data.type && <p className="text-xs text-muted-foreground font-mono">{data.type}</p>}
          {data.description && (
            <p className="text-xs text-muted-foreground mt-1 line-clamp-2">{data.description}</p>
          )}
        </div>
        {data.onDelete && (
          <button
            type="button"
            onClick={handleDeleteClick}
            className="text-xs text-muted-foreground hover:text-destructive px-2 transition-colors"
            aria-label="删除节点"
          >
            ×
          </button>
        )}
      </div>

      {hasError && (
        <div className="mt-2 rounded bg-red-50 dark:bg-red-950/30 text-red-700 dark:text-red-300 text-xs px-2 py-1">
          ⚠️ {data.errorMessages?.[0]}
        </div>
      )}
      {data.ioStats && (
        <div className="mt-2 flex gap-2 text-[10px] text-muted-foreground">
          <span className="inline-flex items-center gap-1 rounded-full bg-muted px-2 py-0.5">
            <span className="font-semibold">IN</span>
            {data.ioStats.inputs}
          </span>
          <span className="inline-flex items-center gap-1 rounded-full bg-muted px-2 py-0.5">
            <span className="font-semibold">OUT</span>
            {data.ioStats.outputs}
          </span>
        </div>
      )}
      <Handle type="source" position={Position.Bottom} />
    </div>
  );
};
