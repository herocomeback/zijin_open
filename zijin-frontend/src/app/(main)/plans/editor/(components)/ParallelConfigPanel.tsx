import React from 'react';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';

type ParallelConfigDraft = {
  id: string;
  on_error: 'fail_fast' | 'continue' | 'collect';
  branches: Array<{ id: string; agent: string }>;
};

interface ParallelConfigPanelProps {
  config: ParallelConfigDraft;
  onChange: (draft: ParallelConfigDraft) => void;
  onRemove?: () => void;
}

export const ParallelConfigPanel: React.FC<ParallelConfigPanelProps> = ({ config, onChange, onRemove }) => {
  const handleChange = (field: keyof ParallelConfigDraft, value: any) => {
    onChange({ ...config, [field]: value });
  };

  return (
    <div className="w-96 bg-slate-50 border-l border-slate-200 flex flex-col h-full">
      <div className="p-4 border-b border-slate-200 bg-card flex items-start justify-between gap-2">
        <div>
          <h3 className="font-semibold text-slate-900">并行组配置</h3>
          <p className="text-xs text-muted-foreground mt-1 font-mono">{config.id}</p>
        </div>
        {onRemove && (
          <button
            type="button"
            onClick={onRemove}
            className="text-xs text-red-500 hover:text-red-700"
          >
            删除
          </button>
        )}
      </div>
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        <div>
          <Label className="text-xs text-muted-foreground">并行组 ID</Label>
          <Input
            value={config.id}
            onChange={(e) => handleChange('id', e.target.value)}
            placeholder="parallel_group_1"
            className="mt-1"
          />
          <p className="text-[10px] text-gray-400 mt-1">
            自定义 ID 方便引用 `$.steps.parallel_id.outputs.*`。
          </p>
        </div>
        <div>
          <Label className="text-xs text-muted-foreground">错误策略</Label>
          <Select
            value={config.on_error}
            onValueChange={(value) =>
              handleChange('on_error', value as ParallelConfigDraft['on_error'])
            }
          >
            <SelectTrigger className="mt-1">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              <SelectItem value="fail_fast">fail_fast（任一失败即终止）</SelectItem>
              <SelectItem value="continue">continue（失败分支跳过）</SelectItem>
              <SelectItem value="collect">collect（全部执行，汇总错误）</SelectItem>
            </SelectContent>
          </Select>
        </div>
        <div className="space-y-2">
          <Label className="text-xs text-muted-foreground">分支概览</Label>
          {config.branches.length === 0 ? (
            <p className="text-[11px] text-gray-400">暂无分支（DSL 中 parallel 数组为空）。</p>
          ) : (
            <div className="space-y-1 rounded border border-dashed border-slate-200 bg-card p-2">
              {config.branches.map((branch) => (
                <div
                  key={branch.id}
                  className="text-xs flex justify-between gap-2 bg-slate-50 rounded px-2 py-1 font-mono text-slate-700"
                >
                  <span>{branch.agent}</span>
                  <span className="text-muted-foreground">{branch.id}</span>
                </div>
              ))}
            </div>
          )}
          <p className="text-[10px] text-gray-400">
            并行分支内容请在 DSL Tab 手动编辑（后续将提供更友好的 UI）。
          </p>
        </div>
      </div>
    </div>
  );
};
