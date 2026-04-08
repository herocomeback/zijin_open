/**
 * Plan 节点详情面板
 * 显示 Plan 拓扑图中选中节点的详细信息
 */
'use client';

import React from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { JsonViewer } from '@/components/ui/JsonViewer';
import type {
  PlanGraphNode,
  PlanGraphAgentNode,
  PlanGraphParallelNode,
  PlanGraphApprovalNode,
  PlanGraphStartNode,
  PlanGraphEndNode,
} from '@/app/(main)/plans/editor/graph/transformer';
import type { PlanDefinition } from '@/lib/plan-definition/schema';
import { useRouter } from 'next/navigation';

interface PlanNodeDetailPanelProps {
  node: PlanGraphNode | undefined;
  planDefinition: PlanDefinition;
  planId?: string; // 用于跳转到编辑器
}

const TIMEOUT_ACTION_LABELS: Record<string, string> = {
  auto_approve: '自动通过',
  reject: '自动拒绝',
  escalate: '升级通知',
};

export function PlanNodeDetailPanel({ node, planDefinition, planId }: PlanNodeDetailPanelProps) {
  const router = useRouter();

  if (!node) return null;

  // Start 节点
  if (node.kind === 'start') {
    // 获取第一个步骤的 inputs 作为全局输入示例
    const firstStep = planDefinition.steps?.[0];
    const globalInputs = 
      typeof firstStep === 'object' && 'inputs' in firstStep && firstStep.inputs
        ? firstStep.inputs
        : null;
    
    // 分离全局输入（常量）和引用
    const constantInputs: Array<[string, any]> = [];
    const referencedInputs: Array<[string, string]> = [];
    
    if (globalInputs) {
      Object.entries(globalInputs).forEach(([inputKey, expression]) => {
        const exprStr = typeof expression === 'string' ? expression : String(expression);
        if (exprStr.startsWith('$.')) {
          referencedInputs.push([inputKey, exprStr]);
        } else {
          constantInputs.push([inputKey, expression]);
        }
      });
    }
    
    return (
      <Card>
        <CardHeader>
          <CardTitle>起始节点: {node.label}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div>
            <p className="text-sm font-medium mb-2">全局输入</p>
            {globalInputs && Object.keys(globalInputs).length > 0 ? (
              <div className="space-y-3">
                {/* 常量输入 */}
                {constantInputs.length > 0 && (
                  <div>
                    <p className="text-xs font-medium text-muted-foreground mb-1">常量输入（直接传入第一个步骤）</p>
                    <div className="space-y-1">
                      {constantInputs.map(([inputKey, value]) => (
                        <div key={inputKey} className="text-xs border rounded p-2 bg-muted">
                          <span className="font-mono font-semibold">{inputKey}</span>
                          <span className="ml-2 text-muted-foreground">
                            = {typeof value === 'string' ? value : JSON.stringify(value)}
                            <Badge variant="outline" className="ml-2 text-[10px]">常量</Badge>
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
                {/* 引用输入（这种情况较少，但可能存在） */}
                {referencedInputs.length > 0 && (
                  <div>
                    <p className="text-xs font-medium text-muted-foreground mb-1">引用输入（从其他步骤引用）</p>
                    <div className="space-y-1">
                      {referencedInputs.map(([inputKey, expression]) => (
                        <div key={inputKey} className="text-xs border rounded p-2 bg-muted">
                          <span className="font-mono font-semibold">{inputKey}</span>
                          <span className="ml-2 text-muted-foreground">← {expression}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">
                当前 Plan DSL 规范中，全局输入通过第一个步骤的 inputs 配置。
                {planDefinition.steps && planDefinition.steps.length > 0 && (
                  <span className="block mt-1">第一个步骤未配置 inputs。</span>
                )}
              </p>
            )}
          </div>
        </CardContent>
      </Card>
    );
  }

  // End 节点
  if (node.kind === 'end') {
    const finalize = planDefinition.finalize;
    
    // 解析 finalize.output 中的数据流来源
    const outputSources: Array<{ key: string; jsonPath: string; sourceStepId?: string; sourceOutputKey?: string }> = [];
    if (finalize?.output) {
      Object.entries(finalize.output).forEach(([key, jsonPath]) => {
        const pathStr = String(jsonPath);
        // 解析 $.steps.{stepId}.outputs.{outputKey} 格式
        const match = pathStr.match(/^\$\.steps\.([^.]+)\.outputs(?:\.(.+))?$/);
        if (match) {
          outputSources.push({
            key,
            jsonPath: pathStr,
            sourceStepId: match[1],
            sourceOutputKey: match[2] || 'outputs',
          });
        } else {
          outputSources.push({ key, jsonPath: pathStr });
        }
      });
    }
    
    return (
      <Card>
        <CardHeader>
          <CardTitle>结束节点: {node.label}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {finalize?.output ? (
            <div>
              <p className="text-sm font-medium mb-2">最终输出映射</p>
              <p className="text-xs text-muted-foreground mb-2">
                这些输出从各个步骤的输出中聚合而来，作为 Plan 的最终结果
              </p>
              <div className="space-y-2">
                {outputSources.map(({ key, jsonPath, sourceStepId, sourceOutputKey }) => (
                  <div key={key} className="text-xs border rounded p-2 bg-muted">
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-mono font-semibold">{key}</span>
                      {sourceStepId && (
                        <Badge variant="outline" className="text-[10px] text-blue-600 dark:text-blue-400">
                          来自: {sourceStepId}
                        </Badge>
                      )}
                    </div>
                    <div className="text-muted-foreground">
                      ← {jsonPath}
                    </div>
                    {sourceStepId && sourceOutputKey && (
                      <div className="mt-1 text-[10px] text-muted-foreground">
                        数据流: <code>{sourceStepId}</code> 的输出 <code>{sourceOutputKey}</code> → Plan 最终输出 <code>{key}</code>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ) : (
            <p className="text-xs text-muted-foreground">无 finalize 输出配置</p>
          )}
          {finalize?.post && finalize.post.length > 0 && (
            <div>
              <p className="text-sm font-medium mb-2">后处理步骤</p>
              <p className="text-xs text-muted-foreground">
                {finalize.post.length} 个后处理步骤
              </p>
              <JsonViewer data={finalize.post} />
            </div>
          )}

          {/* 操作按钮 */}
          {planId && (
            <div className="pt-2 border-t border-border">
              <Button
                variant="outline"
                size="sm"
                className="w-full"
                onClick={() => {
                  router.push(`/plans/editor/${planId}`);
                }}
              >
                在编辑器中打开
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    );
  }

  // Agent 节点
  if (node.kind === 'agent') {
    const agentNode = node as PlanGraphAgentNode;
    return (
      <Card>
        <CardHeader>
          <CardTitle>节点详情: {node.label}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* 基本信息 */}
          <div>
            <p className="text-sm font-medium mb-2">基本信息</p>
            <div className="space-y-1 text-xs">
              <div>
                <span className="text-muted-foreground">步骤 ID:</span>{' '}
                <span className="font-mono">{agentNode.stepId}</span>
              </div>
              <div>
                <span className="text-muted-foreground">Agent:</span>{' '}
                <span className="font-mono">{agentNode.agentId}</span>
              </div>
              <div>
                <span className="text-muted-foreground">类型:</span> Agent
              </div>
              <div>
                <span className="text-muted-foreground">顺序:</span> {agentNode.order + 1}
              </div>
            </div>
          </div>

          {/* 参数配置 */}
          {agentNode.step.params && Object.keys(agentNode.step.params).length > 0 && (
            <div>
              <p className="text-sm font-medium mb-2">参数配置</p>
              <JsonViewer data={agentNode.step.params} />
            </div>
          )}

          {/* 输入映射 */}
          {agentNode.step.inputs && Object.keys(agentNode.step.inputs).length > 0 && (
            <div>
              <p className="text-sm font-medium mb-2">输入映射 (Inputs)</p>
              <div className="space-y-1">
                {Object.entries(agentNode.step.inputs).map(([inputKey, expression]) => {
                  const exprStr = typeof expression === 'string' ? expression : String(expression);
                  const isConstant = !exprStr.startsWith('$');
                  const isFromStep = exprStr.startsWith('$.steps.');
                  const sourceStepId = isFromStep ? exprStr.match(/\$\.steps\.([^.]+)/)?.[1] : null;
                  return (
                    <div key={inputKey} className="text-xs border rounded p-2 bg-muted">
                      <div className="flex items-center justify-between">
                        <span className="font-mono font-semibold">{inputKey}</span>
                        {isConstant && <Badge variant="outline" className="text-[10px]">常量</Badge>}
                        {isFromStep && sourceStepId && (
                          <Badge variant="outline" className="text-[10px] text-blue-600 dark:text-blue-400">
                            来自: {sourceStepId}
                          </Badge>
                        )}
                      </div>
                      <div className="mt-1 text-muted-foreground">
                        ← {exprStr}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* 输出映射 */}
          {agentNode.step.outputs && Object.keys(agentNode.step.outputs).length > 0 && (
            <div>
              <p className="text-sm font-medium mb-2">输出映射 (Outputs)</p>
              <p className="text-xs text-muted-foreground mb-2">
                这些输出可以被后续步骤通过 <code className="text-[10px]">$.steps.{agentNode.stepId}.outputs.{'{key}'}</code> 引用
              </p>
              <div className="space-y-1">
                {Object.entries(agentNode.step.outputs).map(([outputKey, jsonPath]) => (
                  <div key={outputKey} className="text-xs border rounded p-2 bg-muted">
                    <div className="flex items-center justify-between mb-1">
                      <span className="font-mono font-semibold">{outputKey}</span>
                      <Badge variant="outline" className="text-[10px] text-green-600 dark:text-green-400">
                        输出字段
                      </Badge>
                    </div>
                    <div className="text-muted-foreground">
                      ← {String(jsonPath)}
                    </div>
                    <div className="mt-1 text-[10px] text-muted-foreground">
                      引用路径: <code>$.steps.{agentNode.stepId}.outputs.{outputKey}</code>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 执行配置 */}
          <div>
            <p className="text-sm font-medium mb-2">执行配置</p>
            <div className="space-y-1 text-xs">
              {agentNode.step.timeout_sec && (
                <div>
                  <span className="text-muted-foreground">超时:</span> {agentNode.step.timeout_sec} 秒
                </div>
              )}
              {agentNode.step.retries && (
                <div>
                  <span className="text-muted-foreground">重试策略:</span>{' '}
                  {agentNode.step.retries.max_attempts
                    ? `最多 ${agentNode.step.retries.max_attempts} 次`
                    : '不重试'}
                  {agentNode.step.retries.backoff && (
                    <span className="text-muted-foreground">, {agentNode.step.retries.backoff}</span>
                  )}
                </div>
              )}
              <div>
                <span className="text-muted-foreground">错误处理:</span>{' '}
                {agentNode.step.on_error || 'fail'}（{agentNode.step.on_error === 'fail' ? '失败时终止' : agentNode.step.on_error === 'skip' ? '跳过继续' : '继续执行'}）
              </div>
            </div>
          </div>

          {/* LLM 策略 */}
          {agentNode.step.llm_policy && (
            <div>
              <p className="text-sm font-medium mb-2">LLM 策略</p>
              <div className="text-xs">
                <span className="text-muted-foreground">模型:</span>{' '}
                <span className="font-mono">{agentNode.step.llm_policy}</span>
                <Badge variant="outline" className="ml-2 text-[10px]">
                  覆盖 Plan 级默认策略
                </Badge>
              </div>
            </div>
          )}

          {/* 操作按钮 */}
          {planId && (
            <div className="pt-2 border-t border-border">
              <Button
                variant="outline"
                size="sm"
                className="w-full"
                onClick={() => {
                  router.push(`/plans/editor/${planId}`);
                }}
              >
                在编辑器中打开
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    );
  }

  // Parallel 节点
  if (node.kind === 'parallel') {
    const parallelNode = node as PlanGraphParallelNode;
    return (
      <Card>
        <CardHeader>
          <CardTitle>并行组: {node.label}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* 子步骤 */}
          <div>
            <p className="text-sm font-medium mb-2">子步骤 ({parallelNode.subSteps.length})</p>
            <div className="space-y-2">
              {parallelNode.subSteps.map((step, idx) => (
                <div key={idx} className="border rounded p-2 bg-muted">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs font-semibold">
                      {step.id || `子步骤 ${idx + 1}`}
                    </span>
                    {step.agent && (
                      <Badge variant="outline" className="text-[10px]">
                        {step.agent}
                      </Badge>
                    )}
                  </div>
                  {step.params && Object.keys(step.params).length > 0 && (
                    <div className="text-xs text-muted-foreground mt-1">
                      参数: {Object.keys(step.params).join(', ')}
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>

          {/* 错误策略 */}
          {parallelNode.originalBlock.on_error && (
            <div>
              <p className="text-sm font-medium mb-2">错误策略</p>
              <div className="text-xs">
                {parallelNode.originalBlock.on_error === 'fail_fast' && (
                  <span className="text-muted-foreground">
                    fail_fast：任一分支失败立即取消其余分支并终止 Run
                  </span>
                )}
                {parallelNode.originalBlock.on_error === 'continue' && (
                  <span className="text-muted-foreground">
                    continue：失败分支被标记为 skipped，其他分支继续
                  </span>
                )}
                {parallelNode.originalBlock.on_error === 'collect' && (
                  <span className="text-muted-foreground">
                    collect：等待所有分支结束，汇总所有错误并返回
                  </span>
                )}
              </div>
            </div>
          )}

          {/* 操作按钮 */}
          {planId && (
            <div className="pt-2 border-t border-border">
              <Button
                variant="outline"
                size="sm"
                className="w-full"
                onClick={() => {
                  router.push(`/plans/editor/${planId}`);
                }}
              >
                在编辑器中打开
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    );
  }

  // Approval 节点
  if (node.kind === 'approval') {
    const approvalNode = node as PlanGraphApprovalNode;
    return (
      <Card>
        <CardHeader>
          <CardTitle>审批节点: {node.label}</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* 基本信息 */}
          {approvalNode.step.title && (
            <div>
              <p className="text-sm font-medium mb-1">标题</p>
              <p className="text-xs">{approvalNode.step.title}</p>
            </div>
          )}

          {approvalNode.step.description && (
            <div>
              <p className="text-sm font-medium mb-1">描述</p>
              <p className="text-xs text-muted-foreground">{approvalNode.step.description}</p>
            </div>
          )}

          {/* 审核人 */}
          <div>
            <p className="text-sm font-medium mb-2">审核人</p>
            {approvalNode.reviewers && approvalNode.reviewers.length > 0 ? (
              <div className="space-y-1">
                {approvalNode.reviewers.map((reviewer, idx) => (
                  <Badge key={idx} variant="outline" className="text-xs">
                    {reviewer}
                  </Badge>
                ))}
              </div>
            ) : (
              <p className="text-xs text-muted-foreground">未指定</p>
            )}
          </div>

          {/* 超时配置 */}
          {(approvalNode.timeout_hours || approvalNode.timeout_action) && (
            <div>
              <p className="text-sm font-medium mb-2">超时配置</p>
              <div className="space-y-1 text-xs">
                {approvalNode.timeout_hours && (
                  <div>
                    <span className="text-muted-foreground">超时时间:</span>{' '}
                    {approvalNode.timeout_hours} 小时
                  </div>
                )}
                {approvalNode.timeout_action && (
                  <div>
                    <span className="text-muted-foreground">超时策略:</span>{' '}
                    {TIMEOUT_ACTION_LABELS[approvalNode.timeout_action] || approvalNode.timeout_action}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 输入映射 */}
          {approvalNode.step.inputs && Object.keys(approvalNode.step.inputs).length > 0 && (
            <div>
              <p className="text-sm font-medium mb-2">需要审核的数据</p>
              <div className="space-y-1">
                {Object.entries(approvalNode.step.inputs).map(([inputKey, expression]) => (
                  <div key={inputKey} className="text-xs border rounded p-2 bg-muted">
                    <span className="font-mono font-semibold">{inputKey}</span>
                    <span className="ml-2 text-muted-foreground">← {String(expression)}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* 操作按钮 */}
          {planId && (
            <div className="pt-2 border-t border-border">
              <Button
                variant="outline"
                size="sm"
                className="w-full"
                onClick={() => {
                  router.push(`/plans/editor/${planId}`);
                }}
              >
                在编辑器中打开
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    );
  }

  return null;
}

