/**
 * Plan-Architect 管理页面
 * 适配器节点、编排会话、Schema 兼容性规则
 */
'use client';

import React, { useState, useEffect } from 'react';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Label } from '@/components/ui/label';
import { Badge } from '@/components/ui/badge';
import { DataTable, type DataTableColumn } from '@/components/features/DataTable';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/Dialog';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { planArchitectApi } from '@/lib/api/plan-architect/client';
import type {
  AdapterNodeRead,
  PlanArchitectSessionRead,
  SchemaCompatibilityRuleRead,
  PlanArchitectSessionCreate,
} from '@/lib/api/plan-architect/types';
import { getCredentials } from '@/lib/api/gateway-admin/endpoints';
import type { CredentialMeta } from '@/lib/api/gateway-admin/types';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { EngineConfigSummary } from '@/components/features/platform-engines/EngineConfigSummary';
import { getEngineConfig } from '@/lib/api/platform-engine';
import { migrateCredentialStorage } from '@/lib/utils/migrate-credential-storage';
import Link from 'next/link';

export default function PlanArchitectPage() {
  const [adapterNodes, setAdapterNodes] = useState<AdapterNodeRead[]>([]);
  const [sessions, setSessions] = useState<PlanArchitectSessionRead[]>([]);
  const [schemaRules, setSchemaRules] = useState<SchemaCompatibilityRuleRead[]>([]);
  const [loading, setLoading] = useState(false);
  const [createSessionDialogOpen, setCreateSessionDialogOpen] = useState(false);
  const [newSessionRequest, setNewSessionRequest] = useState('');
  const [creatingSession, setCreatingSession] = useState(false);
  const [generatingSessionId, setGeneratingSessionId] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [credentials, setCredentials] = useState<CredentialMeta[]>([]);
  const [loadingCredentials, setLoadingCredentials] = useState(false);
  const [defaultCredentialId, setDefaultCredentialId] = useState<string>('');

  // 从数据库加载默认凭证（优先使用 decompose 阶段的配置），并执行凭证迁移
  useEffect(() => {
    async function init() {
      // 先加载数据库中的配置
      await loadEngineConfig();
      
      // 执行 localStorage 到数据库的凭证迁移
      try {
        const results = await migrateCredentialStorage();
        // 如果迁移成功，重新加载配置以确保状态同步
        if (results.length > 0) {
          // 迁移成功后，重新加载配置以获取最新的凭证 ID
          await loadEngineConfig();
        }
      } catch (err) {
        console.error('凭证迁移失败:', err);
      }
    }
    init();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    loadData();
    loadCredentials();
  }, []);

  async function loadEngineConfig() {
    try {
      // 优先使用 decompose 阶段的配置
      const config = await getEngineConfig('plan_architect_decompose');
      if (config.credential_id) {
        setDefaultCredentialId(config.credential_id);
      }
    } catch (err: any) {
      console.error('加载引擎配置失败:', err);
    }
  }

  async function loadCredentials() {
    setLoadingCredentials(true);
    try {
      const result = await getCredentials({ status: 'active' });
      setCredentials(result.items || []);
    } catch (err: any) {
      console.error('Failed to load credentials:', err);
    } finally {
      setLoadingCredentials(false);
    }
  }

  async function loadData() {
    setLoading(true);
    try {
      const [adaptersData, sessionsData, rulesData] = await Promise.all([
        planArchitectApi.listAdapterNodes(),
        planArchitectApi.listSessions({ limit: 20 }),
        planArchitectApi.listSchemaRules(),
      ]);
      setAdapterNodes(adaptersData);
      setSessions(sessionsData);
      setSchemaRules(rulesData);
    } catch (err: any) {
      showErrorToast(err, '加载失败');
    } finally {
      setLoading(false);
    }
  }

  async function handleCreateSession() {
    if (!newSessionRequest.trim()) {
      showErrorToast(new Error('请输入用户需求'), '用户需求不能为空');
      return;
    }
    setCreatingSession(true);
    try {
      const sessionData: PlanArchitectSessionCreate = {
        user_request: newSessionRequest,
        credential_id: defaultCredentialId || undefined,
      };
      const session = await planArchitectApi.createSession(sessionData);
      showSuccessToast('会话创建成功');
      setCreateSessionDialogOpen(false);
      setNewSessionRequest('');
      await loadData();
      // 跳转到会话详情页面，进入 4-stage 流程
      window.location.href = `/plan-architect/sessions/${session.id}`;
    } catch (err: any) {
      showErrorToast(err, '创建会话失败');
    } finally {
      setCreatingSession(false);
    }
  }


  async function handleGeneratePlan(sessionId: string) {
    setGeneratingSessionId(sessionId);
    setGenerating(true);
    try {
      await planArchitectApi.generatePlan(sessionId);
      showSuccessToast('Plan 生成成功');
      await loadData();
    } catch (err: any) {
      showErrorToast(err, '生成失败');
    } finally {
      setGenerating(false);
      setGeneratingSessionId(null);
    }
  }

  const adapterColumns: DataTableColumn<AdapterNodeRead>[] = [
    {
      key: 'key',
      header: 'Key',
      render: (row) => <span className="font-mono text-sm">{row.key}</span>,
    },
    {
      key: 'name',
      header: '名称',
      render: (row) => row.name,
    },
    {
      key: 'adapter_type',
      header: '类型',
      render: (row) => <Badge variant="outline">{row.adapter_type}</Badge>,
    },
    {
      key: 'is_active',
      header: '状态',
      render: (row) => (
        <Badge variant={row.is_active ? 'default' : 'secondary'}>
          {row.is_active ? '启用' : '禁用'}
        </Badge>
      ),
    },
    {
      key: 'is_builtin',
      header: '来源',
      render: (row) => (
        <Badge variant="outline">{row.is_builtin ? '内置' : '自定义'}</Badge>
      ),
    },
  ];

  const sessionColumns: DataTableColumn<PlanArchitectSessionRead>[] = [
    {
      key: 'id',
      header: 'ID',
      render: (row) => (
        <Link href={`/plan-architect/sessions/${row.id}`} className="text-blue-600 hover:underline font-mono text-xs">
          {row.id.slice(0, 8)}...
        </Link>
      ),
    },
    {
      key: 'user_request',
      header: '用户需求',
      render: (row) => (
        <div className="max-w-md truncate" title={row.user_request}>
          {row.user_request}
        </div>
      ),
    },
    {
      key: 'status',
      header: '状态',
      render: (row) => {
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
          <Badge className={statusColors[row.status] || 'bg-gray-100 text-gray-800'}>
            {row.status}
          </Badge>
        );
      },
    },
    {
      key: 'was_accepted',
      header: '接受状态',
      render: (row) => {
        if (row.was_accepted === null || row.was_accepted === undefined) return '-';
        return (
          <Badge variant={row.was_accepted ? 'default' : 'secondary'}>
            {row.was_accepted ? '已接受' : '未接受'}
          </Badge>
        );
      },
    },
    {
      key: 'total_cost_usd',
      header: '成本',
      render: (row) => (row.total_cost_usd ? `$${row.total_cost_usd.toFixed(4)}` : '-'),
    },
    {
      key: 'created_at',
      header: '创建时间',
      render: (row) => (row.created_at ? new Date(row.created_at).toLocaleString('zh-CN') : '-'),
    },
    {
      key: 'actions',
      header: '操作',
      render: (row) => (
        <div className="flex gap-2">
          {(row.status === 'created' || row.status === 'thinking') && (
            <Link href={`/plan-architect/sessions/${row.id}`}>
              <Button
                size="sm"
                variant="outline"
              >
                进入 4-stage 流程
              </Button>
            </Link>
          )}
        </div>
      ),
    },
  ];

  const ruleColumns: DataTableColumn<SchemaCompatibilityRuleRead>[] = [
    {
      key: 'source_type',
      header: '源类型',
      render: (row) => <span className="font-mono text-sm">{row.source_type}</span>,
    },
    {
      key: 'target_type',
      header: '目标类型',
      render: (row) => <span className="font-mono text-sm">{row.target_type}</span>,
    },
    {
      key: 'is_compatible',
      header: '兼容性',
      render: (row) => (
        <Badge variant={row.is_compatible ? 'default' : 'secondary'}>
          {row.is_compatible ? '兼容' : '不兼容'}
        </Badge>
      ),
    },
    {
      key: 'adapter_key',
      header: '适配器',
      render: (row) => row.adapter_key || '-',
    },
    {
      key: 'conversion_description',
      header: '转换说明',
      render: (row) => (
        <div className="max-w-md truncate" title={row.conversion_description || ''}>
          {row.conversion_description || '-'}
        </div>
      ),
    },
  ];

  return (
    <div className="container mx-auto py-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Plan-Architect 管理</h1>
          <p className="text-sm text-muted-foreground">适配器节点、编排会话、Schema 兼容性规则</p>
        </div>
        <div className="flex gap-2">
          <Button onClick={() => setCreateSessionDialogOpen(true)}>创建编排会话</Button>
        </div>
      </div>

      <Tabs defaultValue="sessions" className="space-y-4">
        <TabsList>
          <TabsTrigger value="sessions">编排会话 ({sessions.length})</TabsTrigger>
          <TabsTrigger value="adapters">适配器节点 ({adapterNodes.length})</TabsTrigger>
          <TabsTrigger value="rules">兼容性规则 ({schemaRules.length})</TabsTrigger>
          <TabsTrigger value="config">当前 LLM 配置</TabsTrigger>
        </TabsList>

        <TabsContent value="sessions">
          <Card>
            <CardHeader>
              <CardTitle>编排会话</CardTitle>
            </CardHeader>
            <CardContent>
              <DataTable
                data={sessions}
                columns={sessionColumns}
                loading={loading}
                emptyText="暂无会话"
                rowKey="id"
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="adapters">
          <Card>
            <CardHeader>
              <CardTitle>适配器节点</CardTitle>
            </CardHeader>
            <CardContent>
              <DataTable
                data={adapterNodes}
                columns={adapterColumns}
                loading={loading}
                emptyText="暂无适配器节点"
                rowKey="id"
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="rules">
          <Card>
            <CardHeader>
              <CardTitle>Schema 兼容性规则</CardTitle>
            </CardHeader>
            <CardContent>
              <DataTable
                data={schemaRules}
                columns={ruleColumns}
                loading={loading}
                emptyText="暂无兼容性规则"
                rowKey="id"
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="config" className="space-y-4">
          <EngineConfigSummary configKey="plan_architect_decompose" stageName="decompose (任务分解)" />
          <EngineConfigSummary configKey="plan_architect_select" stageName="select (Agent 选择)" />
          <EngineConfigSummary configKey="plan_architect_validate" stageName="validate (Schema 校验)" />
          <EngineConfigSummary configKey="plan_architect_assemble" stageName="assemble (计划组装)" />
        </TabsContent>
      </Tabs>

      {/* 创建会话对话框 */}
      <Dialog open={createSessionDialogOpen} onOpenChange={setCreateSessionDialogOpen}>
        <DialogContent className="max-w-2xl">
          <DialogHeader>
            <DialogTitle>创建编排会话</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <Label htmlFor="user-request">用户需求 *</Label>
              <Textarea
                id="user-request"
                value={newSessionRequest}
                onChange={(e) => setNewSessionRequest(e.target.value)}
                placeholder="例如：我想做一个关于加密货币行情的日报自动推送"
                rows={6}
              />
            </div>
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setCreateSessionDialogOpen(false)}>
              取消
            </Button>
            <Button onClick={handleCreateSession} disabled={creatingSession}>
              {creatingSession ? '创建中...' : '创建并生成'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
