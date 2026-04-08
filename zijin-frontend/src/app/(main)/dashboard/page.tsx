'use client';

/**
 * 平台仪表盘页面
 * 实时概览 Runs / Plans / Agents
 */
import React, { useEffect, useMemo, useState } from 'react';
import { useRouter } from 'next/navigation';
import { getRuns } from '@/lib/api/engine/endpoints';
import { getPlans, getAgents } from '@/lib/api/registry/endpoints';
import type { RunRead, RunStatus } from '@/lib/api/engine/types';
import type { PlanRead, AgentRead } from '@/lib/api/registry/types';
import { showErrorToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';

import {
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts';
import { SiteBenchmarkCard } from '@/components/dashboard/site-benchmark-card';

const usdFormatter = new Intl.NumberFormat('en-US', {
  style: 'currency',
  currency: 'USD',
  maximumFractionDigits: 4,
});

const quickEntries = [
  { title: '运行台', description: '查看实时 Trace 与事件流', href: '/runs' },
  { title: '计划编辑器', description: '维护计划 DSL / React Flow', href: '/plans' },
  { title: '站点管理', description: '调整站点宪法、Persona 与默认计划', href: '/sites' },
  { title: 'LLM 网关', description: '路由与凭证管理', href: '/gateway/models' },
] as const;

function getNumericMetric(value: unknown): number {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return value;
  }
  if (typeof value === 'string') {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) {
      return parsed;
    }
  }
  return 0;
}

function formatUsd(value: number): string {
  if (!Number.isFinite(value) || value === 0) {
    return usdFormatter.format(0);
  }
  return usdFormatter.format(value);
}

interface DashboardStats {
  totalRuns: number;
  successRate: number;
  failedRuns: number;
  avgDuration: number;
  planCount: number;
  publishedPlans: number;
  statusCounts: Record<RunStatus, number>;
}

