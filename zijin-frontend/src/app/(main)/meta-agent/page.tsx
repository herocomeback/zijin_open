/**
 * Meta-Agent 管理页面
 * 模板管理、工具管理、决策日志、Agent 生成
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
import { ReviewReportViewer } from '@/components/features/ReviewReportViewer';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { metaAgentApi } from '@/lib/api/meta-agent/client';
import type { MetaAgentReviewRead } from '@/lib/api/meta-agent/types';
import type {
  AtomicAgentTemplateRead,
  StandardToolRead,
  MetaAgentDecisionRead,
  MetaAgentGenerateRequest,
  MetaAgentGenerateResponse,
} from '@/lib/api/meta-agent/types';
import { getCredentials } from '@/lib/api/gateway-admin/endpoints';
import type { CredentialMeta } from '@/lib/api/gateway-admin/types';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { EngineConfigSummary } from '@/components/features/platform-engines/EngineConfigSummary';
import { getEngineConfig } from '@/lib/api/platform-engine';
import { migrateCredentialStorage } from '@/lib/utils/migrate-credential-storage';
import Link from 'next/link';

export default function MetaAgentPage() {
  const [templates, setTemplates] = useState<AtomicAgentTemplateRead[]>([]);
  const [tools, setTools] = useState<StandardToolRead[]>([]);
  const [decisions, setDecisions] = useState<MetaAgentDecisionRead[]>([]);
  const [loading, setLoading] = useState(false);
  const [generateDialogOpen, setGenerateDialogOpen] = useState(false);
  const [generateRequest, setGenerateRequest] = useState<MetaAgentGenerateRequest>({
    user_request: '',
    conversation_context: undefined,
    preferred_template: undefined,
    preferred_tools: undefined,
    credential_id: undefined,
  });
  const [generating, setGenerating] = useState(false);
  const [lastGenerateResult, setLastGenerateResult] = useState<MetaAgentGenerateResponse | null>(null);
  const [credentials, setCredentials] = useState<CredentialMeta[]>([]);
  const [loadingCredentials, setLoadingCredentials] = useState(false);
  const [defaultCredentialId, setDefaultCredentialId] = useState<string>('');

  // 从数据库加载默认凭证，并执行凭证迁移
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
      const config = await getEngineConfig('meta_agent_generate');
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
      const [templatesData, toolsData, decisionsData] = await Promise.all([
        metaAgentApi.listTemplates(),
        metaAgentApi.listTools(),
        metaAgentApi.listDecisions({ limit: 20 }),
      ]);
      setTemplates(templatesData);
      setTools(toolsData);
      setDecisions(decisionsData);
    } catch (err: any) {
      showErrorToast(err, '加载失败');
    } finally {
      setLoading(false);
    }
  }

  async function handleGenerate() {
    if (!generateRequest.user_request.trim()) {
      showErrorToast(new Error('请输入用户需求'), '用户需求不能为空');
      return;
    }
    if (generating) {
      return; // 防止重复点击
    }
    setGenerating(true);
    const startTime = Date.now();
    console.log('[Meta-Agent Page] 开始生成 Agent');
    try {
      const request = {
        ...generateRequest,
        credential_id: defaultCredentialId || undefined,
      };
      console.log('[Meta-Agent Page] 发送生成请求:', {
        user_request_length: request.user_request.length,
        credential_id: request.credential_id,
        preferred_template: request.preferred_template,
      });
      const result = await metaAgentApi.generate(request);
      const duration = Date.now() - startTime;
      console.log('[Meta-Agent Page] 生成成功，耗时:', duration, 'ms', {
        decision_id: result.decision_id,
        agent_id: result.agent_id,
        agent_key: result.agent_key,
        has_gitea: !!result.gitea,
        has_code_files: !!result.code_files,
      });
      setLastGenerateResult(result);
      showSuccessToast(`生成成功！耗时 ${(duration / 1000).toFixed(1)} 秒`);
      await loadData(); // 重新加载决策日志
      // 生成成功后关闭对话框
      setGenerateDialogOpen(false);
    } catch (err: any) {
      const duration = Date.now() - startTime;
      console.error('[Meta-Agent Page] 生成失败，耗时:', duration, 'ms', err);
      const errorMessage = err?.message || err?.detail || '未知错误';
      const errorCode = err?.code || 'UNKNOWN_ERROR';
      console.error('[Meta-Agent Page] 错误详情:', {
        code: errorCode,
        message: errorMessage,
        status: err?.status,
        detail: err?.detail,
      });
      showErrorToast(err, `生成失败: ${errorMessage}`);
    } finally {
      setGenerating(false);
    }
  }


  const templateColumns: DataTableColumn<AtomicAgentTemplateRead>[] = [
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
      key: 'category',
      header: '分类',
      render: (row) => row.category || '-',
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
      header: '类型',
      render: (row) => (
        <Badge variant="outline">{row.is_builtin ? '内置' : '自定义'}</Badge>
      ),
    },
  ];

  const toolColumns: DataTableColumn<StandardToolRead>[] = [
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
      key: 'category',
      header: '分类',
      render: (row) => row.category || '-',
    },
    {
      key: 'package_name',
      header: '包名',
      render: (row) => <span className="font-mono text-xs">{row.package_name}</span>,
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
  ];

  const decisionColumns: DataTableColumn<MetaAgentDecisionRead>[] = [
    {
      key: 'id',
      header: 'ID',
      render: (row) => (
        <Link href={`/meta-agent/decisions/${row.id}`} className="text-blue-600 hover:underline font-mono text-xs">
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
      key: 'selected_template',
      header: '模板',
      render: (row) => row.selected_template || '-',
    },
    {
      key: 'confidence_score',
      header: '置信度',
      render: (row) =>
        row.confidence_score !== null && row.confidence_score !== undefined
          ? `${(row.confidence_score * 100).toFixed(1)}%`
          : '-',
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
      key: 'created_at',
      header: '创建时间',
      render: (row) => (row.created_at ? new Date(row.created_at).toLocaleString('zh-CN') : '-'),
    },
  ];

  return (
    <div className="container mx-auto py-6 space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold">Meta-Agent 管理</h1>
          <p className="text-sm text-muted-foreground">Agent 模板、标准工具、决策日志与生成</p>
        </div>
        <div className="flex gap-2">
          <Button onClick={() => setGenerateDialogOpen(true)}>生成 Agent</Button>
        </div>
      </div>

      <Tabs defaultValue="templates" className="space-y-4">
        <TabsList>
          <TabsTrigger value="templates">模板 ({templates.length})</TabsTrigger>
          <TabsTrigger value="tools">工具 ({tools.length})</TabsTrigger>
          <TabsTrigger value="decisions">决策日志 ({decisions.length})</TabsTrigger>
          <TabsTrigger value="config">当前 LLM 配置</TabsTrigger>
        </TabsList>

        <TabsContent value="templates">
          <Card>
            <CardHeader>
              <CardTitle>Agent 模板</CardTitle>
            </CardHeader>
            <CardContent>
              <DataTable
                data={templates}
                columns={templateColumns}
                loading={loading}
                emptyText="暂无模板"
                rowKey="id"
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="tools">
          <Card>
            <CardHeader>
              <CardTitle>标准工具</CardTitle>
            </CardHeader>
            <CardContent>
              <DataTable
                data={tools}
                columns={toolColumns}
                loading={loading}
                emptyText="暂无工具"
                rowKey="id"
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="decisions">
          <Card>
            <CardHeader>
              <CardTitle>决策日志</CardTitle>
            </CardHeader>
            <CardContent>
              <DataTable
                data={decisions}
                columns={decisionColumns}
                loading={loading}
                emptyText="暂无决策日志"
                rowKey="id"
              />
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="config">
          <EngineConfigSummary configKey="meta_agent_generate" stageName="generate (Agent 生成)" />
        </TabsContent>
      </Tabs>

      {/* 生成对话框 */}
      <Dialog open={generateDialogOpen} onOpenChange={setGenerateDialogOpen}>
        <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>生成 Agent</DialogTitle>
          </DialogHeader>
          <div className="space-y-4 py-4">
            <div className="space-y-2">
              <Label htmlFor="user-request">用户需求 *</Label>
              <Textarea
                id="user-request"
                value={generateRequest.user_request}
                onChange={(e) =>
                  setGenerateRequest({ ...generateRequest, user_request: e.target.value })
                }
                placeholder="例如：创建一个博客写作 Agent，支持 SEO 优化"
                rows={4}
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="preferred-template">偏好模板（可选）</Label>
              <Input
                id="preferred-template"
                value={generateRequest.preferred_template || ''}
                onChange={(e) =>
                  setGenerateRequest({ ...generateRequest, preferred_template: e.target.value || undefined })
                }
                placeholder="例如：chatbot, rag_qa, react_agent"
              />
            </div>
            <div className="space-y-2">
              <Label htmlFor="preferred-tools">偏好工具（可选，逗号分隔）</Label>
              <Input
                id="preferred-tools"
                value={generateRequest.preferred_tools?.join(', ') || ''}
                onChange={(e) => {
                  const tools = e.target.value
                    .split(',')
                    .map((t) => t.trim())
                    .filter((t) => t.length > 0);
                  setGenerateRequest({
                    ...generateRequest,
                    preferred_tools: tools.length > 0 ? tools : undefined,
                  });
                }}
                placeholder="例如：search, calculator, tavily_search"
              />
            </div>
            {lastGenerateResult && (
              <div className="space-y-2 border rounded-lg p-4 bg-muted/30">
                <Label>生成结果</Label>
                <div className="space-y-2 text-sm">
                  <div>
                    <span className="font-semibold">决策 ID:</span>{' '}
                    <Link
                      href={`/meta-agent/decisions/${lastGenerateResult.decision_id}`}
                      className="text-blue-600 hover:underline font-mono"
                    >
                      {lastGenerateResult.decision_id}
                    </Link>
                  </div>
                  {(lastGenerateResult.agent_key || lastGenerateResult.agent_id) && (
                    <div>
                      <span className="font-semibold">Agent:</span>{' '}
                      {lastGenerateResult.agent_key ? (
                        <>
                          <Link
                            href={`/atomic-agents/${lastGenerateResult.agent_key}`}
                            className="text-blue-600 hover:underline font-mono"
                          >
                            {lastGenerateResult.agent_key}
                          </Link>
                          {' '}
                          <Link href={`/atomic-agents/${lastGenerateResult.agent_key}`}>
                            <Button variant="outline" size="sm" className="ml-2">
                              查看 Agent 详情
                            </Button>
                          </Link>
                        </>
                      ) : (
                        <span className="font-mono text-muted-foreground">
                          {lastGenerateResult.agent_id} (ID)
                        </span>
                      )}
                    </div>
                  )}
                  {lastGenerateResult.gitea && (
                    <div>
                      <span className="font-semibold">Gitea 仓库:</span>{' '}
                      <a
                        href={lastGenerateResult.gitea.web_url}
                        target="_blank"
                        rel="noreferrer"
                        className="text-blue-600 hover:underline"
                      >
                        {lastGenerateResult.gitea.full_name}
                      </a>
                      {' '}
                      <a
                        href={lastGenerateResult.gitea.web_url}
                        target="_blank"
                        rel="noreferrer"
                      >
                        <Button variant="outline" size="sm" className="ml-2">
                          在 Gitea 编辑代码
                        </Button>
                      </a>
                    </div>
                  )}
                  {lastGenerateResult.selected_template && (
                    <div>
                      <span className="font-semibold">选择的模板:</span> {lastGenerateResult.selected_template}
                    </div>
                  )}
                  {lastGenerateResult.selected_tools && lastGenerateResult.selected_tools.length > 0 && (
                    <div>
                      <span className="font-semibold">选择的工具:</span>{' '}
                      {lastGenerateResult.selected_tools.join(', ')}
                    </div>
                  )}
                  {lastGenerateResult.confidence_score !== null &&
                    lastGenerateResult.confidence_score !== undefined && (
                      <div>
                        <span className="font-semibold">置信度:</span>{' '}
                        {(lastGenerateResult.confidence_score * 100).toFixed(1)}%
                      </div>
                    )}
                  {lastGenerateResult.code_preview && lastGenerateResult.code_preview.files && (
                    <div>
                      <span className="font-semibold">生成的文件:</span>{' '}
                      {lastGenerateResult.code_preview.files.join(', ')}
                    </div>
                  )}
                  {lastGenerateResult.generated_config && (
                    <div>
                      <span className="font-semibold">生成的配置:</span>
                      <div className="mt-2 border rounded-lg overflow-hidden">
                        <JsonViewer data={lastGenerateResult.generated_config} />
                      </div>
                    </div>
                  )}
                  {lastGenerateResult.initial_review && (
                    <div className="mt-4 pt-4 border-t">
                      <div className="font-semibold mb-2">初始审查报告</div>
                      <div className="space-y-2">
                        <div className="grid grid-cols-2 gap-4 text-sm">
                          <div>
                            <span className="text-muted-foreground">完整度评分:</span>{' '}
                            <span className="font-semibold">
                              {(lastGenerateResult.initial_review.summary.completeness_score * 100).toFixed(0)}%
                            </span>
                          </div>
                          <div>
                            <span className="text-muted-foreground">质量评分:</span>{' '}
                            <span className="font-semibold">
                              {(lastGenerateResult.initial_review.summary.quality_score * 100).toFixed(0)}%
                            </span>
                          </div>
                          <div>
                            <span className="text-muted-foreground">阻塞性问题:</span>{' '}
                            <span className="font-semibold text-red-600">
                              {lastGenerateResult.initial_review.summary.blocking_issues_count}
                            </span>
                          </div>
                          <div>
                            <span className="text-muted-foreground">警告:</span>{' '}
                            <span className="font-semibold text-yellow-600">
                              {lastGenerateResult.initial_review.summary.warning_issues_count}
                            </span>
                          </div>
                        </div>
                        {lastGenerateResult.initial_review.summary.overall_assessment && (
                          <div className="text-sm text-muted-foreground bg-blue-50 dark:bg-blue-900/20 p-2 rounded">
                            {lastGenerateResult.initial_review.summary.overall_assessment}
                          </div>
                        )}
                        {lastGenerateResult.agent_key && (
                          <div className="text-xs text-muted-foreground">
                            完整审查报告可在{' '}
                            <Link
                              href={`/atomic-agents/${lastGenerateResult.agent_key}`}
                              className="text-blue-600 hover:underline"
                            >
                              Agent 详情页
                            </Link>
                            {' '}的"审查历史"标签页中查看
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              </div>
            )}
          </div>
          <DialogFooter>
            <Button variant="outline" onClick={() => setGenerateDialogOpen(false)}>
              关闭
            </Button>
            <Button onClick={handleGenerate} disabled={generating}>
              {generating ? '生成中...' : '生成'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}
