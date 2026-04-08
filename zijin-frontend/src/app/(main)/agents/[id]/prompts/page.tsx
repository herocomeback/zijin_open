'use client';

import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';
import {
  useParams,
  usePathname,
  useRouter,
  useSearchParams,
} from 'next/navigation';
import useSWR from 'swr';

import { useAgentPrompts } from '@/hooks/useAgentPrompts';
import {
  getAgent,
  getAgents,
} from '@/lib/api/registry/endpoints';
import type {
  AgentPromptSnapshot,
  AgentRead,
  PromptVariable,
} from '@/lib/api/registry/types';
import { showErrorToast } from '@/lib/toast';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import {
  Card,
  CardContent,
  CardHeader,
  CardTitle,
} from '@/components/ui/card';
import { CardSkeleton } from '@/components/ui/Skeleton';
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from '@/components/ui/select';
import {
  Tabs,
  TabsContent,
  TabsList,
  TabsTrigger,
} from '@/components/ui/tabs';

interface VersionListResponse {
  versions: string[];
}

const MAX_VERSION_OPTIONS = 100;

export default function AgentPromptsPage() {
  const params = useParams();
  const router = useRouter();
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const agentId = params.id as string | undefined;

  const { data: agent, error: agentError, isLoading: agentLoading } = useSWR<AgentRead>(
    agentId ? ['agent-detail', agentId] : null,
    () => getAgent(agentId!),
  );

  const { data: versionsData, isLoading: versionsLoading } = useSWR<VersionListResponse>(
    agent ? ['agent-versions', agent.module, agent.agent_id] : null,
    async () => {
      const response = await getAgents({
        module: agent!.module,
        search: agent!.agent_id,
        limit: MAX_VERSION_OPTIONS,
      });
      const versions = response.agents
        .filter((candidate) => candidate.agent_id === agent!.agent_id)
        .map((candidate) => candidate.version)
        .sort((a, b) => b.localeCompare(a));
      return { versions };
    },
  );

  const versionFromQuery = searchParams.get('version');
  const [selectedVersion, setSelectedVersion] = useState<string | undefined>();

  const versionOptions = versionsData?.versions ?? (agent ? [agent.version] : []);

  useEffect(() => {
    if (!agent || versionOptions.length === 0) {
      return;
    }
    if (!selectedVersion || !versionOptions.includes(selectedVersion)) {
      const preferred =
        (versionFromQuery && versionOptions.includes(versionFromQuery) && versionFromQuery) ||
        (versionOptions.includes(agent.version) ? agent.version : versionOptions[0]);
      setSelectedVersion(preferred);
    }
  }, [agent, versionOptions, versionFromQuery, selectedVersion]);

  const {
    data: promptData,
    error: promptsError,
    isLoading: promptsLoading,
    mutate: refreshPrompts,
  } = useAgentPrompts(agentId, selectedVersion);

  useEffect(() => {
    if (agentError) {
      showErrorToast(agentError, '加载 Agent 信息失败');
    }
  }, [agentError]);

  useEffect(() => {
    if (promptsError) {
      showErrorToast(promptsError, '加载 Prompt 快照失败');
    }
  }, [promptsError]);

  const promptEntries = useMemo(() => {
    if (!promptData?.prompts) {
      return [];
    }
    return Object.entries(promptData.prompts).sort(([a], [b]) => a.localeCompare(b));
  }, [promptData]);
  const promptCount = promptEntries.length;

  const handleVersionChange = (value: string) => {
    setSelectedVersion(value);
    const params = new URLSearchParams(searchParams.toString());
    params.set('version', value);
    router.replace(`${pathname}?${params.toString()}`, { scroll: false });
  };

  const handleRefresh = () => {
    refreshPrompts();
  };

  if (agentLoading || !agentId) {
    return (
      <div className="container mx-auto py-6 space-y-6">
        <HeaderSkeleton />
        <CardSkeleton lines={6} />
      </div>
    );
  }

  if (agentError || !agent) {
    return (
      <div className="container mx-auto py-6 space-y-4">
        <div className="rounded-md border border-destructive/50 bg-destructive/10 p-4 text-sm text-destructive">
          无法加载 Agent 详情：{agentError instanceof Error ? agentError.message : '未知错误'}
        </div>
        <Button onClick={() => router.push('/agents')}>返回列表</Button>
      </div>
    );
  }

  return (
    <div className="container mx-auto py-6 space-y-6">
      <header className="flex flex-col gap-4 md:flex-row md:items-center md:justify-between">
        <div>
          <Button variant="ghost" onClick={() => router.push(`/agents/${agentId}`)} className="mb-2">
            ← 返回详情
          </Button>
          <h1 className="text-3xl font-bold">Prompt 模板</h1>
          <p className="text-sm text-muted-foreground mt-1">
            {agent.module}/{agent.agent_id} · 当前版本 {agent.version}
          </p>
        </div>
        <div className="flex flex-wrap gap-3">
          <Button variant="outline" asChild>
            <Link href={`/agents/${agentId}`}>Agent 概览</Link>
          </Button>
          <Button variant="outline" asChild>
            <Link href={`/agents/${agentId}/llm-config`}>LLM 配置</Link>
          </Button>
          <Button variant="default" asChild>
            <Link href={`/agents/${agentId}/compare`}>版本对比</Link>
          </Button>
        </div>
      </header>

      <Card>
        <CardHeader>
          <CardTitle>版本与统计</CardTitle>
        </CardHeader>
        <CardContent className="space-y-6">
          <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
            <div className="space-y-2">
              <label className="text-sm font-medium text-muted-foreground">选择查看的版本</label>
              {versionsLoading ? (
                <div className="w-64">
                  <CardSkeleton lines={1} />
                </div>
              ) : (
                <div className="flex flex-col gap-2 sm:flex-row sm:items-center">
                  <Select
                    value={selectedVersion}
                    onValueChange={handleVersionChange}
                    disabled={versionOptions.length === 0}
                  >
                    <SelectTrigger className="w-64">
                      <SelectValue placeholder="选择版本" />
                    </SelectTrigger>
                    <SelectContent>
                      {versionOptions.map((version) => (
                        <SelectItem key={version} value={version}>
                          {version} {version === agent.version ? '(当前)' : ''}
                        </SelectItem>
                      ))}
                    </SelectContent>
                  </Select>
                  <Button variant="ghost" onClick={handleRefresh} disabled={promptsLoading || !selectedVersion}>
                    {promptsLoading ? '刷新中...' : '刷新数据'}
                  </Button>
                </div>
              )}
              <p className="text-xs text-muted-foreground">
                {versionOptions.length > 0 ? `共 ${versionOptions.length} 个版本可选` : '暂无可用版本'}
              </p>
            </div>
            <div className="grid w-full gap-4 sm:grid-cols-3 lg:w-auto">
              <SummaryStat label="当前查看版本" value={selectedVersion ?? '未选择'} />
              <SummaryStat label="Prompt Slot 数" value={promptCount.toString()} />
              <SummaryStat label="最后更新" value={formatDate(agent.updated_at)} />
            </div>
          </div>
          {selectedVersion && selectedVersion !== agent.version && (
            <div className="rounded-md bg-amber-50 p-3 text-sm text-amber-900 dark:bg-amber-900/30 dark:text-amber-100">
              正在查看历史版本 {selectedVersion}，如需修改请切换到当前版本 {agent.version}。
            </div>
          )}
        </CardContent>
      </Card>

      {promptsError && (
        <div className="rounded-md border border-destructive/30 bg-destructive/5 p-4 text-sm text-destructive">
          加载 Prompt 数据失败：{promptsError instanceof Error ? promptsError.message : '未知错误'}
        </div>
      )}

      {promptsLoading && (
        <div className="grid gap-4 md:grid-cols-2">
          {Array.from({ length: 4 }).map((_, idx) => (
            <CardSkeleton key={`prompt-skeleton-${idx}`} lines={5} />
          ))}
        </div>
      )}

      {!promptsLoading && promptEntries.length === 0 && (
        <Card>
          <CardContent className="py-10 text-center text-muted-foreground">
            当前版本未保存任何 Prompt 模板
          </CardContent>
        </Card>
      )}

      {!promptsLoading && promptEntries.length > 0 && (
        <div className="grid gap-4 md:grid-cols-2">
          {promptEntries.map(([slotName, snapshot]) => (
            <PromptCard key={slotName} slotName={slotName} snapshot={snapshot} />
          ))}
        </div>
      )}
    </div>
  );
}

