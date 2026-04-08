/**
 * 运行详情页面
 * 显示基本信息、事件时间线、实时 SSE + 指数退避重连 + 轮询回退
 */
'use client';

import React, { useState, useEffect, useRef, useMemo, useCallback } from 'react';
import { useRouter, useParams } from 'next/navigation';
import { getRun, getRunEvents, getRunEventsStreamUrl, retryRun } from '@/lib/api/engine/endpoints';
import type { RunRead, RunEventRead } from '@/lib/api/engine/types';
import { EngineError } from '@/lib/api/engine/endpoints';
import { showErrorToast, showWarningToast, showSuccessToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Switch } from '@/components/ui/switch';
import { fetchSSE, exponentialBackoff } from '@/lib/sse/fetchSSE';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/Dialog';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { listApprovals, type Approval } from '@/lib/api/engine/approvals';
import { listComplianceReports, type ComplianceReport } from '@/lib/api/engine/complianceReports';

function normalizeNumber(value: unknown): number | null {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return value;
  }
  if (typeof value === 'string' && value.trim().length > 0) {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) {
      return parsed;
    }
  }
  return null;
}

function formatCurrency(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return '—';
  }
  const decimals = Math.abs(value) < 0.01 ? 4 : Math.abs(value) < 1 ? 3 : 2;
  return `$${value.toFixed(decimals)}`;
}

function formatTokens(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return '—';
  }
  if (value >= 1000) {
    return `${(value / 1000).toFixed(1)}K`;
  }
  return `${Math.round(value)}`;
}

function formatLatency(value: number | null | undefined): string {
  if (value === null || value === undefined) {
    return '—';
  }
  return value > 1000 ? `${(value / 1000).toFixed(1)}s` : `${Math.round(value)}ms`;
}

