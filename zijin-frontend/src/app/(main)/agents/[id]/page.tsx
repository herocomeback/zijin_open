/**
 * Agent 详情页面 - 卡片式单页布局
 * 整合所有信息在一个页面中，无需切换 Tab
 */
'use client';

import React, { useState, useEffect } from 'react';
import { useRouter, useParams } from 'next/navigation';
import {
  getAgent,
  getAgentBindings,
  getAgentPrompts,
  type AgentRead,
  type AgentBindingResponse,
  type AgentPromptListResponse,
} from '@/lib/api/registry/endpoints';
import { RegistryError } from '@/lib/api/registry/client';
import { showErrorToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { IOSchemaDisplay } from '@/components/ui/SchemaVisualizer';
import { AgentHealthPanel, type AgentHealthStatus } from '@/components/ui/AgentHealthPanel';
import { AgentGraphViewer } from '@/components/features/AgentGraphViewer';
import { AgentVersionCompare } from '@/components/features/AgentVersionCompare';
import { CodeBrowser } from '@/components/features/code-browser/CodeBrowser';
import { useBreadcrumbData } from '@/components/ui/BreadcrumbContext';
import Link from 'next/link';
import {
  FileText,
  Cpu,
  ChevronDown,
  ChevronRight,
  ExternalLink,
  Activity,
  GitCompare,
  Settings,
  Zap,
} from 'lucide-react';

const EXTERNAL_HEARTBEAT_WARN_MS = 2 * 60 * 1000;
const EXTERNAL_HEARTBEAT_CRITICAL_MS = 5 * 60 * 1000;

export default function AgentDetailPage() {
  const router = useRouter();
  const params = useParams();
  const agentId = params.id as string;
  const { setData: setBreadcrumbData } = useBreadcrumbData();

  const [agent, setAgent] = useState<AgentRead | null>(null);
  const [bindings, setBindings] = useState<AgentBindingResponse | null>(null);
  const [prompts, setPrompts] = useState<AgentPromptListResponse | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // 展开/折叠状态
  const [expandedSections, setExpandedSections] = useState<Record<string, boolean>>({
    overview: true,
    config: true,
    graph: true,
    health: false,
    compare: false,
    code: false,
  });

  const toggleSection = (section: string) => {
    setExpandedSections((prev) => ({ ...prev, [section]: !prev[section] }));
  };

  useEffect(() => {
    async function fetchData() {
      setIsLoading(true);
      setError(null);
      try {
        const [agentData, bindingsData] = await Promise.all([
          getAgent(agentId),
          getAgentBindings(agentId).catch(() => null),
        ]);
        setAgent(agentData);
        setBindings(bindingsData);
        setBreadcrumbData({ name: agentData.name || agentData.agent_id });

        // 获取 Prompt 模板
        try {
          const promptsData = await getAgentPrompts(agentId);
          setPrompts(promptsData);
        } catch {
          // Prompt 数据可能不存在
        }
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

    if (agentId) {
      fetchData();
    }
    return () => {
      setBreadcrumbData(null);
    };
  }, [agentId, setBreadcrumbData]);

  if (isLoading) {
    return (
      <div className="container mx-auto py-6">
        <div className="text-center text-muted-foreground">加载中...</div>
      </div>
    );
  }

  if (error || !agent) {
    return (
      <div className="container mx-auto py-6">
        <div className="bg-red-50 dark:bg-red-950/30 border border-red-200 dark:border-red-800 text-red-800 dark:text-red-300 px-4 py-3 rounded">
          {error || 'Agent 不存在'}
        </div>
        <Button onClick={() => router.push('/agents')} className="mt-4">
          返回列表
        </Button>
      </div>
    );
  }

  const derivedHealthStatus: AgentHealthStatus = (() => {
    const backendStatus = agent.health_status as AgentHealthStatus | undefined;
    if (backendStatus) {
      return backendStatus;
    }
    if (agent.source === 'external') {
      if (!agent.last_heartbeat_at) {
        return 'unknown';
      }
      const diff = Date.now() - new Date(agent.last_heartbeat_at).getTime();
      if (diff <= EXTERNAL_HEARTBEAT_WARN_MS) {
        return 'healthy';
      }
      if (diff <= EXTERNAL_HEARTBEAT_CRITICAL_MS) {
        return 'degraded';
      }
      return 'unhealthy';
    }
    return 'healthy';
  })();

  // 从 bindings 或 agent.llm_slots 提取 LLM 配置
  const llmConfigs = bindings?.node_configs || [];
  const llmSlots = agent.llm_slots || {};

  // 从 prompts 或 agent.prompt_templates 提取 Prompt 模板
  const promptTemplates = prompts?.prompts || agent.prompt_templates || {};
  const promptCount = Object.keys(promptTemplates).length;

  return (
    <div className="container mx-auto py-6 space-y-6">
      {/* 头部 - 简化 */}
      <div className="flex items-start justify-between">
        <div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => router.push('/agents')}
            className="mb-2 -ml-2"
          >
            ← 返回列表
          </Button>
          <h1 className="text-2xl font-bold">{agent.name || agent.agent_id}</h1>
          <div className="flex items-center gap-2 mt-1">
            <code className="text-sm text-muted-foreground">
              {agent.module}/{agent.agent_id}:{agent.version}
            </code>
            <Badge
              variant="outline"
              className={
                agent.status === 'active'
                  ? 'bg-green-50 text-green-700 border-green-200 dark:bg-green-950/30 dark:text-green-400 dark:border-green-800'
                  : ''
              }
            >
              {agent.status}
            </Badge>
            <Badge variant="outline">{agent.source === 'external' ? '外置' : '内置'}</Badge>
          </div>
          {agent.description && (
            <p className="mt-2 text-sm text-muted-foreground max-w-2xl">{agent.description}</p>
          )}
        </div>
      </div>

      {/* 主要内容区 - 两列布局 */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* 左侧：概览 + 执行流程图 */}
        <div className="lg:col-span-2 space-y-6">
          {/* 概览卡片 */}
          <Card>
            <CardHeader
              className="cursor-pointer hover:bg-muted/50 transition-colors"
              onClick={() => toggleSection('overview')}
            >
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-base">
                  <Zap className="w-4 h-4" />
                  概览
                </CardTitle>
                {expandedSections.overview ? (
                  <ChevronDown className="w-4 h-4 text-muted-foreground" />
                ) : (
                  <ChevronRight className="w-4 h-4 text-muted-foreground" />
                )}
              </div>
            </CardHeader>
            {expandedSections.overview && (
              <CardContent className="space-y-4">
                {/* 能力标签 */}
                {agent.capabilities && agent.capabilities.length > 0 && (
                  <div>
                    <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                      能力
                    </label>
                    <div className="flex flex-wrap gap-1.5 mt-1">
                      {agent.capabilities.map((cap) => (
                        <Badge key={cap} variant="secondary" className="text-xs">
                          {cap}
                        </Badge>
                      ))}
                    </div>
                  </div>
                )}

                {/* 入口点 + 文档 */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {agent.entry_point && (
                    <div>
                      <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        入口点
                      </label>
                      <code className="mt-1 block text-sm bg-muted px-2 py-1 rounded truncate">
                        {agent.entry_point}
                      </code>
                    </div>
                  )}
                  {agent.docs_url && (
                    <div>
                      <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                        文档
                      </label>
                      <a
                        href={agent.docs_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mt-1 flex items-center gap-1 text-sm text-blue-600 dark:text-blue-400 hover:underline"
                      >
                        查看文档
                        <ExternalLink className="w-3 h-3" />
                      </a>
                    </div>
                  )}
                </div>

                {/* IO Schema */}
                <div>
                  <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide">
                    输入/输出 Schema
                  </label>
                  <div className="mt-2">
                    <IOSchemaDisplay
                      inputSchema={agent.input_schema as Record<string, unknown> | null}
                      outputSchema={agent.output_schema as Record<string, unknown> | null}
                    />
                  </div>
                </div>
              </CardContent>
            )}
          </Card>

          {/* 执行流程图卡片 */}
          <Card>
            <CardHeader
              className="cursor-pointer hover:bg-muted/50 transition-colors"
              onClick={() => toggleSection('graph')}
            >
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-base">
                  <Activity className="w-4 h-4" />
                  执行流程图
                </CardTitle>
                {expandedSections.graph ? (
                  <ChevronDown className="w-4 h-4 text-muted-foreground" />
                ) : (
                  <ChevronRight className="w-4 h-4 text-muted-foreground" />
                )}
              </div>
            </CardHeader>
            {expandedSections.graph && (
              <CardContent>
                <AgentGraphViewer
                  graphDefinition={agent.graph_definition}
                  bindings={bindings}
                  agentId={agent.id}
                  agentVersion={agent.version}
                  layout="side-by-side"
                />
              </CardContent>
            )}
          </Card>

          {/* 代码浏览卡片 */}
          <Card>
            <CardHeader
              className="cursor-pointer hover:bg-muted/50 transition-colors"
              onClick={() => toggleSection('code')}
            >
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-base">
                  <FileText className="w-4 h-4" />
                  代码
                </CardTitle>
                {expandedSections.code ? (
                  <ChevronDown className="w-4 h-4 text-muted-foreground" />
                ) : (
                  <ChevronRight className="w-4 h-4 text-muted-foreground" />
                )}
              </div>
            </CardHeader>
            {expandedSections.code && (
              <CardContent className="p-0">
                <div className="h-[600px]">
                  <CodeBrowser
                    agentKey={agent.agent_id}
                    repoUrl={(agent as any).repo_url}
                  />
                </div>
              </CardContent>
            )}
          </Card>
        </div>

        {/* 右侧：配置 + 健康 + 版本 */}
        <div className="space-y-6">
          {/* 配置卡片 */}
          <Card>
            <CardHeader
              className="cursor-pointer hover:bg-muted/50 transition-colors"
              onClick={() => toggleSection('config')}
            >
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-base">
                  <Settings className="w-4 h-4" />
                  配置
                </CardTitle>
                {expandedSections.config ? (
                  <ChevronDown className="w-4 h-4 text-muted-foreground" />
                ) : (
                  <ChevronRight className="w-4 h-4 text-muted-foreground" />
                )}
              </div>
            </CardHeader>
            {expandedSections.config && (
              <CardContent className="space-y-4">
                {/* Prompt 模板 - 只读展示 */}
                <div>
                  <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide flex items-center gap-1 mb-2">
                    <FileText className="w-3 h-3" />
                    Prompt 模板 ({promptCount})
                    <span className="text-[10px] font-normal ml-1 opacity-70">只读</span>
                  </label>
                  {promptCount > 0 ? (
                    <div className="space-y-1">
                      {Object.entries(promptTemplates).map(([slotName]) => (
                        <div
                          key={slotName}
                          className="flex items-center gap-2 p-2 rounded bg-muted/50"
                        >
                          <span className="w-1.5 h-1.5 rounded-full bg-blue-500" />
                          <span className="text-sm font-mono flex-1 truncate">{slotName}</span>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-sm text-muted-foreground">暂无 Prompt 模板</p>
                  )}
                </div>

                {/* LLM 配置 - 可管理 */}
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <label className="text-xs font-medium text-muted-foreground uppercase tracking-wide flex items-center gap-1">
                      <Cpu className="w-3 h-3" />
                      LLM 配置
                      <span className="text-[10px] font-normal ml-1 opacity-70">可配置</span>
                    </label>
                    <Link
                      href={`/agents/${agentId}/llm-config`}
                      className="text-xs text-blue-600 dark:text-blue-400 hover:underline flex items-center gap-1"
                    >
                      <Settings className="w-3 h-3" />
                      管理
                    </Link>
                  </div>
                  {llmConfigs.length > 0 ? (
                    <div className="space-y-1">
                      {llmConfigs.map((config) => (
                        <div
                          key={config.node_id}
                          className="flex items-center justify-between p-2 rounded bg-muted/50"
                        >
                          <span className="text-sm font-mono truncate">{config.node_id}</span>
                          <Badge variant="outline" className="text-xs">
                            {config.llm_route || 'default'}
                          </Badge>
                        </div>
                      ))}
                    </div>
                  ) : Object.keys(llmSlots).length > 0 ? (
                    <div className="space-y-1">
                      {Object.entries(llmSlots).map(([slotName, config]: [string, any]) => (
                        <div
                          key={slotName}
                          className="flex items-center justify-between p-2 rounded bg-muted/50"
                        >
                          <span className="text-sm font-mono truncate">{slotName}</span>
                          <Badge variant="outline" className="text-xs">
                            {config?.model || config?.llm_route || 'default'}
                          </Badge>
                        </div>
                      ))}
                    </div>
                  ) : (
                    <p className="text-sm text-muted-foreground">暂无 LLM 配置</p>
                  )}
                </div>
              </CardContent>
            )}
          </Card>

          {/* 健康监控卡片 - 紧凑版 */}
          <Card>
            <CardHeader
              className="cursor-pointer hover:bg-muted/50 transition-colors py-3"
              onClick={() => toggleSection('health')}
            >
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-base">
                  <Activity className="w-4 h-4" />
                  健康状态
                  <Badge
                    variant="outline"
                    className={
                      derivedHealthStatus === 'healthy'
                        ? 'bg-green-50 text-green-700 border-green-200 dark:bg-green-950/30 dark:text-green-400'
                        : derivedHealthStatus === 'degraded'
                          ? 'bg-yellow-50 text-yellow-700 border-yellow-200 dark:bg-yellow-950/30 dark:text-yellow-400'
                          : derivedHealthStatus === 'unhealthy'
                            ? 'bg-red-50 text-red-700 border-red-200 dark:bg-red-950/30 dark:text-red-400'
                            : ''
                    }
                  >
                    {derivedHealthStatus === 'healthy'
                      ? '健康'
                      : derivedHealthStatus === 'degraded'
                        ? '降级'
                        : derivedHealthStatus === 'unhealthy'
                          ? '异常'
                          : '未知'}
                  </Badge>
                </CardTitle>
                {expandedSections.health ? (
                  <ChevronDown className="w-4 h-4 text-muted-foreground" />
                ) : (
                  <ChevronRight className="w-4 h-4 text-muted-foreground" />
                )}
              </div>
            </CardHeader>
            {expandedSections.health && (
              <CardContent className="pt-0">
                <AgentHealthPanel
                  agentId={agent.agent_id}
                  agentName={agent.name || agent.agent_id}
                  health={{
                    status: derivedHealthStatus,
                    lastHeartbeat: agent.last_heartbeat_at || undefined,
                    heartbeatIntervalSeconds: 30,
                    timeoutThresholdSeconds: 120,
                    registeredAt: agent.created_at,
                    entryPoint: agent.entry_point || undefined,
                    isExternal: agent.source === 'external',
                  }}
                  className="border-0 shadow-none"
                />
              </CardContent>
            )}
          </Card>

          {/* 版本对比卡片 - 紧凑版 */}
          <Card>
            <CardHeader
              className="cursor-pointer hover:bg-muted/50 transition-colors py-3"
              onClick={() => toggleSection('compare')}
            >
              <div className="flex items-center justify-between">
                <CardTitle className="flex items-center gap-2 text-base">
                  <GitCompare className="w-4 h-4" />
                  版本对比
                  <span className="text-sm font-normal text-muted-foreground">
                    当前: v{agent.version}
                  </span>
                </CardTitle>
                {expandedSections.compare ? (
                  <ChevronDown className="w-4 h-4 text-muted-foreground" />
                ) : (
                  <ChevronRight className="w-4 h-4 text-muted-foreground" />
                )}
              </div>
            </CardHeader>
            {expandedSections.compare && (
              <CardContent className="pt-0">
                <AgentVersionCompare
                  agentId={agent.agent_id}
                  currentVersion={agent.version}
                  module={agent.module}
                  compact
                />
              </CardContent>
            )}
          </Card>
        </div>
      </div>

      {/* 使用示例 - 如果有的话 */}
      {agent.examples && agent.examples.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle className="text-base">使用示例</CardTitle>
          </CardHeader>
          <CardContent>
            <div className="space-y-4">
              {agent.examples.map((example: any, index: number) => (
                <div key={index} className="border rounded-lg p-4">
                  <h4 className="font-medium mb-2">{example.name || `示例 ${index + 1}`}</h4>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    <div>
                      <label className="text-xs font-medium text-muted-foreground uppercase">
                        输入
                      </label>
                      <div className="mt-1">
                        <JsonViewer data={example.input} />
                      </div>
                    </div>
                    <div>
                      <label className="text-xs font-medium text-muted-foreground uppercase">
                        输出
                      </label>
                      <div className="mt-1">
                        <JsonViewer data={example.output} />
                      </div>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
