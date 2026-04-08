/**
 * Plan 影响分析页面（数据血缘可视化）
 */
'use client';

import React, { useState } from 'react';
import { planImpactApi } from '@/lib/api/plan-impact/client';
import type { PlanDependenciesResponse, AgentImpactResponse } from '@/lib/api/plan-impact/types';
import { showErrorToast } from '@/lib/toast';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { DependencyGraph } from '@/components/features/DependencyGraph';
import Link from 'next/link';

export default function PlanImpactPage() {
  // 支持从 URL 参数中读取初始值
  const [planKey, setPlanKey] = useState(() => {
    if (typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      return params.get('planKey') || '';
    }
    return '';
  });
  const [agentKey, setAgentKey] = useState('');
  const [planDeps, setPlanDeps] = useState<PlanDependenciesResponse | null>(null);
  const [agentImpact, setAgentImpact] = useState<AgentImpactResponse | null>(null);
  const [loading, setLoading] = useState(false);

  // 如果 URL 中有 planKey，自动查询
  React.useEffect(() => {
    if (planKey && typeof window !== 'undefined') {
      const params = new URLSearchParams(window.location.search);
      if (params.get('planKey') && !planDeps && !loading) {
        handleQueryPlanDeps();
      }
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const handleQueryPlanDeps = async () => {
    if (!planKey.trim()) {
      showErrorToast(new Error('请输入 Plan Key'), 'Plan Key 不能为空');
      return;
    }
    setLoading(true);
    try {
      const data = await planImpactApi.getPlanDependencies(planKey);
      setPlanDeps(data);
    } catch (err: any) {
      showErrorToast(err, '查询失败');
      setPlanDeps(null);
    } finally {
      setLoading(false);
    }
  };

  const handleQueryAgentImpact = async () => {
    if (!agentKey.trim()) {
      showErrorToast(new Error('请输入 Agent Key'), 'Agent Key 不能为空');
      return;
    }
    setLoading(true);
    try {
      const data = await planImpactApi.getAgentImpact(agentKey);
      setAgentImpact(data);
    } catch (err: any) {
      showErrorToast(err, '查询失败');
      setAgentImpact(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container mx-auto py-6 space-y-6">
      <h1 className="text-2xl font-bold">Plan 影响分析</h1>

      <Tabs defaultValue="plan-deps" className="space-y-4">
        <TabsList>
          <TabsTrigger value="plan-deps">Plan 依赖查询</TabsTrigger>
          <TabsTrigger value="agent-impact">Agent 影响分析</TabsTrigger>
        </TabsList>

        <TabsContent value="plan-deps" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>查询 Plan 的依赖关系</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex gap-2">
                <Input
                  placeholder="输入 Plan Key (如: blog_content_plan)"
                  value={planKey}
                  onChange={(e) => setPlanKey(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleQueryPlanDeps()}
                  className="flex-1"
                />
                <Button onClick={handleQueryPlanDeps} disabled={loading}>
                  查询
                </Button>
              </div>

              {planDeps && (
                <div className="space-y-4 mt-4">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold">Plan:</span>
                    <Badge>{planDeps.plan_key}</Badge>
                    <span className="text-sm text-gray-500">版本: {planDeps.plan_version}</span>
                  </div>

                  {/* 依赖关系图 */}
                  {planDeps.dependencies.length > 0 && (
                    <div>
                      <h3 className="font-semibold mb-2">依赖关系图</h3>
                      <DependencyGraph
                        planKey={planDeps.plan_key}
                        planVersion={planDeps.plan_version}
                        dependencies={planDeps.dependencies}
                        height="500px"
                        className="mb-4"
                      />
                    </div>
                  )}

                  <div>
                    <h3 className="font-semibold mb-2">依赖的 Agent ({planDeps.dependencies.length})</h3>
                    <div className="space-y-2">
                      {planDeps.dependencies.map((dep, idx) => (
                        <Card key={idx} className="p-3">
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-2">
                              <Link
                                href={`/atomic-agents/${dep.agent_key}`}
                                className="text-blue-600 hover:underline font-mono"
                              >
                                {dep.agent_key}
                              </Link>
                              <Badge variant="outline">{dep.agent_version_tag}</Badge>
                              {dep.alias_in_plan && (
                                <span className="text-sm text-gray-500">别名: {dep.alias_in_plan}</span>
                              )}
                            </div>
                            {dep.step_order !== null && dep.step_order !== undefined && (
                              <span className="text-sm text-gray-500">顺序: {dep.step_order}</span>
                            )}
                          </div>
                          {dep.step_id && (
                            <div className="mt-1 text-sm text-gray-500">Step ID: {dep.step_id}</div>
                          )}
                        </Card>
                      ))}
                      {planDeps.dependencies.length === 0 && (
                        <div className="text-gray-500 text-sm">该 Plan 暂无依赖</div>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="agent-impact" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle>查询 Agent 的影响分析</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <div className="flex gap-2">
                <Input
                  placeholder="输入 Agent Key (如: scribe_blog_writer)"
                  value={agentKey}
                  onChange={(e) => setAgentKey(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && handleQueryAgentImpact()}
                  className="flex-1"
                />
                <Button onClick={handleQueryAgentImpact} disabled={loading}>
                  查询
                </Button>
              </div>

              {agentImpact && (
                <div className="space-y-4 mt-4">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold">Agent:</span>
                    <Badge>{agentImpact.agent_key}</Badge>
                    <span className="text-sm text-gray-500">
                      影响 {agentImpact.impact_count} 个 Plan
                    </span>
                  </div>

                  {/* 影响关系图 */}
                  {agentImpact.impacted_plans.length > 0 && (
                    <div>
                      <h3 className="font-semibold mb-2">影响关系图</h3>
                      <DependencyGraph
                        agentKey={agentImpact.agent_key}
                        impactedPlans={agentImpact.impacted_plans}
                        height="500px"
                        className="mb-4"
                      />
                    </div>
                  )}

                  <div>
                    <h3 className="font-semibold mb-2">受影响的 Plan ({agentImpact.impacted_plans.length})</h3>
                    <div className="space-y-2">
                      {agentImpact.impacted_plans.map((plan, idx) => (
                        <Card key={idx} className="p-3">
                          <div className="flex items-center justify-between">
                            <div className="flex items-center gap-2">
                              <Link
                                href={`/site-plans/${plan.plan_key}`}
                                className="text-blue-600 hover:underline"
                              >
                                {plan.plan_name || plan.plan_key}
                              </Link>
                              <Badge variant="outline">{plan.plan_version}</Badge>
                              {plan.alias_in_plan && (
                                <span className="text-sm text-gray-500">别名: {plan.alias_in_plan}</span>
                              )}
                            </div>
                            {plan.step_order !== null && plan.step_order !== undefined && (
                              <span className="text-sm text-gray-500">顺序: {plan.step_order}</span>
                            )}
                          </div>
                          {plan.step_id && (
                            <div className="mt-1 text-sm text-gray-500">Step ID: {plan.step_id}</div>
                          )}
                        </Card>
                      ))}
                      {agentImpact.impacted_plans.length === 0 && (
                        <div className="text-gray-500 text-sm">该 Agent 未被任何 Plan 使用</div>
                      )}
                    </div>
                  </div>
                </div>
              )}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}

