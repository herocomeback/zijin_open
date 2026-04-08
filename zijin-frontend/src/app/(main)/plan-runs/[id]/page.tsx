/**
 * Plan Run 详情页面（基于 plan_runs 新表）
 * 展示运行详情、事件流、SSE 实时更新
 */
'use client';

import React, { useState, useEffect, useRef } from 'react';
import { useRouter, useParams } from 'next/navigation';
import { planRunsApi } from '@/lib/api/plan-runs/client';
import type { PlanRunRead, PlanRunEventRead, PlanRunSummary } from '@/lib/api/plan-runs/types';
import { showErrorToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { ArrowLeftIcon } from '@radix-ui/react-icons';
import Link from 'next/link';

export default function PlanRunDetailPage() {
  const router = useRouter();
  const params = useParams();
  const runId = params.id as string;

  const [run, setRun] = useState<PlanRunRead | null>(null);
  const [events, setEvents] = useState<PlanRunEventRead[]>([]);
  const [summary, setSummary] = useState<PlanRunSummary | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);

  const eventSourceRef = useRef<EventSource | null>(null);
  const pollingRef = useRef<NodeJS.Timeout>();

  useEffect(() => {
    async function loadData() {
      try {
        setIsLoading(true);
        const [runData, eventsData, summaryData] = await Promise.all([
          planRunsApi.get(runId),
          planRunsApi.getEvents(runId),
          planRunsApi.getSummary(runId).catch(() => null),
        ]);
        setRun(runData);
        setEvents(eventsData);
        setSummary(summaryData);
      } catch (err: any) {
        setError(err.message || '加载失败');
        showErrorToast(err, 'Failed to load plan run');
      } finally {
        setIsLoading(false);
      }
    }
    loadData();
  }, [runId]);

  // SSE 事件流
  useEffect(() => {
    if (!run || run.status === 'completed' || run.status === 'failed' || run.status === 'canceled') {
      return;
    }

    setIsStreaming(true);
    const eventSource = planRunsApi.streamEvents(runId);
    eventSourceRef.current = eventSource;

    eventSource.onmessage = (e) => {
      try {
        const event: PlanRunEventRead = JSON.parse(e.data);
        setEvents((prev) => {
          const exists = prev.find((evt) => evt.id === event.id);
          if (exists) return prev;
          return [...prev, event].sort((a, b) => new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime());
        });
      } catch (err) {
        console.error('Failed to parse SSE event:', err);
      }
    };

    eventSource.onerror = () => {
      setIsStreaming(false);
      eventSource.close();
    };

    return () => {
      eventSource.close();
      if (pollingRef.current) clearInterval(pollingRef.current);
    };
  }, [runId, run?.status]);

  // 轮询更新（当 SSE 不可用时）
  useEffect(() => {
    if (!run || run.status === 'completed' || run.status === 'failed' || run.status === 'canceled') {
      return;
    }

    pollingRef.current = setInterval(async () => {
      try {
        const [runData, eventsData] = await Promise.all([
          planRunsApi.get(runId),
          planRunsApi.getEvents(runId),
        ]);
        setRun(runData);
        setEvents(eventsData);
      } catch (err) {
        console.error('Polling error:', err);
      }
    }, 5000);

    return () => {
      if (pollingRef.current) clearInterval(pollingRef.current);
    };
  }, [runId, run?.status]);

  const handleCancel = async () => {
    if (!run) return;
    try {
      await planRunsApi.cancel(runId);
      const updated = await planRunsApi.get(runId);
      setRun(updated);
    } catch (err: any) {
      showErrorToast(err, 'Failed to cancel plan run');
    }
  };

  function getStatusBadge(status: string) {
    const colors: Record<string, string> = {
      pending: 'bg-yellow-100 text-yellow-800',
      running: 'bg-blue-100 text-blue-800',
      completed: 'bg-green-100 text-green-800',
      failed: 'bg-red-100 text-red-800',
      canceled: 'bg-gray-100 text-gray-800',
    };
    return <Badge className={colors[status] || 'bg-gray-100 text-gray-800'}>{status}</Badge>;
  }

  if (isLoading) {
    return (
      <div className="container mx-auto py-6">
        <div>Loading...</div>
      </div>
    );
  }

  if (error || !run) {
    return (
      <div className="container mx-auto py-6">
        <div className="bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded">
          {error || 'Plan run not found'}
        </div>
        <Button onClick={() => router.push('/plan-runs')} className="mt-4">
          <ArrowLeftIcon className="mr-2" />
          返回列表
        </Button>
      </div>
    );
  }

  return (
    <div className="container mx-auto py-6 space-y-6">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-4">
          <Button variant="ghost" onClick={() => router.push('/plan-runs')}>
            <ArrowLeftIcon className="mr-2" />
            返回
          </Button>
          <div>
            <h1 className="text-2xl font-bold">Plan Run: {run.thread_id.slice(0, 16)}...</h1>
            <p className="text-sm text-gray-500">ID: {run.id}</p>
          </div>
        </div>
        {run.status === 'pending' || run.status === 'running' ? (
          <Button onClick={handleCancel} variant="destructive">
            取消运行
          </Button>
        ) : null}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">状态</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="flex items-center gap-2">
              {getStatusBadge(run.status)}
              {isStreaming && <Badge className="bg-green-100 text-green-800">实时</Badge>}
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">执行时长</CardTitle>
          </CardHeader>
          <CardContent>
            {run.started_at && run.completed_at
              ? `${((new Date(run.completed_at).getTime() - new Date(run.started_at).getTime()) / 1000).toFixed(1)}s`
              : run.started_at
                ? '运行中...'
                : '-'}
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">成本</CardTitle>
          </CardHeader>
          <CardContent>
            {run.metrics?.total_cost_usd ?? run.total_cost_usd
              ? `$${Number(run.metrics?.total_cost_usd ?? run.total_cost_usd).toFixed(4)}`
              : '-'}
          </CardContent>
        </Card>
      </div>

      <Tabs defaultValue="events" className="space-y-4">
        <TabsList>
          <TabsTrigger value="events">事件流 ({events.length})</TabsTrigger>
          <TabsTrigger value="summary">摘要</TabsTrigger>
          <TabsTrigger value="input">输入数据</TabsTrigger>
          <TabsTrigger value="output">输出数据</TabsTrigger>
          <TabsTrigger value="metrics">指标</TabsTrigger>
        </TabsList>

        <TabsContent value="events" className="space-y-2">
          <Card>
            <CardHeader>
              <CardTitle>运行事件</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-2">
                {events.map((event) => (
                  <div key={event.id} className="border-l-2 border-blue-500 pl-4 py-2">
                    <div className="flex items-center justify-between">
                      <div className="font-medium">{event.event_type}</div>
                      <div className="text-sm text-gray-500">
                        {new Date(event.timestamp).toLocaleString('zh-CN')}
                      </div>
                    </div>
                    {event.node_id && <div className="text-sm text-gray-600">节点: {event.node_id}</div>}
                    {event.payload && (
                      <div className="mt-2">
                        <JsonViewer data={event.payload} />
                      </div>
                    )}
                  </div>
                ))}
                {events.length === 0 && <div className="text-gray-500">暂无事件</div>}
              </div>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="summary">
          <Card>
            <CardHeader>
              <CardTitle>运行摘要</CardTitle>
            </CardHeader>
            <CardContent>
              {summary ? <JsonViewer data={summary} /> : <div>加载中...</div>}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="input">
          <Card>
            <CardHeader>
              <CardTitle>输入数据</CardTitle>
            </CardHeader>
            <CardContent>
              {run.input_data ? <JsonViewer data={run.input_data} /> : <div>无输入数据</div>}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="output">
          <Card>
            <CardHeader>
              <CardTitle>输出数据</CardTitle>
            </CardHeader>
            <CardContent>
              {run.output_data ? <JsonViewer data={run.output_data} /> : <div>无输出数据</div>}
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="metrics">
          <Card>
            <CardHeader>
              <CardTitle>运行指标</CardTitle>
            </CardHeader>
            <CardContent>
              {run.metrics ? <JsonViewer data={run.metrics} /> : <div>无指标数据</div>}
            </CardContent>
          </Card>
        </TabsContent>
      </Tabs>
    </div>
  );
}