function formatJsonBlock(value?: Record<string, any> | null): string {
  if (!value) {
    return '无数据';
  }
  if (typeof value === 'object' && Object.keys(value).length === 0) {
    return '无数据';
  }
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

export default function RunDetailPage() {
  const router = useRouter();
  const params = useParams();
  const id = params.id as string;

  const [run, setRun] = useState<RunRead | null>(null);
  const [events, setEvents] = useState<RunEventRead[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [expandedEventIds, setExpandedEventIds] = useState<Set<string>>(new Set());

  // SSE 相关状态
  const [useSSE, setUseSSE] = useState(true); // 默认启用 SSE
  const [sseConnected, setSSEConnected] = useState(false);
  const [sseError, setSSEError] = useState<string | null>(null);

  // 轮询相关
  const pollIntervalRef = useRef<NodeJS.Timeout | null>(null);

  // SSE 重连相关
  const sseRetryCountRef = useRef(0);
  const sseRetryTimeoutRef = useRef<NodeJS.Timeout | null>(null);
  const sseAbortControllerRef = useRef<AbortController | null>(null);
  const maxSSERetries = 5;
  
  // Retry Logic
  const [retryDialogOpen, setRetryDialogOpen] = useState(false);
  const [retryNodeId, setRetryNodeId] = useState('');
  const [isRetrying, setIsRetrying] = useState(false);
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [approvalsLoading, setApprovalsLoading] = useState(true);
  const [complianceReports, setComplianceReports] = useState<ComplianceReport[]>([]);
  const [complianceLoading, setComplianceLoading] = useState(true);

  useEffect(() => {
    setExpandedEventIds((prev) => {
      const validIds = new Set(events.map((event) => event.id));
      const next = new Set<string>();
      let changed = false;
      prev.forEach((id) => {
        if (validIds.has(id)) {
          next.add(id);
        } else {
          changed = true;
        }
      });
      if (!changed && next.size === prev.size) {
        return prev;
      }
      return next;
    });
  }, [events]);

  const toggleEventExpansion = useCallback((eventId: string) => {
    setExpandedEventIds((prev) => {
      const next = new Set(prev);
      if (next.has(eventId)) {
        next.delete(eventId);
      } else {
        next.add(eventId);
      }
      return next;
    });
  }, []);

  const handleExpandAllEvents = useCallback(() => {
    setExpandedEventIds(new Set(events.map((event) => event.id)));
  }, [events]);

  const handleCollapseAllEvents = useCallback(() => {
    setExpandedEventIds(new Set());
  }, []);

  /**
   * 计算运行时长
   */
  function calculateDuration(runData: RunRead): string {
    if (runData.duration_ms) {
      return runData.duration_ms > 1000
        ? `${(runData.duration_ms / 1000).toFixed(1)}s`
        : `${runData.duration_ms}ms`;
    }

    if (runData.updated_at) {
      const duration = new Date(runData.updated_at).getTime() - new Date(runData.created_at).getTime();
      return duration > 1000
        ? `${(duration / 1000).toFixed(1)}s`
        : `${duration}ms`;
    }

    return '-';
  }

  const lastFailedNodeId = useMemo(() => {
    for (let i = events.length - 1; i >= 0; i -= 1) {
      const evt = events[i];
      if (evt.event_type === 'node_failed' && evt.node_id) {
        return evt.node_id;
      }
    }
    return run?.error?.step_id || null;
  }, [events, run]);

  useEffect(() => {
    if (run?.status === 'failed' && !retryNodeId) {
      const candidate = run.error?.step_id || lastFailedNodeId || '';
      if (candidate) {
        setRetryNodeId(candidate);
      }
    }
  }, [run, lastFailedNodeId, retryNodeId]);

  const fetchApprovalsForRun = useCallback(async () => {
    setApprovalsLoading(true);
    try {
      const rows = await listApprovals({ run_id: id, limit: 50 });
      setApprovals(rows);
    } catch {
      // 静默处理，UI 会显示空列表
      setApprovals([]);
    } finally {
      setApprovalsLoading(false);
    }
  }, [id]);

  const fetchComplianceReports = useCallback(async () => {
    setComplianceLoading(true);
    try {
      const rows = await listComplianceReports({ run_id: id, limit: 50 });
      setComplianceReports(rows);
    } catch {
      // 静默处理，UI 会显示空列表
      setComplianceReports([]);
    } finally {
      setComplianceLoading(false);
    }
  }, [id]);

  /**
   * 获取运行详情和事件
   */
  async function fetchRunDetails() {
    try {
      const runData = await getRun(id);
      setRun(runData);

      const eventsData = await getRunEvents(id);
      // 按时间戳升序排列
      const sorted = eventsData.sort((a, b) =>
        new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
      );
      setEvents(sorted);
      fetchApprovalsForRun();

      if (runData.status === 'failed') {
        const latestNodeFailure = [...sorted]
          .reverse()
          .find((evt) => evt.event_type === 'node_failed' && evt.node_id)?.node_id;
        const candidate = runData.error?.step_id || latestNodeFailure;
        if (candidate) {
          setRetryNodeId(candidate);
        }
      }
      
      setError(null);
    } catch (err) {
      if (err instanceof EngineError) {
        setError(`${err.code}: ${err.message}`);
      } else {
        setError(String(err));
      }
      showErrorToast(err, '加载运行详情失败');
    } finally {
      setIsLoading(false);
    }
  }

  /**
   * 检查运行是否处于活跃状态
   */
  function isRunActive(runData: RunRead | null): boolean {
    return runData ? (runData.status === 'pending' || runData.status === 'running') : false;
  }

  /**
   * 处理 SSE 事件消息
   */
  function handleSSEMessage(frame: { event?: string; data: string }) {
    if (!frame.data || frame.data.trim().length === 0) {
      return;
    }

    if (frame.event && frame.event !== 'run_event') {
      if (frame.event === 'error') {
        try {
          const payload = JSON.parse(frame.data) as { message?: string };
          const message = payload?.message ?? 'SSE 事件错误';
          setSSEError(message);
          showWarningToast('SSE 事件错误', message);
        } catch {
          setSSEError('SSE 事件错误');
          showWarningToast('SSE 事件错误', '事件流返回错误，请稍后重试');
        }
      }
      return;
    }

    try {
      // 尝试解析 JSON 事件数据
      const eventData = JSON.parse(frame.data) as RunEventRead;

      // 添加到事件列表（去重：如果已存在则不添加）
      setEvents((prevEvents) => {
        const exists = prevEvents.some((e) => e.id === eventData.id);
        if (exists) {
          return prevEvents;
        }

        // 按时间戳升序排列
        const updated = [...prevEvents, eventData];
        return updated.sort((a, b) =>
          new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
        );
      });

      // 更新 run 状态（从事件中推断或立即获取）
      // 如果事件包含状态信息，优先使用；否则后续通过轮询获取
      setRun((prevRun) => {
        if (!prevRun) return null;
        // 保持当前 run，让轮询或后续事件更新状态
        return prevRun;
      });

      // 清除 SSE 错误标志
      setSSEError(null);

      if (
        (eventData.event_type && eventData.event_type.startsWith('approval_')) ||
        (eventData.event_type === 'node_completed' && (eventData as any)?.payload?.status)
      ) {
        fetchApprovalsForRun();
      }
    } catch {
      // SSE 事件解析失败，忽略这条消息继续处理后续事件
    }
  }

  /**
   * 启动 SSE 连接（含重连逻辑）
   */
  async function startSSE() {
    // 如果禁用 SSE，不启动
    if (!useSSE) return;

    // 如果已连接，不重复启动
    if (sseConnected) return;

    // 如果 run 不活跃，不启动 SSE（由轮询维护）
    if (!isRunActive(run)) return;

    // 取消之前的重试超时
    if (sseRetryTimeoutRef.current) {
      clearTimeout(sseRetryTimeoutRef.current);
      sseRetryTimeoutRef.current = null;
    }

    // 创建新的 AbortController
    const abortController = new AbortController();
    sseAbortControllerRef.current = abortController;

    const url = getRunEventsStreamUrl(id);
    const token = typeof window !== 'undefined' ? localStorage.getItem('admin_token') : null;

    try {
      setSSEConnected(true);
      setSSEError(null);

      await fetchSSE(url, {
        method: 'GET',
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        signal: abortController.signal,
        sentryName: 'sse.runs.trace',
        onOpen: () => {
          // SSE 连接成功，重置重试计数
          sseRetryCountRef.current = 0;
          setSSEConnected(true);
        },
        onMessage: handleSSEMessage,
        onError: (err) => {
          // 连接失败，触发重连逻辑
          handleSSEError(err);
        },
      });
    } catch (err) {
      if (err instanceof Error && err.name !== 'AbortError') {
        handleSSEError(err);
      }
    } finally {
      setSSEConnected(false);
      sseAbortControllerRef.current = null;
    }
  }

  /**
   * 处理 SSE 错误并进行指数退避重连
   */
  function handleSSEError(err: Error) {
    setSSEConnected(false);
    setSSEError(err.message);

    // 如果已超过重试次数限制，降级为轮询
    if (sseRetryCountRef.current >= maxSSERetries) {
      showWarningToast('SSE 连接失败', '已降级为轮询模式');
      setUseSSE(false);
      return;
    }

    // 计算指数退避延迟
    const delayMs = exponentialBackoff(sseRetryCountRef.current);
    sseRetryCountRef.current += 1;

    // 调度重连
    sseRetryTimeoutRef.current = setTimeout(() => {
      if (isRunActive(run) && useSSE) {
        startSSE();
      }
    }, delayMs);
  }

  /**
   * 停止 SSE 连接
   */
  function stopSSE() {
    if (sseAbortControllerRef.current) {
      sseAbortControllerRef.current.abort();
      sseAbortControllerRef.current = null;
    }

    if (sseRetryTimeoutRef.current) {
      clearTimeout(sseRetryTimeoutRef.current);
      sseRetryTimeoutRef.current = null;
    }

    setSSEConnected(false);
    setSSEError(null);
    sseRetryCountRef.current = 0;
  }
  
  const openRetryDialog = (nodeId?: string) => {
    if (nodeId) {
      setRetryNodeId(nodeId);
    } else if (!retryNodeId) {
      const fallbackNode = run?.error?.step_id || lastFailedNodeId || '';
      setRetryNodeId(fallbackNode);
    }
    setRetryDialogOpen(true);
  };

  async function handleRetry() {
    if (!run) return;
    setIsRetrying(true);
    try {
      const newRun = await retryRun(run.id, { from_node: retryNodeId || undefined });
      showSuccessToast('已触发重试');
      setRetryDialogOpen(false);
      // Navigate to new run or refresh current if ID is same (unlikely for new run, but possible for in-place retry if supported)
      if (newRun.id !== run.id) {
          router.push(`/runs/${newRun.id}`);
      } else {
          fetchRunDetails();
      }
    } catch (error) {
       showErrorToast(error, '重试失败');
    } finally {
      setIsRetrying(false);
    }
  }

  /**
   * 初始加载：获取运行详情和事件
   */
  useEffect(() => {
    fetchRunDetails();
    fetchApprovalsForRun();
    fetchComplianceReports();
  }, [id, fetchApprovalsForRun, fetchComplianceReports]);

  /**
   * SSE 管理逻辑：当 run 活跃且 useSSE 启用时连接；否则停止
   */
  useEffect(() => {
    if (isRunActive(run) && useSSE) {
      // 启动 SSE
      startSSE();
    } else {
      // 停止 SSE
      stopSSE();
    }

    return () => {
      // 卸载时清理
      stopSSE();
    };
  }, [run?.status, useSSE, id]);

  /**
   * 轮询逻辑：当 run 状态为 pending 或 running，且 SSE 未连接时启动轮询
   * 当 SSE 连接时，禁用轮询（SSE 已完成重担）
   * 当状态变为终止态时自动停止轮询
   */
  useEffect(() => {
    // 只有在 run 存在、状态为 pending 或 running、且 SSE 未连接时才启动轮询
    if (!run || (run.status !== 'pending' && run.status !== 'running') || sseConnected) {
      // 如果之前有轮询在运行，先清理
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
        pollIntervalRef.current = null;
      }
      return;
    }

    // 启动轮询
    pollIntervalRef.current = setInterval(async () => {
      try {
        const updatedRun = await getRun(id);
        setRun(updatedRun);

        // 如果状态已结束，轮询逻辑的下一轮 useEffect 会自动清理
        // 同时立即获取最新的事件
        if (updatedRun.status !== 'pending' && updatedRun.status !== 'running') {
          const eventsData = await getRunEvents(id);
          const sorted = eventsData.sort((a, b) =>
            new Date(a.timestamp).getTime() - new Date(b.timestamp).getTime()
          );
          setEvents(sorted);
        }
      } catch {
        // 轮询出错，静默处理，下一轮会重试
      }
    }, 3000); // 3 秒间隔

    // 清理函数：卸载或依赖变化时清除轮询
    return () => {
      if (pollIntervalRef.current) {
        clearInterval(pollIntervalRef.current);
        pollIntervalRef.current = null;
      }
    };
  }, [run?.status, id, sseConnected]);

  /**
   * 获取状态颜色样式
   */
  function getStatusStyles(status: string): string {
    const statusMap: Record<string, string> = {
      pending: 'bg-yellow-100 text-yellow-800',
      running: 'bg-blue-100 text-blue-800',
      completed: 'bg-green-100 text-green-800',
      failed: 'bg-red-100 text-red-800',
      canceled: 'bg-gray-100 text-muted-foreground',
      paused: 'bg-amber-100 text-amber-800',
      cancel_requested: 'bg-orange-100 text-orange-700',
    };
    return statusMap[status] || 'bg-gray-100 text-muted-foreground';
  }

  function getApprovalStatusStyles(status: string): string {
    const map: Record<string, string> = {
      pending: 'bg-amber-100 text-amber-800',
      approved: 'bg-green-100 text-green-800',
      rejected: 'bg-red-100 text-red-800',
      revision_requested: 'bg-purple-100 text-purple-800',
    };
    return map[status] || 'bg-gray-100 text-muted-foreground';
  }

  function formatDateTime(value?: string | null): string {
    if (!value) return '—';
    return new Date(value).toLocaleString('zh-CN');
  }

  function getComplianceStatusBadge(report: ComplianceReport): {
    label: string;
    className: string;
  } {
    if (!report.is_compliant) {
      return { label: '阻断', className: 'bg-red-100 text-red-800' };
    }
    const violations = report.violations?.length ?? 0;
    if (violations > 0) {
      return { label: '警告', className: 'bg-amber-100 text-amber-800' };
    }
    return { label: '通过', className: 'bg-green-100 text-green-800' };
  }

  if (isLoading) {
    return (
      <div className="p-8">
        <div className="flex items-center mb-6">
          <Button variant="outline" onClick={() => router.back()} className="mr-4">
            返回
          </Button>
          <h1 className="text-3xl font-bold">运行详情</h1>
        </div>
        <div className="text-muted-foreground">加载中...</div>
      </div>
    );
  }

  if (error || !run) {
    return (
      <div className="p-8">
        <div className="flex items-center mb-6">
          <Button variant="outline" onClick={() => router.back()} className="mr-4">
            返回
          </Button>
          <h1 className="text-3xl font-bold">运行详情</h1>
        </div>
        <div className="bg-red-50 border border-red-200 p-4 rounded text-red-800">
          {error ? `错误：${error}` : '未找到运行数据'}
        </div>
      </div>
    );
  }

  return (
    <div className="p-8">
      {/* 页面头部 */}
      <div className="flex items-center justify-between mb-6">
        <div className="flex items-center">
          <Button variant="outline" onClick={() => router.back()} className="mr-4">
            返回
          </Button>
          <div>
            <h1 className="text-3xl font-bold">运行详情</h1>
            <p className="text-sm text-muted-foreground mt-1">ID: {run.id}</p>
          </div>
        </div>
        <div className="flex gap-2 items-center">
          {/* SSE 状态指示器 */}
          {useSSE && (
            <div className="text-sm">
              {sseConnected ? (
                <span className="flex items-center gap-1 text-green-600">
                  <span className="w-2 h-2 bg-green-600 rounded-full animate-pulse"></span>
                  SSE 已连接
                </span>
              ) : sseError ? (
                <span className="flex items-center gap-1 text-orange-600">
                  <span className="w-2 h-2 bg-orange-600"></span>
                  SSE 重连中...
                </span>
              ) : (
                <span className="flex items-center gap-1 text-muted-foreground">
                  <span className="w-2 h-2 bg-gray-600"></span>
                  SSE 连接中...
                </span>
              )}
            </div>
          )}
          <Button variant="outline" onClick={fetchRunDetails}>
            刷新
          </Button>
          {run.status === 'failed' && (
            <Button
              variant="default"
              onClick={() => openRetryDialog()}
              className="bg-red-600 hover:bg-red-700"
            >
              从失败节点重试
            </Button>
          )}
        </div>
      </div>

      {/* SSE 控制开关 */}
      <div className="bg-card border border-border rounded-lg shadow p-4 mb-4 flex items-center space-x-2">
        <Switch checked={useSSE} onCheckedChange={setUseSSE} />
        <span className="text-sm">启用实时（SSE）</span>
        {sseError && !useSSE && (
          <span className="text-xs text-orange-600 ml-4">已降级为轮询模式</span>
        )}
      </div>

      {/* 基本信息卡片 */}
      <div className="bg-card border border-border rounded-lg shadow p-6 mb-6">
        <h2 className="text-xl font-bold mb-4">基本信息</h2>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <p className="text-sm text-muted-foreground">状态</p>
            <p>
              <span 
                data-testid="run-status"
                className={`px-3 py-1 rounded text-sm font-medium ${getStatusStyles(run.status)}`}
              >
                {run.status}
              </span>
            </p>
          </div>
          <div>
            <p className="text-sm text-muted-foreground">站点</p>
            <p className="font-mono text-sm">{run.site_id}</p>
          </div>
          <div>
            <p className="text-sm text-muted-foreground">计划</p>
            <p className="font-mono text-sm">{run.plan_id}</p>
          </div>
          <div>
            <p className="text-sm text-muted-foreground">时长</p>
            <p className="font-mono text-sm">{calculateDuration(run)}</p>
          </div>
          <div>
            <p className="text-sm text-muted-foreground">创建时间</p>
            <p className="text-sm">{new Date(run.created_at).toLocaleString('zh-CN')}</p>
          </div>
          {run.updated_at && (
            <div>
              <p className="text-sm text-muted-foreground">更新时间</p>
              <p className="text-sm">{new Date(run.updated_at).toLocaleString('zh-CN')}</p>
            </div>
          )}
        </div>
      </div>

      {/* 指标概览 */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4 mb-6">
        <div className="bg-card border border-border rounded-lg shadow p-4">
          <p className="text-xs text-muted-foreground mb-1">总成本 (USD)</p>
          <p className="text-2xl font-semibold text-slate-800">
            {formatCurrency(normalizeNumber(run.metrics?.total_cost_usd))}
          </p>
        </div>
        <div className="bg-card border border-border rounded-lg shadow p-4">
          <p className="text-xs text-muted-foreground mb-1">消耗 Tokens</p>
          <p className="text-2xl font-semibold text-slate-800">
            {formatTokens(normalizeNumber(run.metrics?.total_tokens))}
          </p>
        </div>
        <div className="bg-card border border-border rounded-lg shadow p-4">
          <p className="text-xs text-muted-foreground mb-1">执行耗时</p>
          <p className="text-2xl font-semibold text-slate-800">
            {formatLatency(
              normalizeNumber(run.metrics?.latency_ms) ?? normalizeNumber(run.duration_ms)
            )}
          </p>
        </div>
      </div>

      {/* 输入输出 */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 mb-6">
        <div className="bg-card border border-border rounded-lg shadow p-4">
          <div className="flex items-center justify-between mb-2">
            <h2 className="text-lg font-semibold">初始输入</h2>
            <span className="text-xs text-muted-foreground">initial_input</span>
          </div>
          <pre className="text-xs bg-slate-900 text-slate-100 rounded p-3 max-h-72 overflow-auto">
            {formatJsonBlock(run.initial_input)}
          </pre>
      </div>
      <div className="bg-card border border-border rounded-lg shadow p-4" data-testid="output-panel">
        <div className="flex items-center justify-between mb-2">
          <h2 className="text-lg font-semibold">最终输出</h2>
          <span className="text-xs text-muted-foreground">final_output</span>
        </div>
        <pre className="text-xs bg-slate-900 text-slate-100 rounded p-3 max-h-72 overflow-auto">
          {formatJsonBlock(run.final_output)}
        </pre>
      </div>
    </div>

      {/* 审核节点 */}
      <div className="bg-card border border-border rounded-lg shadow p-6 mb-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-xl font-bold">人工审核节点</h2>
            <p className="text-sm text-muted-foreground">展示当前 Run 的审批请求及状态</p>
          </div>
          <Button variant="outline" onClick={() => router.push('/approvals')}>
            打开审核工作台
          </Button>
        </div>
        {approvalsLoading ? (
          <div className="text-sm text-muted-foreground">正在加载审核数据...</div>
        ) : approvals.length === 0 ? (
          <div className="text-sm text-muted-foreground">当前运行未触发人工审核</div>
        ) : (
          <div className="space-y-4">
            {approvals.map((approval) => (
              <div key={approval.id} className="border rounded-lg p-4 space-y-2">
                <div className="flex items-start justify-between gap-4">
                  <div>
                    <p className="text-base font-semibold text-slate-900">
                      {approval.title || '人工审核'}
                    </p>
                    <p className="text-xs text-muted-foreground font-mono">{approval.step_id}</p>
                  </div>
                  <span
                    className={`px-3 py-1 rounded text-xs font-semibold ${getApprovalStatusStyles(approval.status)}`}
                  >
                    {approval.status}
                  </span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs text-muted-foreground">
                  <div>
                    <span className="text-muted-foreground">创建时间：</span>
                    {formatDateTime(approval.created_at)}
                  </div>
                  <div>
                    <span className="text-muted-foreground">超时：</span>
                    {approval.timeout_at ? formatDateTime(approval.timeout_at) : '—'}
                  </div>
                  <div>
                    <span className="text-muted-foreground">审核人：</span>
                    {approval.reviewers && approval.reviewers.length > 0
                      ? approval.reviewers.join(', ')
                      : '—'}
                  </div>
                </div>
                {approval.comment && (
                  <p className="text-xs text-muted-foreground">
                    <span className="text-muted-foreground">备注：</span>
                    {approval.comment}
                  </p>
                )}
                {approval.rejection_reason && (
                  <p className="text-xs text-red-600">
                    <span className="text-muted-foreground">拒绝原因：</span>
                    {approval.rejection_reason}
                  </p>
                )}
                {approval.revision_instructions && (
                  <p className="text-xs text-purple-700">
                    <span className="text-muted-foreground">修改说明：</span>
                    {approval.revision_instructions}
                  </p>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      {/* 合规报告 */}
      <div className="bg-card border border-border rounded-lg shadow p-6 mb-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h2 className="text-xl font-bold">合规报告</h2>
            <p className="text-sm text-muted-foreground">展示 run 在内容安全检查中的结果</p>
          </div>
        </div>
        {complianceLoading ? (
          <div className="text-sm text-muted-foreground">正在加载合规报告...</div>
        ) : complianceReports.length === 0 ? (
          <div className="text-sm text-muted-foreground">尚未生成合规报告</div>
        ) : (
          <div className="space-y-4">
            {complianceReports.map((report) => {
              const badge = getComplianceStatusBadge(report);
              return (
                <div key={report.id} className="border rounded-lg p-4 space-y-2">
                  <div className="flex items-start justify-between gap-4">
                    <div>
                      <p className="text-base font-semibold text-slate-900">Compliance Report</p>
                      <p className="text-xs text-muted-foreground font-mono">{report.id}</p>
                    </div>
                    <span className={`px-3 py-1 rounded text-xs font-semibold ${badge.className}`}>
                      {badge.label}
                    </span>
                  </div>
                  <div className="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs text-muted-foreground">
                    <div>
                      <span className="text-muted-foreground">检查时间：</span>
                      {formatDateTime(report.checked_at)}
                    </div>
                    <div>
                      <span className="text-muted-foreground">风险得分：</span>
                      {report.risk_score != null ? report.risk_score.toFixed(1) : '—'}
                    </div>
                    <div>
                      <span className="text-muted-foreground">版本：</span>
                      {report.checker_version || '—'}
                    </div>
                  </div>
                  <p className="text-xs text-muted-foreground">
                    <span className="text-muted-foreground">摘要：</span>
                    {report.summary || '—'}
                  </p>
                  {report.violations && report.violations.length > 0 && (
                    <div className="bg-slate-50 border border-slate-200 rounded p-2 text-xs text-gray-700">
                      <p className="font-semibold mb-1">命中的规则</p>
                      <ul className="list-disc pl-4 space-y-1">
                        {report.violations.map((v, idx) => (
                          <li key={`${report.id}-${idx}`}>
                            {v.word || v.pattern || '未知词'}
                            {v.category ? ` · ${v.category}` : ''}
                            {v.action ? ` · ${v.action}` : ''}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>

      {run.error && (
        <div className="bg-card border border-border rounded-lg shadow p-4 mb-6">
          <div className="flex items-center justify-between mb-2">
            <h2 className="text-lg font-semibold text-red-600">错误详情</h2>
            <span className="text-xs text-muted-foreground">error</span>
          </div>
          <pre className="text-xs bg-red-950 text-red-100 rounded p-3 max-h-72 overflow-auto">
            {formatJsonBlock(run.error)}
          </pre>
        </div>
      )}

      {/* 事件时间线 */}
      <div className="bg-card border border-border rounded-lg shadow p-6" data-testid="trace-timeline">
        <div className="flex items-center justify-between mb-4">
          <h2 className="text-xl font-bold">事件时间线</h2>
          <div className="flex items-center gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={handleExpandAllEvents}
              disabled={events.length === 0 || expandedEventIds.size === events.length}
            >
              全部展开
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={handleCollapseAllEvents}
              disabled={expandedEventIds.size === 0}
            >
              全部收起
            </Button>
          </div>
        </div>

        {events.length === 0 ? (
          <div className="text-center text-muted-foreground py-8">
            暂无事件
          </div>
        ) : (
          <div className="space-y-4">
            {events.map((event, index) => (
              <div key={event.id} className="border rounded-lg overflow-hidden" data-testid="trace-event">
                {/* 时间线条目头 */}
                <div
                  className="bg-gray-50 p-4 cursor-pointer hover:bg-gray-100 flex items-center justify-between"
                  onClick={() => toggleEventExpansion(event.id)}
                >
                  <div className="flex items-center flex-1">
                    <div className="flex items-center gap-4 flex-1">
                      <span className="text-sm font-medium text-muted-foreground w-12">
                        #{index + 1}
                      </span>
                      <span className="text-sm text-muted-foreground">
                        {new Date(event.timestamp).toLocaleString('zh-CN')}
                      </span>
                      <span className="font-mono text-sm bg-blue-100 text-blue-800 px-2 py-1 rounded">
                        {event.event_type}
                      </span>
                      {event.agent && (
                        <span className="text-sm text-gray-700">
                          Agent: <span className="font-mono">{event.agent}</span>
                        </span>
                      )}
                      {event.node && (
                        <span className="text-sm text-gray-700">
                          Node: <span className="font-mono">{event.node}</span>
                        </span>
                      )}
                      {event.node_id && (
                        <span className="text-sm text-gray-700">
                          NodeID: <span className="font-mono">{event.node_id}</span>
                        </span>
                      )}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {event.event_type === 'node_failed' && event.node_id && run.status === 'failed' && (
                      <Button
                        variant="outline"
                        size="sm"
                        onClick={(e: React.MouseEvent) => {
                          e.preventDefault();
                          e.stopPropagation();
                          openRetryDialog(event.node_id || undefined);
                        }}
                      >
                        从此节点重试
                      </Button>
                    )}
                    <span className="text-gray-400 ml-2">
                      {expandedEventIds.has(event.id) ? '▼' : '▶'}
                    </span>
                  </div>
                </div>

                {/* 展开内容：JSON payload */}
                {expandedEventIds.has(event.id) && event.payload && (
                  <div className="bg-gray-900 text-gray-100 p-4 border-t">
                    <p className="text-xs text-gray-400 mb-2">Payload:</p>
                    <pre className="text-xs overflow-auto max-h-96 font-mono">
                      {JSON.stringify(event.payload, null, 2)}
                    </pre>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
      
      {/* Retry Dialog */}
      <Dialog open={retryDialogOpen} onOpenChange={setRetryDialogOpen}>
        <DialogContent>
            <DialogHeader>
                <DialogTitle>从失败节点重试</DialogTitle>
            </DialogHeader>
            <div className="py-4 space-y-4">
                <p className="text-sm text-muted-foreground">
                    这将创建一个新的 Run，复用之前的成功状态，从指定节点开始继续执行。
                </p>
                <div className="space-y-2">
                    <Label>起始节点 ID (可选)</Label>
                    <Input 
                        value={retryNodeId} 
                        onChange={(e) => setRetryNodeId(e.target.value)} 
                        placeholder="e.g. step_1"
                    />
                    <p className="text-xs text-muted-foreground">留空则自动从记录的失败节点开始，或从头开始。</p>
                </div>
            </div>
            <DialogFooter>
                <Button variant="secondary" onClick={() => setRetryDialogOpen(false)}>取消</Button>
                <Button onClick={handleRetry} disabled={isRetrying}>{isRetrying ? '提交中...' : '确认重试'}</Button>
            </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