function PromptCard({ slotName, snapshot }: { slotName: string; snapshot: AgentPromptSnapshot }) {
  const hasSystemPrompt = Boolean(snapshot.system_prompt && snapshot.system_prompt.trim().length > 0);
  const variables = snapshot.variables ?? [];

  return (
    <Card>
      <CardHeader className="space-y-2">
        <div className="flex items-center justify-between gap-3">
          <CardTitle className="text-lg">{slotName}</CardTitle>
          <Badge variant="outline">Hash {snapshot.prompt_hash.slice(0, 8)}</Badge>
        </div>
        <p className="text-xs text-muted-foreground break-all">
          Semantic Hash: {snapshot.semantic_hash || '—'}
        </p>
      </CardHeader>
      <CardContent className="space-y-4">
        <Tabs defaultValue={hasSystemPrompt ? 'system' : 'user'} className="w-full">
          <TabsList className={cn('grid gap-2', hasSystemPrompt ? 'grid-cols-3' : 'grid-cols-2')}>
            {hasSystemPrompt && <TabsTrigger value="system">System Prompt</TabsTrigger>}
            <TabsTrigger value="user">User Template</TabsTrigger>
            <TabsTrigger value="variables">变量</TabsTrigger>
          </TabsList>
          {hasSystemPrompt && (
            <TabsContent value="system" className="mt-4">
              <PromptTextBlock text={snapshot.system_prompt ?? ''} emptyText="未设置 System Prompt" />
            </TabsContent>
          )}
          <TabsContent value="user" className="mt-4">
            <PromptTextBlock text={snapshot.user_prompt_template} emptyText="未提供 User Prompt" />
          </TabsContent>
          <TabsContent value="variables" className="mt-4">
            <VariableTable variables={variables} />
          </TabsContent>
        </Tabs>
        <div className="grid gap-4 md:grid-cols-2">
          <MetadataItem label="Prompt Hash" value={snapshot.prompt_hash} />
          <MetadataItem label="语义哈希" value={snapshot.semantic_hash || '—'} />
        </div>
      </CardContent>
    </Card>
  );
}