export default function DashboardPage() {
  const [runs, setRuns] = useState<RunRead[]>([]);
  const [plans, setPlans] = useState<PlanRead[]>([]);
  const [agents, setAgents] = useState<AgentRead[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  const stats: DashboardStats = useMemo(() => {
    const totalRuns = runs.length;
    const statusCounts: Record<RunStatus, number> = {
      pending: 0,
      running: 0,
      completed: 0,
      failed: 0,
      canceled: 0,
    };
    runs.forEach((run) => {
      statusCounts[run.status] += 1;
    });

    const completed = statusCounts.completed;
    const failed = statusCounts.failed;
    const avgDuration =
      runs.reduce((acc, run) => acc + (run.duration_ms ?? 0), 0) / (totalRuns || 1);
    const planCount = plans.length;
    const publishedPlans = plans.filter((plan) => plan.status === 'published').length;
    return {
      totalRuns,
      successRate: totalRuns === 0 ? 0 : Math.round((completed / totalRuns) * 100),
      failedRuns: failed,
      avgDuration,
      planCount,
      publishedPlans,
      statusCounts,
    };
  }, [runs, plans]);

  const refreshData = async () => {
    setIsLoading(true);
    try {
      const [runData, planResp, agentResp] = await Promise.all([
        getRuns({ limit: 25 }),
        getPlans({ limit: 20 }),
        getAgents({ limit: 50 }),
      ]);
      setRuns(runData.runs);
      setPlans(planResp.plans);
      setAgents(agentResp.agents);
    } catch (error) {
      showErrorToast(error, '加载仪表盘数据失败');
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    refreshData();
  }, []);

  const statusStyles: Record<string, string> = {
    pending: 'bg-yellow-100 text-yellow-700',
    running: 'bg-blue-100 text-blue-700',
    completed: 'bg-green-100 text-green-700',
    failed: 'bg-red-100 text-red-700',
    canceled: 'bg-gray-100 text-muted-foreground',
  };

  const statusLabels: Record<RunStatus, string> = {
    pending: '待运行',
    running: '运行中',
    completed: '已完成',
    failed: '已失败',
    canceled: '已取消',
  };

  const costSummary = useMemo(() => {
    if (runs.length === 0) {
      return { total: 0, average: 0, max: 0, maxRun: null as RunRead | null, trend: [] as any[] };
    }

    let total = 0;
    let max = 0;
    let maxRun: RunRead | null = null;
    const trendMap = new Map<string, number>();

    runs.forEach((run) => {
      const cost = getNumericMetric(run.metrics?.total_cost_usd);
      total += cost;
      if (cost > max) {
        max = cost;
        maxRun = run;
      }
      
      // Daily aggregation for trend
      const date = new Date(run.created_at).toLocaleDateString('zh-CN', { month: 'numeric', day: 'numeric' });
      trendMap.set(date, (trendMap.get(date) || 0) + cost);
    });

    const trend = Array.from(trendMap.entries())
        .map(([date, amount]) => ({ date, amount }))
        .sort((a, b) => a.date.localeCompare(b.date))
        .slice(-7); // Last 7 days

    return {
      total,
      average: runs.length ? total / runs.length : 0,
      max,
      maxRun,
      trend,
    };
  }, [runs]);

  return (
    <div className="p-8 space-y-6">
      <div className="flex items-center justify-between gap-4 flex-wrap">
        <div>
          <p className="text-sm text-muted-foreground">帝国运行总览</p>
          <h1 className="text-3xl font-semibold">控制台仪表盘</h1>
        </div>
        <Button variant="outline" onClick={refreshData} disabled={isLoading}>
          {isLoading ? '刷新中...' : '刷新数据'}
        </Button>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 lg:grid-cols-6 gap-4">
        <div className="bg-card border border-border rounded-lg p-4">
          <p className="text-xs text-muted-foreground">近期开启 Runs</p>
          <p className="text-3xl font-semibold text-foreground">{stats.totalRuns}</p>
        </div>
        <div className="bg-card border border-border rounded-lg p-4">
          <p className="text-xs text-muted-foreground">成功率</p>
          <p className="text-3xl font-semibold text-foreground">
            {stats.successRate}
            <span className="text-base font-normal text-muted-foreground">%</span>
          </p>
        </div>
        <div className="bg-card border border-border rounded-lg p-4">
          <p className="text-xs text-muted-foreground">失败次数</p>
          <p className="text-3xl font-semibold text-red-600 dark:text-red-400">{stats.failedRuns}</p>
        </div>
        <div className="bg-card border border-border rounded-lg p-4">
          <p className="text-xs text-muted-foreground">平均耗时</p>
          <p className="text-3xl font-semibold text-foreground">
            {stats.avgDuration > 1000
              ? `${(stats.avgDuration / 1000).toFixed(1)}s`
              : `${Math.round(stats.avgDuration)}ms`}
          </p>
        </div>
        <div className="bg-card border border-border rounded-lg p-4">
          <p className="text-xs text-muted-foreground">计划总数</p>
          <p className="text-3xl font-semibold text-foreground">{stats.planCount}</p>
        </div>
        <div className="bg-card border border-border rounded-lg p-4">
          <p className="text-xs text-muted-foreground">已发布计划</p>
          <p className="text-3xl font-semibold text-green-600 dark:text-green-400">{stats.publishedPlans}</p>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="bg-card border border-border rounded-lg p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-lg font-semibold">执行成功率</h2>
            <span className="text-xs text-muted-foreground">近 {runs.length || 0} 次运行</span>
          </div>
          <div className="flex items-baseline gap-2">
            <p className="text-4xl font-bold text-foreground">{stats.successRate}%</p>
            <span className="text-sm text-muted-foreground">成功</span>
          </div>
          <div className="mt-4 h-2 w-full bg-muted rounded-full overflow-hidden">
            <div
              className="h-full bg-green-500 transition-all"
              style={{ width: `${stats.successRate}%` }}
            />
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3 text-xs text-muted-foreground">
            {(Object.keys(statusLabels) as RunStatus[]).map((status) => (
              <div key={status} className="flex items-center justify-between">
                <span>{statusLabels[status]}</span>
                <span className="font-mono text-sm">{stats.statusCounts[status]}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-card border border-border rounded-lg p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-lg font-semibold text-foreground">成本监控</h2>
            <span className="text-xs text-muted-foreground">USD</span>
          </div>
          <p className="text-3xl font-bold text-foreground">{formatUsd(costSummary.total)}</p>
          <p className="text-xs text-muted-foreground">近 {runs.length || 0} 次运行总成本</p>
          <div className="grid grid-cols-2 gap-3 mt-4 text-sm text-muted-foreground">
            <div>
              <p className="text-xs text-muted-foreground">平均成本</p>
              <p className="text-base font-semibold text-foreground">
                {formatUsd(costSummary.average)}
              </p>
            </div>
            <div>
              <p className="text-xs text-muted-foreground">最高成本</p>
              <p className="text-base font-semibold text-foreground">
                {costSummary.maxRun ? formatUsd(costSummary.max) : '—'}
              </p>
              {costSummary.maxRun && (
                <p className="text-xs text-muted-foreground mt-1">
                  Run {costSummary.maxRun.id.slice(0, 8)}…
                </p>
              )}
            </div>
          </div>
          {costSummary.trend.length > 1 && (
            <div className="mt-4 h-[60px] w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={costSummary.trend}>
                  <Line type="monotone" dataKey="amount" stroke="#8884d8" strokeWidth={2} dot={false} />
                  <Tooltip 
                    contentStyle={{ fontSize: '12px' }}
                    formatter={(val: number) => [`$${val.toFixed(4)}`, 'Cost']}
                  />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="bg-card border border-border rounded-lg p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-lg font-semibold">快捷入口</h2>
            <span className="text-xs text-muted-foreground">Console</span>
          </div>
          <div className="space-y-2">
            {quickEntries.map((entry) => (
              <button
                key={entry.href}
                type="button"
                onClick={() => router.push(entry.href)}
                className="w-full text-left border border-slate-200 rounded-lg px-3 py-2 hover:border-slate-400 transition-colors"
              >
                <p className="text-sm font-medium text-foreground">{entry.title}</p>
                <p className="text-xs text-muted-foreground">{entry.description}</p>
              </button>
            ))}
          </div>
        </div>
      </div>
      
      {/* Benchmark Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
         <SiteBenchmarkCard />
         {/* Placeholder for future widgets or just empty space */}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-card border border-border rounded-lg p-4">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-lg font-semibold">最近运行</h2>
          </div>
          <div className="overflow-x-auto">
            <table className="min-w-full text-sm">
              <thead>
                <tr className="text-left text-muted-foreground border-b">
                  <th className="py-2">Run ID</th>
                  <th className="py-2">状态</th>
                  <th className="py-2">站点</th>
                  <th className="py-2 text-right">耗时</th>
                </tr>
              </thead>
              <tbody>
                {runs.slice(0, 6).map((run) => (
                  <tr key={run.id} className="border-b last:border-b-0">
                    <td className="py-2 font-mono text-xs">{run.id.slice(0, 8)}…</td>
                    <td className="py-2">
                      <span
                        className={`px-2 py-1 rounded-full text-xs ${
                          statusStyles[run.status] || 'bg-gray-100 text-muted-foreground'
                        }`}
                      >
                        {statusLabels[run.status]}
                      </span>
                    </td>
                    <td className="py-2 font-mono text-xs text-muted-foreground">{run.site_id}</td>
                    <td className="py-2 text-right">
                      {run.duration_ms
                        ? run.duration_ms > 1000
                          ? `${(run.duration_ms / 1000).toFixed(1)}s`
                          : `${run.duration_ms}ms`
                        : '-'}
                    </td>
                  </tr>
                ))}
                {runs.length === 0 && (
                  <tr>
                    <td colSpan={4} className="py-4 text-center text-muted-foreground text-sm">
                      暂无运行记录
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>

        <div className="bg-card border border-border rounded-lg p-4">
          <h2 className="text-lg font-semibold mb-3">计划快照</h2>
          <div className="space-y-3 max-h-[260px] overflow-y-auto pr-1">
            {plans.map((plan) => (
              <div key={plan.id} className="border border-slate-200 rounded-lg p-3">
                <div className="flex items-center justify-between">
                  <div>
                    <p className="font-medium">{plan.name}</p>
                    <p className="text-xs text-muted-foreground">v{plan.version}</p>
                  </div>
                  <span
                    className={`px-2 py-1 rounded-full text-xs ${
                      plan.status === 'published'
                        ? 'bg-green-100 text-green-700'
                        : plan.status === 'draft'
                          ? 'bg-yellow-100 text-yellow-700'
                          : 'bg-gray-100 text-muted-foreground'
                    }`}
                  >
                    {plan.status}
                  </span>
                </div>
                {plan.description && (
                  <p className="text-xs text-muted-foreground mt-2">{plan.description}</p>
                )}
              </div>
            ))}
            {plans.length === 0 && (
              <p className="text-sm text-muted-foreground">暂无计划数据</p>
            )}
          </div>
        </div>
      </div>

      <div className="bg-card border border-border rounded-lg p-4">
        <h2 className="text-lg font-semibold mb-3">神祇健康</h2>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          {agents.slice(0, 6).map((agent) => (
            <div
              key={agent.id}
              className="border border-slate-200 rounded-lg p-3 flex flex-col space-y-1"
            >
              <p className="font-medium text-sm">{agent.name || agent.agent_id}</p>
              <p className="text-xs text-muted-foreground">
                模块 {agent.module} · v{agent.version}
              </p>
              <p className="text-xs text-muted-foreground">状态：{agent.status}</p>
            </div>
          ))}
          {agents.length === 0 && <p className="text-sm text-muted-foreground">还没有神祇注册</p>}
        </div>
      </div>
    </div>
  );
}
