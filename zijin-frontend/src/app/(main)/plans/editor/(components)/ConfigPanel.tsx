import React from 'react';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import { Button } from '@/components/ui/Button';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';

export interface StepConfigDraft {
  id: string;
  agent?: string;
  type: 'agent' | 'approval';
  paramsText: string;
  timeout_sec?: number | '';
  on_error?: 'fail' | 'skip' | 'continue';
  llm_policy?: string;
  inputs?: Record<string, string>;
  outputs?: Record<string, string>;
  title?: string;
  description?: string;
  reviewers?: string[];
  timeout_hours?: number | '';
  timeout_action?: 'auto_approve' | 'reject' | 'escalate';
}

interface ConfigPanelProps {
  selectedStep: StepConfigDraft | null;
  onChange: (config: StepConfigDraft) => void;
  onRemove?: () => void;
  errors?: string[];
  dependencyErrors?: string[];
  modelOptions: string[];
  outputHints?: { label: string; path: string }[];
}

const KeyValueList: React.FC<{
  title: string;
  items: Record<string, string>;
  onChange: (newItems: Record<string, string>) => void;
  keyPlaceholder?: string;
  valuePlaceholder?: string;
}> = ({ title, items, onChange, keyPlaceholder, valuePlaceholder }) => {
  const entries = Object.entries(items);

  const handleAdd = () => {
    onChange({ ...items, '': '' });
  };

  const handleRemove = (keyToRemove: string, index: number) => {
    // Rely on index for stability if keys are duplicate (though Object keys unique)
    // But for editing experience, we reconstruct
    const newItems: Record<string, string> = {};
    entries.forEach(([k, v], i) => {
      if (i !== index) newItems[k] = v;
    });
    onChange(newItems);
  };

  const handleChange = (index: number, newKey: string, newValue: string) => {
    const newItems: Record<string, string> = {};
    entries.forEach(([k, v], i) => {
      if (i === index) {
        newItems[newKey] = newValue;
      } else {
        newItems[k] = v;
      }
    });
    onChange(newItems);
  };

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <Label className="text-xs text-muted-foreground">{title}</Label>
        <Button variant="ghost" size="sm" className="h-6 w-6 p-0" onClick={handleAdd}>
          <span className="text-lg leading-none">+</span>
        </Button>
      </div>
      {entries.length === 0 && (
        <p className="text-[10px] text-muted-foreground italic">暂无配置</p>
      )}
      <div className="space-y-2">
        {entries.map(([key, value], index) => (
          <div key={index} className="flex gap-2 items-start">
            <Input
              className="h-7 text-xs flex-1 font-mono"
              placeholder={keyPlaceholder}
              value={key}
              onChange={(e) => handleChange(index, e.target.value, value)}
            />
            <Input
              className="h-7 text-xs flex-[2] font-mono"
              placeholder={valuePlaceholder}
              value={value}
              onChange={(e) => handleChange(index, key, e.target.value)}
            />
            <Button
              variant="ghost"
              size="sm"
              className="h-7 w-7 p-0 text-muted-foreground hover:text-red-500"
              onClick={() => handleRemove(key, index)}
            >
              <span className="text-xs">x</span>
            </Button>
          </div>
        ))}
      </div>
    </div>
  );
};