function PromptTextBlock({ text, emptyText }: { text: string; emptyText?: string }) {
  if (!text || text.trim().length === 0) {
    return <p className="text-sm text-muted-foreground">{emptyText || '暂无内容'}</p>;
  }
  return (
    <pre className="max-h-[360px] overflow-auto whitespace-pre-wrap rounded-md bg-muted/50 p-4 text-sm font-mono text-foreground">
      {text}
    </pre>
  );
}

function VariableTable({ variables }: { variables: PromptVariable[] }) {
  if (!variables || variables.length === 0) {
    return <p className="text-sm text-muted-foreground">未定义变量</p>;
  }

  return (
    <div className="overflow-x-auto rounded-md border">
      <table className="w-full text-sm">
        <thead className="bg-muted/50">
          <tr>
            <th className="px-3 py-2 text-left font-medium text-muted-foreground">变量名</th>
            <th className="px-3 py-2 text-left font-medium text-muted-foreground">类型</th>
            <th className="px-3 py-2 text-left font-medium text-muted-foreground">必填</th>
            <th className="px-3 py-2 text-left font-medium text-muted-foreground">描述</th>
          </tr>
        </thead>
        <tbody>
          {variables.map((variable) => (
            <tr key={variable.name} className="border-t">
              <td className="px-3 py-2 font-medium">{variable.name}</td>
              <td className="px-3 py-2 text-muted-foreground">{variable.type || 'string'}</td>
              <td className="px-3 py-2">
                <Badge variant={variable.required ? 'default' : 'outline'}>
                  {variable.required ? '必填' : '可选'}
                </Badge>
              </td>
              <td className="px-3 py-2 text-muted-foreground">
                {variable.description || variable.default_value || '—'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function MetadataItem({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-md border p-3 text-sm">
      <div className="text-xs text-muted-foreground uppercase tracking-wide">{label}</div>
      <div className="mt-1 break-all font-mono text-[13px]">{value}</div>
    </div>
  );
}

function SummaryStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border bg-card p-4 text-sm">
      <div className="text-muted-foreground text-xs">{label}</div>
      <div className="text-2xl font-semibold mt-2">{value}</div>
    </div>
  );
}

function formatDate(value?: string | null): string {
  if (!value) return '—';
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }
  return date.toLocaleString();
}

function HeaderSkeleton() {
  return (
    <div className="space-y-4">
      <CardSkeleton lines={2} />
    </div>
  );
}
