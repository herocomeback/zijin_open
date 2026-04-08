/**
 * Plan 详情页面
 * 展示 Plan 信息、DSL 定义、版本历史等
 */
'use client';

import React, { useState, useEffect } from 'react';
import { useRouter, useParams } from 'next/navigation';
import { getPlan, getPlanVersions } from '@/lib/api/registry/endpoints';
import type { PlanRead } from '@/lib/api/registry/types';
import { RegistryError } from '@/lib/api/registry/client';
import { showErrorToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { PlanGraphViewer } from '@/components/features/PlanGraphViewer';
import { parsePlanDefinition, type PlanDefinition } from '@/lib/plan-definition/schema';
import { useBreadcrumbData } from '@/components/ui/BreadcrumbContext';

export default function PlanDetailPage() {
  const router = useRouter();
  const params = useParams();
  const planId = params.id as string;
  const { setData: setBreadcrumbData } = useBreadcrumbData();

  const [plan, setPlan] = useState<PlanRead | null>(null);
  const [versions, setVersions] = useState<PlanRead[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function fetchData() {
      setIsLoading(true);
      setError(null);
      try {
        const planData = await getPlan(planId);
        setPlan(planData);
        setBreadcrumbData({ name: planData.name });
        
        // 获取所有版本
        const allVersions = await getPlanVersions(planData.id);
        setVersions(
          allVersions.sort(
            (a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime(),
          ),
        );
      } catch (err) {
        if (err instanceof RegistryError) {
          setError(err.message);
          showErrorToast(err.message);
        } else if (err instanceof Error) {
          setError(err.message);
          showErrorToast(err.message);
        }
      } finally {
        setIsLoading(false);
      }
    }

    if (planId) {
      fetchData();
    }
    return () => {
      setBreadcrumbData(null);
    };
  }, [planId, setBreadcrumbData]);

  if (isLoading) {
    return (
      <div className="container mx-auto py-6">
        <div className="text-center">加载中...</div>
      </div>
    );
  }

  if (error || !plan) {
    return (
      <div className="container mx-auto py-6">
        <div className="bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-800 text-red-800 dark:text-red-300 px-4 py-3 rounded">
          {error || 'Plan 不存在'}
        </div>
        <Button onClick={() => router.push('/plans')} className="mt-4">
          返回列表
        </Button>
      </div>
    );
  }

  const formatDate = (dateStr: string | undefined | null): string => {
    if (!dateStr) return '—';
    try {
      const date = new Date(dateStr);
      if (isNaN(date.getTime())) return '—';
      return date.toLocaleString('zh-CN');
    } catch {
      return '—';
    }
  };

  const getStatusStyles = (status: string): string => {
    const statusMap: Record<string, string> = {
      draft: 'bg-yellow-100 dark:bg-yellow-950/30 text-yellow-800 dark:text-yellow-300',
      published: 'bg-green-100 dark:bg-green-950/30 text-green-800 dark:text-green-300',
      archived: 'bg-gray-100 dark:bg-gray-950/30 text-muted-foreground',
    };
    return statusMap[status] || 'bg-muted text-muted-foreground';
  };

  let parsedDefinition: Record<string, any> | null = null;
  let planDefinition: PlanDefinition | null = null;
  let dslParseError: string | null = null;
  
  try {
    parsedDefinition = typeof plan.definition === 'string' 
      ? JSON.parse(plan.definition) 
      : plan.definition;
    // 尝试解析为 PlanDefinition（带校验）
    if (parsedDefinition && typeof plan.definition === 'string') {
      try {
        planDefinition = parsePlanDefinition(plan.definition);
      } catch (parseError) {
        // PlanDefinition 解析失败，但 parsedDefinition 仍然可用
        // 提取友好的错误信息
        if (parseError instanceof Error) {
          dslParseError = parseError.message;
        } else {
          dslParseError = 'Plan DSL 格式不符合规范';
        }
        // 不在控制台输出错误，避免污染用户界面
      }
    } else if (parsedDefinition) {
      // 如果 definition 已经是对象，尝试校验
      try {
        planDefinition = parsePlanDefinition(JSON.stringify(parsedDefinition));
      } catch (parseError) {
        // 校验失败，但 parsedDefinition 仍然可用
        if (parseError instanceof Error) {
          dslParseError = parseError.message;
        } else {
          dslParseError = 'Plan DSL 格式不符合规范';
        }
      }
    }
  } catch (jsonError) {
    // JSON 解析失败
    if (jsonError instanceof Error) {
      dslParseError = `JSON 解析失败：${jsonError.message}`;
    } else {
      dslParseError = 'Plan DSL 不是合法的 JSON';
    }
  }

  return (
    <div className="container mx-auto py-4 space-y-4">
      {/* 头部 */}
      <div className="rounded-lg border bg-card px-4 py-3 flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-3">
          <Button
            variant="ghost"
            size="sm"
            onClick={() => router.push('/plans')}
            className="text-sm"
          >
            ← 返回列表
          </Button>
          <div className="flex flex-col">
            <h1 className="text-2xl font-semibold leading-tight">{plan.name}</h1>
            <div className="flex flex-wrap items-center gap-2 text-sm text-muted-foreground mt-1">
              <code className="font-mono">v{plan.version}</code>
              <Badge className={getStatusStyles(plan.status)}>{plan.status}</Badge>
              {plan.created_by && <span>创建者：{plan.created_by}</span>}
            </div>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="outline" size="sm" onClick={() => router.push(`/plans/editor/${planId}`)}>
            编辑
          </Button>
        </div>
      </div>

      {/* Tabs */}
      <Tabs defaultValue="info" className="space-y-4">
        <TabsList>
          <TabsTrigger value="info">基本信息</TabsTrigger>
          <TabsTrigger value="definition">DSL 定义</TabsTrigger>
          <TabsTrigger value="topology">拓扑图</TabsTrigger>
          <TabsTrigger value="versions">版本历史</TabsTrigger>
        </TabsList>

        {/* 基本信息 Tab */}
        <TabsContent value="info">
          <Card>
            <CardHeader>
              <CardTitle>基本信息</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div>
                <label className="text-sm font-medium text-foreground">描述</label>
                <p className="mt-1 text-sm text-muted-foreground">{plan.description || '—'}</p>
              </div>
              <div>
                <label className="text-sm font-medium text-foreground">状态</label>
                <div className="mt-1">
                  <Badge className={getStatusStyles(plan.status)}>{plan.status}</Badge>
                </div>
              </div>
              <div>
                <label className="text-sm font-medium text-foreground">版本</label>
                <p className="mt-1 text-sm text-muted-foreground font-mono">{plan.version}</p>
              </div>
              {plan.created_by && (
                <div>
                  <label className="text-sm font-medium text-foreground">创建者</label>
                  <p className="mt-1 text-sm text-muted-foreground">{plan.created_by}</p>
                </div>
              )}
              <div>
                <label className="text-sm font-medium text-foreground">创建时间</label>
                <p className="mt-1 text-sm text-muted-foreground">{formatDate(plan.created_at)}</p>
              </div>
              <div>
                <label className="text-sm font-medium text-foreground">更新时间</label>
                <p className="mt-1 text-sm text-muted-foreground">{formatDate(plan.updated_at)}</p>
              </div>

              {/* 策略配置 */}
              {parsedDefinition && (parsedDefinition.policies || parsedDefinition.llm_policies) && (
                <div className="mt-6 pt-6 border-t border-border">
                  <p className="text-sm font-medium text-foreground mb-4">策略配置</p>
                  
                  {/* 预算策略 */}
                  {parsedDefinition.policies?.budget && (
                    <div className="mb-4">
                      <p className="text-xs font-medium text-muted-foreground mb-2">预算策略</p>
                      <div className="space-y-1 text-xs">
                        {parsedDefinition.policies.budget.max_cost_usd !== undefined && (
                          <div className="flex items-center gap-2">
                            <span className="text-muted-foreground">最大成本:</span>
                            <span className="font-mono">${parsedDefinition.policies.budget.max_cost_usd.toFixed(2)} USD</span>
                          </div>
                        )}
                        {parsedDefinition.policies.budget.max_latency_ms !== undefined && (
                          <div className="flex items-center gap-2">
                            <span className="text-muted-foreground">最大延迟:</span>
                            <span className="font-mono">{parsedDefinition.policies.budget.max_latency_ms} ms</span>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {/* LLM 路由策略 */}
                  {parsedDefinition.llm_policies && (
                    <div>
                      <p className="text-xs font-medium text-muted-foreground mb-2">LLM 路由策略</p>
                      <div className="space-y-2 text-xs">
                        {parsedDefinition.llm_policies.default && (
                          <div>
                            <span className="text-muted-foreground">默认模型:</span>{' '}
                            <Badge variant="outline" className="ml-2">
                              {parsedDefinition.llm_policies.default}
                            </Badge>
                          </div>
                        )}
                        {parsedDefinition.llm_policies.overrides && 
                         Object.keys(parsedDefinition.llm_policies.overrides).length > 0 && (
                          <div>
                            <span className="text-muted-foreground">覆盖配置:</span>
                            <div className="mt-1 space-y-1">
                              {Object.entries(parsedDefinition.llm_policies.overrides).map(([stepId, model]) => (
                                <div key={stepId} className="flex items-center gap-2">
                                  <span className="font-mono text-[10px]">{stepId}</span>
                                  <span className="text-muted-foreground">→</span>
                                  <Badge variant="outline" className="text-[10px]">
                                    {String(model)}
                                  </Badge>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {!parsedDefinition.policies?.budget && !parsedDefinition.llm_policies && (
                    <p className="text-xs text-muted-foreground">未配置策略</p>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* DSL 定义 Tab */}
        <TabsContent value="definition">
          <Card>
            <CardHeader>
              <CardTitle>DSL 定义</CardTitle>
              {dslParseError && (
                <p className="text-xs text-yellow-600 dark:text-yellow-400 mt-1">
                  注意：DSL 格式校验失败，但原始定义仍可查看
                </p>
              )}
            </CardHeader>
            <CardContent>
              {dslParseError && (
                <div className="mb-4 p-3 bg-yellow-50 dark:bg-yellow-950/30 border border-yellow-200 dark:border-yellow-800 rounded">
                  <p className="text-sm font-medium text-yellow-800 dark:text-yellow-300 mb-1">
                    DSL 校验错误
                  </p>
                  <p className="text-xs text-yellow-700 dark:text-yellow-400">
                    {dslParseError}
                  </p>
                  <p className="text-xs text-yellow-600 dark:text-yellow-500 mt-2">
                    提示：您可以在编辑器中修复这些问题，或查看原始 DSL 定义。
                  </p>
                </div>
              )}
              {parsedDefinition ? (
                <JsonViewer data={parsedDefinition} />
              ) : (
                <div className="p-4 bg-muted rounded">
                  <p className="text-sm text-muted-foreground">
                    {typeof plan.definition === 'string' 
                      ? 'DSL 定义格式错误，无法解析'
                      : 'DSL 定义为空'}
                  </p>
                  {typeof plan.definition === 'string' && (
                    <pre className="mt-2 text-xs bg-card p-2 rounded border overflow-auto">
                      {plan.definition}
                    </pre>
                  )}
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        {/* 拓扑图 Tab */}
        <TabsContent value="topology">
          {planDefinition ? (
            <PlanGraphViewer planDefinition={planDefinition} planId={planId} />
          ) : (
            <Card>
              <CardContent className="py-8">
                <p className="text-sm text-muted-foreground text-center">
                  {dslParseError 
                    ? `Plan DSL 无法解析：${dslParseError}`
                    : 'Plan DSL 无法解析，无法显示拓扑图'}
                </p>
                {parsedDefinition && (
                  <div className="mt-4">
                    <p className="text-xs text-muted-foreground mb-2">原始 DSL 定义：</p>
                    <pre className="text-xs bg-muted p-3 rounded overflow-auto max-h-96">
                      {JSON.stringify(parsedDefinition, null, 2)}
                    </pre>
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </TabsContent>

        {/* 版本历史 Tab */}
        <TabsContent value="versions">
          <Card>
            <CardHeader>
              <CardTitle>版本历史 ({versions.length})</CardTitle>
            </CardHeader>
            <CardContent>
              {versions.length > 0 ? (
                <div className="space-y-3">
                  {versions.map((version) => (
                    <div
                      key={version.id}
                      className={`border rounded-lg p-4 hover:bg-accent transition-colors ${
                        version.id === plan.id ? 'border-primary bg-accent' : ''
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <div>
                          <div className="flex items-center gap-2">
                            <span className="font-medium">v{version.version}</span>
                            {version.id === plan.id && (
                              <Badge variant="outline" className="text-xs">当前版本</Badge>
                            )}
                            <Badge className={getStatusStyles(version.status)}>{version.status}</Badge>
                          </div>
                          <p className="text-xs text-muted-foreground mt-1">
                            更新：{formatDate(version.updated_at)}
                          </p>
                          {version.description && (
                            <p className="text-sm text-muted-foreground mt-1">{version.description}</p>
                          )}
                        </div>
                        <div className="flex items-center gap-2">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => router.push(`/plans/${version.id}`)}
                          >
                            查看
                          </Button>
                          <Button
                            variant="outline"
                            size="sm"
                            onClick={() => router.push(`/plans/editor/${version.id}`)}
                          >
                            编辑
                          </Button>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <p className="text-sm text-muted-foreground text-center py-8">暂无版本历史</p>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}
