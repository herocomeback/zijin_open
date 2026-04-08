/**
 * Plan Architect 4 阶段流程组件
 * 展示 decompose -> select -> validate -> assemble 完整流程
 */
'use client';

import React, { useState, useEffect } from 'react';
import { planArchitectApi } from '@/lib/api/plan-architect/client';
import type { PlanArchitectSessionRead } from '@/lib/api/plan-architect/types';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { 
  CheckCircle2, 
  XCircle, 
  Clock, 
  PlayCircle,
  Edit2,
  ArrowRight,
  Loader2
} from 'lucide-react';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/Dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Textarea } from '@/components/ui/textarea';
import { JsonEditor } from '@/components/ui/JsonEditor';
import Link from 'next/link';

interface PlanArchitect4StageFlowProps {
  sessionId: string;
  session: PlanArchitectSessionRead;
  onSessionUpdate: (session: PlanArchitectSessionRead) => void;
}

interface StageStatus {
  id: string;
  name: string;
  status: 'pending' | 'running' | 'completed' | 'error';
  canEdit: boolean;
  canRun: boolean;
}

export function PlanArchitect4StageFlow({
  sessionId,
  session,
  onSessionUpdate,
}: PlanArchitect4StageFlowProps) {
  const [loadingStage, setLoadingStage] = useState<string | null>(null);
  const [editDialogOpen, setEditDialogOpen] = useState<string | null>(null);
  const [editedData, setEditedData] = useState<string>('{}');
  const [confirmDialogOpen, setConfirmDialogOpen] = useState(false);
  const [rejectDialogOpen, setRejectDialogOpen] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [planName, setPlanName] = useState('');
  const [planKey, setPlanKey] = useState('');
  const [planVersion, setPlanVersion] = useState('1.0.0');
  const [planDescription, setPlanDescription] = useState('');
  const [rejectionReason, setRejectionReason] = useState('');

  // 获取阶段状态
  const getStageStatus = (stageId: string): StageStatus['status'] => {
    // 如果当前状态是错误，且错误阶段匹配
    if (session.status === 'error' && session.error_stage === stageId) {
      return 'error';
    }

    // 检查阶段是否正在运行
    const statusMap: Record<string, string[]> = {
      decompose: ['decomposing'],
      select: ['selecting'],
      validate: ['validating'],
      assemble: ['assembling'],
    };
    const runningStates = statusMap[stageId] || [];
    if (runningStates.some(s => session.status === s)) {
      return 'running';
    }

    // 检查阶段是否已完成
    const completedMap: Record<string, string[]> = {
      decompose: ['decomposed', 'selecting', 'selected', 'validating', 'validated', 'assembling', 'proposed'],
      select: ['selected', 'validating', 'validated', 'assembling', 'proposed'],
      validate: ['validated', 'assembling', 'proposed'],
      assemble: ['proposed', 'accepted', 'completed'],
    };
    const completedStates = completedMap[stageId] || [];
    if (completedStates.some(s => session.status === s)) {
      return 'completed';
    }
    
    return 'pending';
  };

  const stages: StageStatus[] = [
    {
      id: 'decompose',
      name: '任务分解',
      status: getStageStatus('decompose'),
      canEdit: session.status === 'decomposed',
      canRun: session.status === 'created' || session.status === 'decomposed',
    },
    {
      id: 'retrieve',
      name: 'Agent 检索',
      status: session.candidate_agents ? 'completed' : 
              (session.status === 'decomposed' ? 'pending' : 'pending'),
      canEdit: false,
      canRun: session.status === 'decomposed',
    },
    {
      id: 'select',
      name: 'Agent 选择',
      status: getStageStatus('select'),
      canEdit: session.status === 'selected',
      canRun: session.status === 'decomposed' && !!session.candidate_agents,
    },
    {
      id: 'validate',
      name: 'Schema 校验',
      status: getStageStatus('validate'),
      canEdit: session.status === 'validated',
      canRun: session.status === 'selected',
    },
    {
      id: 'assemble',
      name: '计划组装',
      status: getStageStatus('assemble'),
      canEdit: session.status === 'proposed',  // 允许在 proposed 状态编辑
      canRun: session.status === 'validated',
    },
  ];

  const handleRunStage = async (stageId: string) => {
    setLoadingStage(stageId);
    try {
      let updated: PlanArchitectSessionRead;
      
      switch (stageId) {
        case 'decompose':
          updated = await planArchitectApi.executeDecompose(sessionId);
          break;
        case 'retrieve':
          updated = await planArchitectApi.retrieveAgents(sessionId, 5);
          break;
        case 'select':
          updated = await planArchitectApi.executeSelect(sessionId);
          break;
        case 'validate':
          updated = await planArchitectApi.executeValidate(sessionId);
          break;
        case 'assemble':
          updated = await planArchitectApi.executeAssemble(sessionId);
          break;
        default:
          throw new Error(`Unknown stage: ${stageId}`);
      }
      
      onSessionUpdate(updated);
      showSuccessToast(`${stages.find(s => s.id === stageId)?.name}执行成功`);
    } catch (error: any) {
      showErrorToast(error, '执行失败');
    } finally {
      setLoadingStage(null);
    }
  };

  const handleRunAll = async () => {
    setLoadingStage('all');
    try {
      const updated = await planArchitectApi.executeAllStages(sessionId, {
        candidatesPerTask: 5,
      });
      onSessionUpdate(updated);
      showSuccessToast('所有阶段执行成功');
    } catch (error: any) {
      showErrorToast(error, '执行失败');
    } finally {
      setLoadingStage(null);
    }
  };

  const getStageIcon = (status: StageStatus['status']) => {
    switch (status) {
      case 'completed':
        return <CheckCircle2 className="w-5 h-5 text-green-600" />;
      case 'running':
        return <Loader2 className="w-5 h-5 text-blue-600 animate-spin" />;
      case 'error':
        return <XCircle className="w-5 h-5 text-red-600" />;
      default:
        return <Clock className="w-5 h-5 text-gray-400" />;
    }
  };

  const getStageBadgeVariant = (status: StageStatus['status']) => {
    switch (status) {
      case 'completed':
        return 'default';
      case 'running':
        return 'secondary';
      case 'error':
        return 'destructive';
      default:
        return 'outline';
    }
  };

  return (
    <div className="space-y-6">
      {/* 阶段流程可视化 */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>4 阶段流程</CardTitle>
            {session.status === 'created' && (
              <Button 
                onClick={handleRunAll} 
                disabled={loadingStage === 'all'}
                size="sm"
              >
                {loadingStage === 'all' ? (
                  <>
                    <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                    执行中...
                  </>
                ) : (
                  <>
                    <PlayCircle className="w-4 h-4 mr-2" />
                    一键执行所有阶段
                  </>
                )}
              </Button>
            )}
          </div>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-between gap-4 overflow-x-auto pb-4">
            {stages.map((stage, index) => (
              <React.Fragment key={stage.id}>
                <div className="flex flex-col items-center gap-2 min-w-[120px]">
                  <div className="flex items-center gap-2">
                    {getStageIcon(stage.status)}
                    <Badge variant={getStageBadgeVariant(stage.status)}>
                      {stage.name}
                    </Badge>
                  </div>
                  <div className="flex gap-2 mt-2">
                    {stage.canRun && stage.status !== 'running' && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => handleRunStage(stage.id)}
                        disabled={loadingStage !== null}
                      >
                        {loadingStage === stage.id ? (
                          <Loader2 className="w-3 h-3 animate-spin" />
                        ) : (
                          <PlayCircle className="w-3 h-3" />
                        )}
                      </Button>
                    )}
                    {stage.canEdit && (
                      <Button
                        size="sm"
                        variant="outline"
                        onClick={() => {
                          setEditDialogOpen(stage.id);
                          // 根据 stage.id 加载对应的数据（转换为 JSON 字符串）
                          let dataToEdit: any = {};
                          if (stage.id === 'decompose') {
                            dataToEdit = session.decomposed_tasks || {};
                          } else if (stage.id === 'select') {
                            dataToEdit = session.select_result || {};
                          } else if (stage.id === 'validate') {
                            dataToEdit = session.validate_result || {};
                          } else if (stage.id === 'assemble') {
                            dataToEdit = session.assembled_plan || {};
                          }
                          setEditedData(JSON.stringify(dataToEdit, null, 2));
                        }}
                      >
                        <Edit2 className="w-3 h-3" />
                      </Button>
                    )}
                  </div>
                </div>
                {index < stages.length - 1 && (
                  <ArrowRight className="w-5 h-5 text-gray-400 flex-shrink-0" />
                )}
              </React.Fragment>
            ))}
          </div>
        </CardContent>
      </Card>

      {/* 阶段结果详情 */}
      <Tabs defaultValue="decompose" className="space-y-4">
        <TabsList>
          <TabsTrigger value="decompose">1. 任务分解</TabsTrigger>
          <TabsTrigger value="select">2. Agent 选择</TabsTrigger>
          <TabsTrigger value="validate">3. Schema 校验</TabsTrigger>
          <TabsTrigger value="assemble">4. 计划组装</TabsTrigger>
        </TabsList>

        <TabsContent value="decompose">
          <Card>
            <CardHeader>
              <CardTitle>任务分解结果</CardTitle>
            </CardHeader>
            <CardContent>
              {session.decomposed_tasks ? (
                <div className="space-y-4">
                  {session.decomposed_tasks.understanding && (
                    <div>
                      <div className="text-sm font-semibold mb-1">需求理解：</div>
                      <div className="text-sm text-muted-foreground">
                        {session.decomposed_tasks.understanding}
                      </div>
                    </div>
                  )}
                  {session.decomposed_tasks.tasks && session.decomposed_tasks.tasks.length > 0 ? (
                    <div>
                      <div className="text-sm font-semibold mb-2">任务列表：</div>
                      <div className="space-y-2">
                        {session.decomposed_tasks.tasks.map((task, idx) => (
                          <Card key={task.id || idx} className="p-3">
                            <div className="flex items-center gap-2 mb-2">
                              <Badge variant="outline">{task.id}</Badge>
                              <span className="font-semibold text-sm">{task.description}</span>
                            </div>
                            <div className="text-xs text-muted-foreground space-y-1">
                              {task.required_capabilities && task.required_capabilities.length > 0 && (
                                <div>
                                  <span className="font-medium">能力：</span>
                                  {task.required_capabilities.map((cap, i) => (
                                    <Badge key={i} variant="secondary" className="ml-1 text-xs">
                                      {cap}
                                    </Badge>
                                  ))}
                                </div>
                              )}
                              {task.depends_on && task.depends_on.length > 0 && (
                                <div>
                                  <span className="font-medium">依赖：</span>
                                  {task.depends_on.join(', ')}
                                </div>
                              )}
                            </div>
                          </Card>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <div className="text-muted-foreground">暂无任务分解结果</div>
                  )}
                  {session.decomposed_tasks.notes && (
                    <div>
                      <div className="text-sm font-semibold mb-1">备注：</div>
                      <div className="text-sm text-muted-foreground">
                        {session.decomposed_tasks.notes}
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="text-muted-foreground">暂无任务分解结果</div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="select">
          <Card>
            <CardHeader>
              <CardTitle>Agent 选择结果</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {/* 候选 Agent 列表 */}
              {session.candidate_agents && Object.keys(session.candidate_agents).length > 0 && (
                <div>
                  <div className="text-sm font-semibold mb-2">候选 Agent：</div>
                  <div className="space-y-2">
                    {Object.entries(session.candidate_agents).map(([taskId, candidates]) => (
                      <Card key={taskId} className="p-3">
                        <div className="text-sm font-semibold mb-2">任务 {taskId}：</div>
                        <div className="space-y-2">
                          {candidates.map((agent, idx) => (
                            <div key={idx} className="flex items-center justify-between p-2 bg-muted rounded">
                              <div>
                                <div className="font-mono text-sm">{agent.agent_key}</div>
                                <div className="text-xs text-muted-foreground">
                                  {agent.description}
                                </div>
                              </div>
                              <Badge variant="outline">
                                匹配度: {(agent.match_score * 100).toFixed(0)}%
                              </Badge>
                            </div>
                          ))}
                        </div>
                      </Card>
                    ))}
                  </div>
                </div>
              )}

              {/* 选择结果 */}
              {session.select_result ? (
                <div>
                  <div className="text-sm font-semibold mb-2">选择结果：</div>
                  <div className="space-y-2">
                    {session.select_result.selections?.map((selection, idx) => (
                      <Card key={idx} className="p-3">
                        <div className="flex items-center justify-between mb-2">
                          <div>
                            <Badge variant="outline">任务 {selection.task_id}</Badge>
                            <span className="ml-2 font-mono text-sm">
                              {selection.selected_agent.agent_key}@{selection.selected_agent.version}
                            </span>
                          </div>
                          {selection.confidence && (
                            <Badge 
                              variant={
                                selection.confidence === 'high' ? 'default' :
                                selection.confidence === 'medium' ? 'secondary' : 'outline'
                              }
                            >
                              {selection.confidence === 'high' ? '高' :
                               selection.confidence === 'medium' ? '中' : '低'} 置信度
                            </Badge>
                          )}
                        </div>
                        {selection.reason && (
                          <div className="text-sm text-muted-foreground mt-1">
                            {selection.reason}
                          </div>
                        )}
                      </Card>
                    ))}
                    {session.select_result.unmatched_tasks && session.select_result.unmatched_tasks.length > 0 && (
                      <div className="mt-4">
                        <div className="text-sm font-semibold mb-2 text-orange-600">未匹配的任务：</div>
                        {session.select_result.unmatched_tasks.map((task, idx) => (
                          <Card key={idx} className="p-3 border-orange-200 bg-orange-50">
                            <div className="text-sm">
                              <div className="font-semibold">任务 {task.task_id}</div>
                              <div className="text-muted-foreground mt-1">{task.reason}</div>
                              {task.suggestion && (
                                <div className="text-xs text-muted-foreground mt-1">
                                  建议：{task.suggestion}
                                </div>
                              )}
                            </div>
                          </Card>
                        ))}
                      </div>
                    )}
                  </div>
                </div>
              ) : (
                <div className="text-muted-foreground">暂无选择结果</div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="validate">
          <Card>
            <CardHeader>
              <CardTitle>Schema 兼容性校验结果</CardTitle>
            </CardHeader>
            <CardContent>
              {session.validate_result ? (
                <div className="space-y-4">
                  <div className="flex items-center gap-2">
                    <span className="text-sm font-semibold">整体兼容性：</span>
                    <Badge variant={session.validate_result.is_compatible ? 'default' : 'destructive'}>
                      {session.validate_result.is_compatible ? '兼容' : '不兼容'}
                    </Badge>
                  </div>

                  {session.validate_result.compatibility_checks && session.validate_result.compatibility_checks.length > 0 && (
                    <div>
                      <div className="text-sm font-semibold mb-2">兼容性检查详情：</div>
                      <div className="space-y-3">
                        {session.validate_result.compatibility_checks.map((check, idx) => (
                          <Card key={idx} className="p-3">
                            <div className="text-sm space-y-2">
                              <div className="flex items-center gap-2">
                                <span className="font-semibold">从：</span>
                                <span className="font-mono">{check.from_agent}</span>
                                <ArrowRight className="w-4 h-4" />
                                <span className="font-semibold">到：</span>
                                <span className="font-mono">{check.to_agent}</span>
                              </div>
                              {check.field_mappings && check.field_mappings.length > 0 && (
                                <div className="mt-2 space-y-1">
                                  {check.field_mappings.map((mapping, midx) => (
                                    <div key={midx} className="flex items-center gap-2 text-xs">
                                      <span className="font-mono">{mapping.source_field}</span>
                                      <ArrowRight className="w-3 h-3" />
                                      <span className="font-mono">{mapping.target_field}</span>
                                      <Badge 
                                        variant={
                                          mapping.compatibility === 'compatible' ? 'default' :
                                          mapping.compatibility === 'needs_adapter' ? 'secondary' : 'destructive'
                                        }
                                        className="ml-2"
                                      >
                                        {mapping.compatibility === 'compatible' ? '兼容' :
                                         mapping.compatibility === 'needs_adapter' ? '需适配' : '不兼容'}
                                      </Badge>
                                    </div>
                                  ))}
                                </div>
                              )}
                              {check.issues && check.issues.length > 0 && (
                                <div className="mt-2 text-xs text-red-600">
                                  {check.issues.map((issue, iidx) => (
                                    <div key={iidx}>• {issue}</div>
                                  ))}
                                </div>
                              )}
                            </div>
                          </Card>
                        ))}
                      </div>
                    </div>
                  )}

                  {session.validate_result.suggested_adapters && session.validate_result.suggested_adapters.length > 0 && (
                    <div>
                      <div className="text-sm font-semibold mb-2">建议的适配器：</div>
                      <div className="space-y-2">
                        {session.validate_result.suggested_adapters.map((adapter, idx) => (
                          <Card key={idx} className="p-3">
                            <div className="text-sm space-y-1">
                              <div>
                                <span className="font-semibold">类型：</span>
                                <Badge variant="outline">{adapter.adapter_type}</Badge>
                              </div>
                              <div>
                                <span className="font-semibold">插入位置：</span>
                                <span className="font-mono">{adapter.insert_after} 之后</span>
                              </div>
                              {adapter.adapter_config?.description && (
                                <div className="text-xs text-muted-foreground">
                                  {adapter.adapter_config.description}
                                </div>
                              )}
                            </div>
                          </Card>
                        ))}
                      </div>
                    </div>
                  )}

                  {session.validate_result.overall_assessment && (
                    <div>
                      <div className="text-sm font-semibold mb-1">评估总结：</div>
                      <div className="text-sm text-muted-foreground">
                        {session.validate_result.overall_assessment}
                      </div>
                    </div>
                  )}
                </div>
              ) : (
                <div className="text-muted-foreground">暂无校验结果</div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="assemble">
          <Card>
            <CardHeader>
              <CardTitle>生成的 Plan DSL</CardTitle>
            </CardHeader>
            <CardContent>
              {session.assembled_plan ? (
                <div className="space-y-4">
                  {/* 支持新格式 (plan_dsl) 和旧格式 (dsl) */}
                  {(session.assembled_plan.plan_dsl || (session.assembled_plan as any).dsl) && (
                    <div>
                      <div className="text-sm font-semibold mb-2">Plan DSL：</div>
                      {typeof (session.assembled_plan.plan_dsl || (session.assembled_plan as any).dsl) === 'string' ? (
                        <div className="whitespace-pre-wrap font-mono text-sm bg-muted p-4 rounded-lg overflow-auto">
                          {session.assembled_plan.plan_dsl || (session.assembled_plan as any).dsl}
                        </div>
                      ) : (
                        <JsonViewer data={session.assembled_plan.plan_dsl || (session.assembled_plan as any).dsl} />
                      )}
                    </div>
                  )}
                  {(session.assembled_plan.metadata || session.assembled_plan.execution_order) && (
                    <div>
                      <div className="text-sm font-semibold mb-2">元数据：</div>
                      <JsonViewer data={{
                        ...(session.assembled_plan.metadata || {}),
                        execution_order: session.assembled_plan.execution_order,
                        parallel_groups: session.assembled_plan.parallel_groups,
                        estimated_duration_seconds: session.assembled_plan.estimated_duration_seconds,
                        notes: session.assembled_plan.notes,
                      }} />
                    </div>
                  )}
                  {session.created_plan_id && (
                    <div className="mt-4 p-3 bg-green-50 border border-green-200 rounded-lg">
                      <div className="text-sm font-semibold text-green-800 mb-1">Plan 已创建</div>
                      <Link href={`/site-plans/${session.created_plan_id}`}>
                        <Button variant="outline" size="sm">
                          查看 Plan
                        </Button>
                      </Link>
                    </div>
                  )}
                </div>
              ) : (
                <div className="text-muted-foreground">暂无生成的 Plan</div>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>

      {/* 编辑对话框 */}
      {editDialogOpen && (
        <Dialog open={!!editDialogOpen} onOpenChange={(open) => !open && setEditDialogOpen(null)}>
          <DialogContent className="max-w-4xl max-h-[90vh] overflow-y-auto">
            <DialogHeader>
              <DialogTitle>编辑 {stages.find(s => s.id === editDialogOpen)?.name}</DialogTitle>
            </DialogHeader>
            <div className="py-4">
              <JsonEditor
                value={editedData}
                onChange={(newValue) => setEditedData(newValue)}
                height="400px"
              />
            </div>
            <DialogFooter>
              <Button variant="outline" onClick={() => setEditDialogOpen(null)}>
                取消
              </Button>
              <Button onClick={async () => {
                try {
                  if (!editDialogOpen) return;
                  
                  // 解析 JSON 字符串为对象
                  let parsedData: any = {};
                  try {
                    parsedData = JSON.parse(editedData);
                  } catch (e) {
                    showErrorToast(new Error('JSON 格式错误，请检查后再保存'), '保存失败');
                    return;
                  }
                  
                  // 调用 API 保存修改
                  const updated = await planArchitectApi.updateStage(
                    sessionId,
                    editDialogOpen as 'decompose' | 'select' | 'validate' | 'assemble',
                    parsedData
                  );
                  
                  // 更新 session
                  onSessionUpdate(updated);
                  showSuccessToast('修改已保存');
                  setEditDialogOpen(null);
                } catch (error: any) {
                  showErrorToast(error, '保存失败');
                }
              }}>
                保存
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      )}

      {/* 接受 Plan 对话框 */}
      <Dialog open={confirmDialogOpen} onOpenChange={setConfirmDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>接受并创建 Plan</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <Label htmlFor="plan-name">Plan 名称 *</Label>
              <Input
                id="plan-name"
                value={planName}
                onChange={(e) => setPlanName(e.target.value)}
                placeholder="例如：内容生产计划"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="plan-key">Plan Key *</Label>
              <Input
                id="plan-key"
                value={planKey}
                onChange={(e) => setPlanKey(e.target.value)}
                placeholder="例如：content_production_plan"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="plan-version">Plan 版本</Label>
              <Input
                id="plan-version"
                value={planVersion}
                onChange={(e) => setPlanVersion(e.target.value)}
                placeholder="1.0.0"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="plan-description">Plan 描述（可选）</Label>
              <Textarea
                id="plan-description"
                value={planDescription}
                onChange={(e) => setPlanDescription(e.target.value)}
                placeholder="Plan 的描述信息"
                rows={3}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfirmDialogOpen(false)}>
              取消
            </Button>
            <Button
              onClick={async () => {
                if (!planName || !planKey) {
                  showErrorToast(new Error('Plan 名称和 Key 为必填项'), '验证失败');
                  return;
                }
                
                setConfirming(true);
                try {
                  const updated = await planArchitectApi.confirmSession(sessionId, {
                    action: 'accept',
                    plan_name: planName,
                    plan_key: planKey,
                    plan_version: planVersion || '1.0.0',
                    plan_description: planDescription || undefined,
                  });
                  
                  onSessionUpdate(updated);
                  showSuccessToast('Plan 已创建');
                  setConfirmDialogOpen(false);
                  
                  // 如果创建成功，跳转到 Plan 详情页
                  if (updated.created_plan_id) {
                    window.location.href = `/site-plans/${updated.created_plan_id}`;
                  }
                } catch (error: any) {
                  showErrorToast(error, '创建 Plan 失败');
                } finally {
                  setConfirming(false);
                }
              }}
              disabled={confirming || !planName || !planKey}
            >
              {confirming ? '创建中...' : '接受并创建 Plan'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* 拒绝 Plan 对话框 */}
      <Dialog open={rejectDialogOpen} onOpenChange={setRejectDialogOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>拒绝 Plan</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <Label htmlFor="rejection-reason">拒绝原因（可选）</Label>
              <Textarea
                id="rejection-reason"
                value={rejectionReason}
                onChange={(e) => setRejectionReason(e.target.value)}
                placeholder="请说明拒绝的原因，以便改进"
                rows={4}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setRejectDialogOpen(false)}>
              取消
            </Button>
            <Button
              variant="destructive"
              onClick={async () => {
                setConfirming(true);
                try {
                  const updated = await planArchitectApi.confirmSession(sessionId, {
                    action: 'reject',
                    rejection_reason: rejectionReason || undefined,
                  });
                  
                  onSessionUpdate(updated);
                  showSuccessToast('已拒绝');
                  setRejectDialogOpen(false);
                  setRejectionReason('');
                } catch (error: any) {
                  showErrorToast(error, '操作失败');
                } finally {
                  setConfirming(false);
                }
              }}
              disabled={confirming}
            >
              {confirming ? '处理中...' : '确认拒绝'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