export const ConfigPanel: React.FC<ConfigPanelProps> = ({
  selectedStep,
  onChange,
  onRemove,
  errors,
  dependencyErrors,
  modelOptions,
  outputHints,
}) => {
  if (!selectedStep) {
    return (
      <div className="w-96 bg-muted/50 dark:bg-background border-l border-border p-4 text-sm text-foreground">
        选择画布中的步骤或从左侧添加神祇，即可在此处配置 Agent 参数、IO 映射及 LLM 策略。
      </div>
    );
  }

  const handleFieldChange = (field: keyof StepConfigDraft, value: any) => {
    onChange({
      ...selectedStep,
      [field]: value,
    });
  };
  const reviewersValue = (selectedStep.reviewers ?? []).join('\n');

  return (
    <div className="w-96 bg-muted/50 dark:bg-background border-l border-border flex flex-col h-full" data-testid="config-panel">
      <div className="p-4 border-b border-border bg-card dark:bg-background">
        <h3 className="font-semibold text-foreground">步骤配置</h3>
        <p className="text-xs text-muted-foreground mt-1 font-mono">{selectedStep.id}</p>
      </div>

      {errors && errors.length > 0 && (
        <div className="m-4 mb-0 rounded-md border border-red-200 dark:border-red-800 bg-red-50 dark:bg-red-950/30 p-3">
          <p className="text-xs uppercase tracking-wide font-semibold text-red-700 dark:text-red-300">校验错误</p>
          <ul className="mt-2 text-xs text-red-700 dark:text-red-300 space-y-1 list-disc pl-4">
            {errors.map((error, index) => (
              <li key={`${error}-${index}`}>{error}</li>
            ))}
          </ul>
        </div>
      )}
      {dependencyErrors && dependencyErrors.length > 0 && (
        <div className="m-4 mt-3 mb-0 rounded-md border border-amber-200 dark:border-amber-800 bg-amber-50 dark:bg-amber-950/30 p-3">
          <p className="text-xs uppercase tracking-wide font-semibold text-amber-700 dark:text-amber-300">依赖校验</p>
          <ul className="mt-2 text-xs text-amber-700 dark:text-amber-300 space-y-1 list-disc pl-4">
            {dependencyErrors.map((error, index) => (
              <li key={`${error}-${index}`}>{error}</li>
            ))}
          </ul>
        </div>
      )}

      <Tabs defaultValue="basic" className="flex-1 flex flex-col overflow-hidden">
        <div className="px-4 pt-2">
          <TabsList className="w-full grid grid-cols-3">
            <TabsTrigger value="basic">基础</TabsTrigger>
            <TabsTrigger value="io">IO 映射</TabsTrigger>
            <TabsTrigger value="params">Params</TabsTrigger>
          </TabsList>
        </div>

        <div className="flex-1 overflow-y-auto p-4">
          <TabsContent value="basic" className="space-y-4 m-0">
            <div>
              <Label className="text-xs text-muted-foreground">节点类型</Label>
              <Select
                value={selectedStep.type}
                onValueChange={(value) =>
                  handleFieldChange('type', value as StepConfigDraft['type'])
                }
              >
                <SelectTrigger className="mt-1">
                  <SelectValue />
                </SelectTrigger>
                <SelectContent>
                  <SelectItem value="agent">自动节点（调用 Agent）</SelectItem>
                  <SelectItem value="approval">人工审核节点</SelectItem>
                </SelectContent>
              </Select>
            </div>
            <div>
              <Label className="text-xs text-muted-foreground">步骤 ID</Label>
              <Input
                value={selectedStep.id}
                onChange={(e) => handleFieldChange('id', e.target.value)}
                placeholder="例如 draft_outline"
                className="mt-1"
              />
            </div>
            {selectedStep.type === 'agent' ? (
              <>
                <div>
                  <Label className="text-xs text-muted-foreground">Agent 引用</Label>
                  <Input
                    value={selectedStep.agent || ''}
                    onChange={(e) => handleFieldChange('agent', e.target.value)}
                    placeholder="module_agent:1.0.0"
                    className="font-mono text-sm mt-1"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <Label className="text-xs text-muted-foreground">超时（秒）</Label>
                    <Input
                      type="number"
                      min={0}
                      className="mt-1"
                      value={selectedStep.timeout_sec ?? ''}
                      onChange={(e) =>
                        handleFieldChange(
                          'timeout_sec',
                          e.target.value === '' ? '' : Number(e.target.value),
                        )
                      }
                    />
                  </div>
                  <div>
                    <Label className="text-xs text-muted-foreground">错误策略</Label>
                    <Select
                      value={selectedStep.on_error ?? 'fail'}
                      onValueChange={(value) =>
                        handleFieldChange('on_error', value as StepConfigDraft['on_error'])
                      }
                    >
                      <SelectTrigger className="mt-1">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="fail">fail（默认）</SelectItem>
                        <SelectItem value="skip">skip</SelectItem>
                        <SelectItem value="continue">continue</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>

                <div className="pt-2 border-t border-dashed border-gray-200 dark:border-gray-700">
                  <Label className="text-xs text-muted-foreground">LLM 策略 (Plan Override)</Label>
                  <Select
                    value={selectedStep.llm_policy || 'default'}
                    onValueChange={(value) =>
                      handleFieldChange('llm_policy', value === 'default' ? undefined : value)
                    }
                  >
                    <SelectTrigger className="mt-1">
                      <SelectValue placeholder="默认 (跟随 Plan)" />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="default">默认 (跟随 Plan)</SelectItem>
                      {modelOptions.map((alias) => (
                        <SelectItem key={alias} value={alias}>
                          {alias}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <p className="text-[10px] text-muted-foreground mt-1">
                    指定该步骤调用 Gateway 时使用的模型策略。
                  </p>
                </div>
              </>
            ) : (
              <>
                <div>
                  <Label className="text-xs text-muted-foreground">审核标题</Label>
                  <Input
                    value={selectedStep.title || ''}
                    onChange={(e) => handleFieldChange('title', e.target.value)}
                    placeholder="例如：主编复核"
                    className="mt-1"
                  />
                </div>
                <div>
                  <Label className="text-xs text-muted-foreground">审核说明</Label>
                  <Textarea
                    value={selectedStep.description || ''}
                    onChange={(e) => handleFieldChange('description', e.target.value)}
                    rows={3}
                    className="mt-1 text-sm"
                  />
                </div>
                <div>
                  <Label className="text-xs text-muted-foreground">审核人（每行一个邮箱/用户名）</Label>
                  <Textarea
                    value={reviewersValue}
                    onChange={(e) =>
                      handleFieldChange(
                        'reviewers',
                        e.target.value
                          .split('\n')
                          .map((item) => item.trim())
                          .filter(Boolean),
                      )
                    }
                    rows={3}
                    className="mt-1 text-sm"
                    placeholder="editor@example.com"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <Label className="text-xs text-muted-foreground">超时（小时）</Label>
                    <Input
                      type="number"
                      min={0}
                      className="mt-1"
                      value={selectedStep.timeout_hours ?? ''}
                      onChange={(e) =>
                        handleFieldChange(
                          'timeout_hours',
                          e.target.value === '' ? '' : Number(e.target.value),
                        )
                      }
                    />
                  </div>
                  <div>
                    <Label className="text-xs text-muted-foreground">超时策略</Label>
                    <Select
                      value={selectedStep.timeout_action ?? 'reject'}
                      onValueChange={(value) =>
                        handleFieldChange(
                          'timeout_action',
                          value as StepConfigDraft['timeout_action'],
                        )
                      }
                    >
                      <SelectTrigger className="mt-1">
                        <SelectValue />
                      </SelectTrigger>
                      <SelectContent>
                        <SelectItem value="auto_approve">超时自动通过</SelectItem>
                        <SelectItem value="reject">超时拒绝</SelectItem>
                        <SelectItem value="escalate">超时升级通知</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>
                <div className="bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 rounded p-3 text-[11px] text-amber-800 dark:text-amber-300">
                  审核节点会暂停 Run 并创建待办，`inputs` 中声明的内容会作为快照供审核人查看。
                </div>
              </>
            )}
          </TabsContent>

          <TabsContent value="io" className="space-y-6 m-0">
            <KeyValueList
              title="Inputs (输入映射)"
              items={selectedStep.inputs || {}}
              onChange={(newItems) => handleFieldChange('inputs', newItems)}
              keyPlaceholder="参数名 (如 topic)"
              valuePlaceholder="来源 (如 $.input.topic)"
            />

            <KeyValueList
              title="Outputs (输出声明)"
              items={selectedStep.outputs || {}}
              onChange={(newItems) => handleFieldChange('outputs', newItems)}
              keyPlaceholder="变量名 (如 content)"
              valuePlaceholder="提取路径 (如 $.output.content)"
            />

            <div className="bg-blue-50 dark:bg-blue-950/30 p-3 rounded text-[10px] text-blue-700 dark:text-blue-300 space-y-1">
              <p className="font-semibold">常用 JSONPath:</p>
              <p><code>$.input.xxx</code> - 运行入参</p>
              <p><code>$.steps.id.outputs.xxx</code> - 上游输出</p>
              <p><code>$.output.xxx</code> - Agent 返回值(仅 Outputs 用)</p>
            </div>

            {outputHints && outputHints.length > 0 ? (
              <div className="bg-muted border border-border rounded p-3 text-[11px] text-foreground space-y-2">
                <p className="font-semibold text-foreground">可引用的上游输出</p>
                <div className="flex flex-wrap gap-2">
                  {outputHints.map((hint) => (
                    <button
                      key={`${hint.label}-${hint.path}`}
                      type="button"
                    className="text-xs font-mono rounded-full bg-card border border-border px-3 py-0.5 hover:border-primary hover:text-primary transition"
                      onClick={() => {
                        if (navigator?.clipboard?.writeText) {
                          navigator.clipboard.writeText(hint.path).catch(() => {
                            // ignore clipboard errors
                          });
                        }
                      }}
                      title="点击复制 JSONPath"
                    >
                      {hint.label}
                    </button>
                  ))}
                </div>
                <p className="text-[10px] text-muted-foreground">点击可复制 JSONPath，粘贴到 Inputs/Outputs 中。</p>
              </div>
            ) : (
              <p className="text-[11px] text-muted-foreground">暂无可引用的上游输出。</p>
            )}
          </TabsContent>

          <TabsContent value="params" className="m-0 h-full flex flex-col">
            {selectedStep.type === 'approval' ? (
              <div className="text-xs text-muted-foreground">
                审核节点不执行 Agent，暂无可配置的 Params。
              </div>
            ) : (
              <>
                <Label className="text-xs text-muted-foreground mb-2">Params (JSON)</Label>
                <Textarea
                  value={selectedStep.paramsText}
                  onChange={(e) => handleFieldChange('paramsText', e.target.value)}
                  className="font-mono text-xs flex-1 resize-none"
                  spellCheck={false}
                />
                <p className="text-[10px] text-muted-foreground mt-2">
                  静态参数配置，支持 <code>{`{{ mustache }}`}</code> 模板语法。
                </p>
              </>
            )}
          </TabsContent>
        </div>
      </Tabs>

      {onRemove && (
        <div className="p-4 border-t border-border bg-card dark:bg-background">
          <Button variant="destructive" className="w-full" onClick={onRemove}>
            删除该步骤
          </Button>
        </div>
      )}
    </div>
  );
};
