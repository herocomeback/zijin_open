/**
 * Plan-Architect 会话详情页面
 */
'use client';

import React, { useState, useEffect } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { planArchitectApi } from '@/lib/api/plan-architect/client';
import type { PlanArchitectSessionRead } from '@/lib/api/plan-architect/types';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { ArrowLeftIcon } from '@radix-ui/react-icons';
import Link from 'next/link';
import { PlanArchitect4StageFlow } from '@/components/features/plan-architect/PlanArchitect4StageFlow';

export default function PlanArchitectSessionDetailPage() {
  const router = useRouter();
  const params = useParams();
  const sessionId = params.id as string;

  const [session, setSession] = useState<PlanArchitectSessionRead | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);

  useEffect(() => {
    loadSession();
  }, [sessionId]);

  async function loadSession() {
    try {
      const data = await planArchitectApi.getSession(sessionId);
      setSession(data);
    } catch (err: any) {
      showErrorToast(err, '加载失败');
    } finally {
      setLoading(false);
    }
  }

  async function handleGenerate() {
    setGenerating(true);
    try {
      const updated = await planArchitectApi.generatePlan(sessionId);
      setSession(updated);
      showSuccessToast('Plan 生成成功');
    } catch (err: any) {
      showErrorToast(err, '生成失败');
    } finally {
      setGenerating(false);
    }
  }

  if (loading) {
    return (
      <div className="container mx-auto py-6">
        <div>Loading...</div>
      </div>
    );
  }

  if (!session) {
    return (
      <div className="container mx-auto py-6">
        <div className="bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded">
          会话未找到
        </div>
        <Button onClick={() => router.push('/plan-architect')} className="mt-4">
          <ArrowLeftIcon className="mr-2" />
          返回
        </Button>
      </div>
    );
  }

  const statusColors: Record<string, string> = {
    created: 'bg-gray-100 text-gray-800',
    decomposing: 'bg-blue-100 text-blue-800',
    decomposed: 'bg-green-100 text-green-800',
    selecting: 'bg-blue-100 text-blue-800',
    selected: 'bg-green-100 text-green-800',
    validating: 'bg-blue-100 text-blue-800',
    validated: 'bg-green-100 text-green-800',
    assembling: 'bg-blue-100 text-blue-800',
    proposed: 'bg-blue-100 text-blue-800',
    thinking: 'bg-yellow-100 text-yellow-800',
    accepted: 'bg-green-100 text-green-800',
    rejected: 'bg-red-100 text-red-800',
    completed: 'bg-green-100 text-green-800',
    error: 'bg-red-100 text-red-800',
  };

  return (
    <div className="container mx-auto py-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Button variant="ghost" onClick={() => router.push('/plan-architect')}>
            <ArrowLeftIcon className="mr-2" />
            返回
          </Button>
          <div>
            <h1 className="text-2xl font-bold">编排会话详情</h1>
            <p className="text-sm text-gray-500">ID: {session.id}</p>
          </div>
        </div>
        {/* 只对 thinking 状态显示旧的生成按钮（向后兼容旧流程） */}
        {session.status === 'thinking' && (
          <Button onClick={handleGenerate} disabled={generating} variant="outline">
            {generating ? '生成中...' : '生成 Plan (旧流程)'}
          </Button>
        )}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">状态</CardTitle>
          </CardHeader>
          <CardContent>
            <Badge className={statusColors[session.status] || 'bg-gray-100 text-gray-800'}>
              {session.status}
            </Badge>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">成本</CardTitle>
          </CardHeader>
          <CardContent>
            {session.total_cost_usd ? `$${session.total_cost_usd.toFixed(4)}` : '-'}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Token 使用</CardTitle>
          </CardHeader>
          <CardContent>{session.total_tokens || '-'}</CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">生成耗时</CardTitle>
          </CardHeader>
          <CardContent>
            {session.generation_time_ms ? `${session.generation_time_ms}ms` : '-'}
          </CardContent>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <CardTitle>用户需求</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="whitespace-pre-wrap">{session.user_request}</div>
        </CardContent>
      </Card>

      {/* 4 阶段流程组件 */}
      <PlanArchitect4StageFlow
        sessionId={sessionId}
        session={session}
        onSessionUpdate={(updated) => {
          setSession(updated);
          showSuccessToast('会话已更新');
        }}
      />

      <Tabs defaultValue="plan" className="space-y-4">
        <TabsList>
          <TabsTrigger value="plan">生成的 Plan</TabsTrigger>
          <TabsTrigger value="tasks">任务分解（原始数据）</TabsTrigger>
          <TabsTrigger value="retrieval">Agent 检索（原始数据）</TabsTrigger>
          <TabsTrigger value="select">Agent 选择（原始数据）</TabsTrigger>
          <TabsTrigger value="validate">Schema 校验（原始数据）</TabsTrigger>
          <TabsTrigger value="compatibility">兼容性分析（旧格式）</TabsTrigger>
          <TabsTrigger value="llm-calls">LLM 调用链</TabsTrigger>
        </TabsList>

        <TabsContent value="plan">
          <Card>
            <CardHeader>
              <CardTitle>生成的 Plan DSL</CardTitle>
            </CardHeader>
            <CardContent>
              {session.assembled_plan ? (
                <div className="space-y-4">
                  {/* 支持新格式 (plan_dsl) 和旧格式 (dsl) */}
                  {(session.assembled_plan.plan_dsl || session.assembled_plan.dsl) && (() => {
                    const dslContent = session.assembled_plan.plan_dsl || session.assembled_plan.dsl;
                    const isString = typeof dslContent === 'string';
                    return (
                      <div>
                        <div className="text-sm font-semibold mb-2">Plan DSL:</div>
                        {isString ? (
                          <div className="whitespace-pre-wrap font-mono text-sm bg-muted p-4 rounded-lg overflow-auto">
                            {dslContent as string}
                          </div>
                        ) : (
                          <JsonViewer data={dslContent as Record<string, any>} />
                        )}
                      </div>
                    );
                  })()}
                  {(session.assembled_plan.metadata || session.assembled_plan.execution_order) && (
                    <div>
                      <div className="text-sm font-semibold mb-2">元数据:</div>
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
                    <div className="mt-4">
                      <Link href={`/site-plans/${session.created_plan_id}`}>
                        <Button variant="outline">查看创建的 Plan</Button>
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

        <TabsContent value="tasks">
          <Card>
            <CardHeader>
              <CardTitle>任务分解结果（原始数据）</CardTitle>
            </CardHeader>
            <CardContent>
              {session.decomposed_tasks ? (
                <JsonViewer data={session.decomposed_tasks} />
              ) : (
                <div className="text-muted-foreground">暂无任务分解结果</div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="retrieval">
          <Card>
            <CardHeader>
              <CardTitle>Agent 检索结果（原始数据）</CardTitle>
            </CardHeader>
            <CardContent>
              {session.candidate_agents || session.retrieval_results ? (
                <JsonViewer data={session.candidate_agents || session.retrieval_results} />
              ) : (
                <div className="text-muted-foreground">暂无检索结果</div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="select">
          <Card>
            <CardHeader>
              <CardTitle>Agent 选择结果（原始数据）</CardTitle>
            </CardHeader>
            <CardContent>
              {session.select_result ? (
                <JsonViewer data={session.select_result} />
              ) : (
                <div className="text-muted-foreground">暂无选择结果</div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="validate">
          <Card>
            <CardHeader>
              <CardTitle>Schema 校验结果（原始数据）</CardTitle>
            </CardHeader>
            <CardContent>
              {session.validate_result ? (
                <JsonViewer data={session.validate_result} />
              ) : (
                <div className="text-muted-foreground">暂无校验结果</div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="compatibility">
          <Card>
            <CardHeader>
              <CardTitle>兼容性分析</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              {session.compatibility_issues && session.compatibility_issues.length > 0 && (
                <div>
                  <div className="text-sm font-semibold mb-2">兼容性问题:</div>
                  <div className="space-y-2">
                    {session.compatibility_issues.map((issue, idx) => (
                      <Card key={idx} className="p-3">
                        <div className="text-sm">
                          <div>
                            <span className="font-semibold">源节点:</span> {issue.source_node} ({issue.source_output_type})
                          </div>
                          <div>
                            <span className="font-semibold">目标节点:</span> {issue.target_node} ({issue.target_input_type})
                          </div>
                          <div>
                            <span className="font-semibold">适配器:</span> {issue.adapter_key}
                          </div>
                          <div className="text-muted-foreground mt-1">{issue.reason}</div>
                        </div>
                      </Card>
                    ))}
                  </div>
                </div>
              )}
              {session.inserted_adapters && session.inserted_adapters.length > 0 && (
                <div>
                  <div className="text-sm font-semibold mb-2">插入的适配器:</div>
                  <div className="space-y-2">
                    {session.inserted_adapters.map((adapter, idx) => (
                      <Card key={idx} className="p-3">
                        <div className="text-sm">
                          <div>
                            <span className="font-semibold">适配器:</span> {adapter.adapter_key}
                          </div>
                          <div>
                            <span className="font-semibold">位置:</span> {adapter.position}
                          </div>
                          <div className="text-muted-foreground mt-1">{adapter.reason}</div>
                        </div>
                      </Card>
                    ))}
                  </div>
                </div>
              )}
              {(!session.compatibility_issues || session.compatibility_issues.length === 0) &&
                (!session.inserted_adapters || session.inserted_adapters.length === 0) && (
                  <div className="text-muted-foreground">无兼容性问题</div>
                )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="llm-calls">
          <Card>
            <CardHeader>
              <CardTitle>LLM 调用链</CardTitle>
            </CardHeader>
            <CardContent>
              {session.llm_calls && session.llm_calls.length > 0 ? (
                <div className="space-y-2">
                  {session.llm_calls.map((call, idx) => (
                    <Card key={idx} className="p-3">
                      <div className="flex items-center justify-between">
                        <div>
                          <Badge variant="outline">{call.stage}</Badge>
                          <span className="ml-2 text-sm font-mono">{call.model}</span>
                        </div>
                        <div className="text-sm text-muted-foreground">
                          {call.tokens_used || call.tokens || 0} tokens · ${(call.cost_usd || 0).toFixed(4)}
                        </div>
                      </div>
                    </Card>
                  ))}
                </div>
              ) : (
                <div className="text-muted-foreground">暂无 LLM 调用记录</div>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}

