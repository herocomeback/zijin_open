'use client';

import React, { useEffect, useState } from 'react';
import { useParams, useRouter } from 'next/navigation';
import { getAtomicAgent, getAtomicAgentSchema, getAtomicAgentNode } from '@/lib/api/registry/endpoints';
import type { AtomicAgent, AtomicAgentSchema, AtomicAgentNode, AtomicAgentVersion } from '@/lib/api/registry/types';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/Button';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { AtomicAgentTopologyViewer } from '@/components/features/AtomicAgentTopologyViewer';
import { AgentCodeBrowser } from '@/components/features/AgentCodeBrowser';
import { ReviewReportViewer } from '@/components/features/ReviewReportViewer';
import { MetaAgentVersionManagement } from '@/components/features/MetaAgentVersionManagement';
import { AgentTestPanel } from '@/components/features/AgentTestPanel';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { metaAgentApi } from '@/lib/api/meta-agent/client';
import type { MetaAgentReviewRead } from '@/lib/api/meta-agent/types';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogTrigger } from '@/components/ui/Dialog';
import { RefreshCw, FileCheck } from 'lucide-react';
import Link from 'next/link';

function AtomicAgentDetailPage() {
  const { key } = useParams();
  const router = useRouter();
  const [agent, setAgent] = useState<AtomicAgent | null>(null);
  const [schema, setSchema] = useState<AtomicAgentSchema | null>(null);
  const [nodeDetails, setNodeDetails] = useState<Record<string, AtomicAgentNode>>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [schemaLoading, setSchemaLoading] = useState(false);
  const [reviews, setReviews] = useState<MetaAgentReviewRead[]>([]);
  const [reviewsLoading, setReviewsLoading] = useState(false);
  const [reviewDialogOpen, setReviewDialogOpen] = useState(false);
  const [triggeringReview, setTriggeringReview] = useState(false);

  useEffect(() => {
    async function load() {
      setLoading(true);
      setError(null);
      try {
        const data = await getAtomicAgent(key as string);
        setAgent(data);
      } catch (err: any) {
        setError(String(err?.message || err));
        showErrorToast(err, '加载 Agent 失败');
      } finally {
        setLoading(false);
      }
    }
    if (key) load();
  }, [key]);

  useEffect(() => {
    // 拉取最新版本的节点详情（含 prompts/config）
    async function loadNodeDetails(agentData: AtomicAgent | null) {
      if (!agentData?.versions) return;
      const latestVersion = agentData.versions.find((v) => v.is_latest);
      if (!latestVersion?.nodes || latestVersion.nodes.length === 0) return;
      try {
        const results = await Promise.all(
          latestVersion.nodes.map(async (n) => {
            try {
              const detail = await getAtomicAgentNode(agentData.key, n.node_key);
              return [n.node_key, detail] as [string, AtomicAgentNode];
            } catch (err) {
              console.warn(`加载节点 ${n.node_key} 详情失败`, err);
              return null;
            }
          })
        );
        const merged: Record<string, AtomicAgentNode> = {};
        results.forEach((item) => {
          if (item) {
            const [k, detail] = item;
            merged[k] = detail;
          }
        });
        if (Object.keys(merged).length > 0) {
          setNodeDetails(merged);
        }
      } catch (err) {
        console.warn('加载节点详情失败', err);
      }
    }
    loadNodeDetails(agent);
  }, [agent]);

  useEffect(() => {
    async function loadSchema() {
      setSchemaLoading(true);
      try {
        const data = await getAtomicAgentSchema(key as string);
        setSchema(data);
      } catch (err) {
        // schema 获取失败不阻塞主流程
        console.warn('加载 schema 失败', err);
      } finally {
        setSchemaLoading(false);
      }
    }
    if (key) loadSchema();
  }, [key]);

  // 加载审查历史
  useEffect(() => {
    async function loadReviews() {
      if (!agent?.id) return;
      setReviewsLoading(true);
      try {
        const data = await metaAgentApi.listReviews(agent.id);
        setReviews(data);
      } catch (err: any) {
        console.warn('加载审查历史失败', err);
      } finally {
        setReviewsLoading(false);
      }
    }
    if (agent?.id) loadReviews();
  }, [agent?.id]);

  // 触发审查
  const handleTriggerReview = async () => {
    if (!agent?.id) return;
    setTriggeringReview(true);
    try {
      const result = await metaAgentApi.triggerReview(agent.id, {
        source: 'gitea',
        version: latest?.version || 'latest',
        commit_sha: latest?.commit_hash,
      });
      showSuccessToast('审查完成');
      // 重新加载审查历史
      const data = await metaAgentApi.listReviews(agent.id);
      setReviews(data);
      setReviewDialogOpen(false);
    } catch (err: any) {
      showErrorToast(err, '审查失败');
    } finally {
      setTriggeringReview(false);
    }
  };

  // 顶部声明 hooks，避免在条件分支中跳过 hook 导致 #310 错误
  // 优先显示发布版本：如果有 latest_release_version，查找对应的版本；否则查找状态为 published 的最新版本；最后才用 is_latest
  const latest = React.useMemo((): AtomicAgentVersion | undefined => {
    if (!agent?.versions) {
      // 如果 versions 为空但有 latest_release_version，返回一个模拟对象
      if (agent?.latest_release_version) {
        return {
          version: agent.latest_release_version,
          status: 'published',
          is_latest: false,
          commit_hash: undefined,
          nodes: undefined,
          edges: undefined,
        } as AtomicAgentVersion;
      }
      return undefined;
    }
    let result: AtomicAgentVersion | null = null;
    
    // 1. 优先使用 latest_release_version（去除 v 前缀进行比较）
    if (agent.latest_release_version) {
      const releaseVersionNormalized = agent.latest_release_version.replace(/^v/i, '');
      result = agent.versions.find((v) => {
        const vVersionNormalized = v.version.replace(/^v/i, '');
        return vVersionNormalized === releaseVersionNormalized;
      }) || null;
      // 如果 latest_release_version 存在但在 versions 中找不到，不返回模拟对象
      // 而是继续查找其他可用的版本（避免显示空数据）
      // 注意：这里不返回模拟对象，让后续逻辑继续查找
    }
    
    // 2. 如果没有找到，查找状态为 published 的最新版本（按版本号排序）
    if (!result) {
      const publishedVersions = agent.versions.filter((v) => v.status === 'published');
      if (publishedVersions.length > 0) {
        // 按版本号排序（语义化版本排序），取最新的
        publishedVersions.sort((a, b) => {
          const parseVersion = (v: string) => {
            const parts = v.replace(/^v/i, '').split('.').map(Number);
            return { major: parts[0] || 0, minor: parts[1] || 0, patch: parts[2] || 0 };
          };
          const va = parseVersion(a.version);
          const vb = parseVersion(b.version);
          if (va.major !== vb.major) return vb.major - va.major;
          if (va.minor !== vb.minor) return vb.minor - va.minor;
          return vb.patch - va.patch;
        });
        result = publishedVersions[0];
      }
    }
    
    // 3. 最后才用 is_latest
    if (!result) {
      result = agent.versions.find((v) => v.is_latest) || null;
    }
    
    return result || undefined;
  }, [agent]);
  const nodesWithDetails = React.useMemo(() => {
    if (!latest?.nodes) return [];
    return latest.nodes.map((n) => (nodeDetails[n.node_key] ? { ...n, ...nodeDetails[n.node_key] } : n));
  }, [latest, nodeDetails]);

  if (loading) return <div className="p-6 text-sm text-muted-foreground">加载中...</div>;
  if (error || !agent) {
    return (
      <div className="p-6 space-y-3">
        <div className="text-red-500">加载失败：{error || '未找到'}</div>
        <Button variant="outline" onClick={() => router.push('/atomic-agents')}>返回列表</Button>
      </div>
    );
  }
  
  // 格式化版本号：如果版本号已经包含 v 前缀，则去掉
  const formatVersion = (version: string) => {
    return version.startsWith('v') || version.startsWith('V') ? version : `v${version}`;
  };
  
  // 获取版本号（去掉 v 前缀）
  const getVersionNumber = (version: string) => {
    return version.startsWith('v') || version.startsWith('V') ? version.slice(1) : version;
  };

  // 获取状态样式
  const getStatusBadge = (status: string) => {
    const statusConfig: Record<string, { variant: 'default' | 'secondary' | 'destructive' | 'outline'; label: string }> = {
      draft: { variant: 'secondary', label: '草稿' },
      pending_review: { variant: 'default', label: '待审查' },
      published: { variant: 'default', label: '已发布' },
      deprecated: { variant: 'outline', label: '已弃用' },
      beta: { variant: 'secondary', label: 'Beta' },
      stable: { variant: 'default', label: '稳定' },
    };
    const config = statusConfig[status] || { variant: 'secondary' as const, label: status };
    return <Badge variant={config.variant}>{config.label}</Badge>;
  };

  return (
    <div className="p-8 space-y-6 min-w-0 max-w-full overflow-hidden">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-sm text-muted-foreground">原子 Agent</p>
          <h1 className="text-3xl font-semibold">{agent.name || agent.key}</h1>
          <p className="text-xs text-muted-foreground font-mono">Key: {agent.key}</p>
        </div>
        <div className="flex gap-2">
          {agent.repo_url && (
            <Dialog open={reviewDialogOpen} onOpenChange={setReviewDialogOpen}>
              <DialogTrigger asChild>
                <Button variant="outline" disabled={triggeringReview}>
                  <FileCheck className="w-4 h-4 mr-2" />
                  触发审查
                </Button>
              </DialogTrigger>
              <DialogContent className="max-w-2xl">
                <DialogHeader>
                  <DialogTitle>触发代码审查</DialogTitle>
                </DialogHeader>
                <div className="space-y-4">
                  <div className="text-sm text-muted-foreground">
                    将从 Gitea 拉取最新代码进行审查。审查完成后，结果将显示在"审查历史"标签页中。
                  </div>
                  <div className="flex justify-end gap-2">
                    <Button variant="outline" onClick={() => setReviewDialogOpen(false)}>
                      取消
                    </Button>
                    <Button onClick={handleTriggerReview} disabled={triggeringReview}>
                      {triggeringReview ? (
                        <>
                          <RefreshCw className="w-4 h-4 mr-2 animate-spin" />
                          审查中...
                        </>
                      ) : (
                        '开始审查'
                      )}
                    </Button>
                  </div>
                </div>
              </DialogContent>
            </Dialog>
          )}
          <Link href={`/plan-runs?agent_key=${agent.key}`}>
            <Button variant="outline">运行历史</Button>
          </Link>
          <Button variant="outline" onClick={() => router.push('/atomic-agents')}>
            返回列表
          </Button>
        </div>
      </div>

      <Tabs defaultValue="basic" className="space-y-4 min-w-0 max-w-full overflow-hidden">
        <TabsList>
          <TabsTrigger value="basic">基础信息</TabsTrigger>
          <TabsTrigger value="topology">节点拓扑与 I/O</TabsTrigger>
          {agent.repo_url && <TabsTrigger value="code">源码</TabsTrigger>}
          {agent.repo_url && <TabsTrigger value="versions">版本管理</TabsTrigger>}
          <TabsTrigger value="reviews">
            审查历史
            {reviews.length > 0 && (
              <Badge variant="secondary" className="ml-2">
                {reviews.length}
              </Badge>
            )}
          </TabsTrigger>
          {/* 新增：测试运行 */}
          {agent.repo_url && (
            <TabsTrigger value="test">
              测试运行
            </TabsTrigger>
          )}
        </TabsList>

        {/* Tab 1: 基础信息 */}
        <TabsContent value="basic" className="space-y-4">
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>元信息</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                <div className="flex gap-2">
                  <span className="text-muted-foreground">模块</span>
                  <Badge variant="secondary">{agent.module || '—'}</Badge>
                </div>
                <div className="text-muted-foreground">仓库</div>
                {agent.repo_url ? (
                  <div className="space-y-2">
                    <a href={agent.repo_url} target="_blank" rel="noreferrer" className="text-blue-600 underline block">
                      {agent.repo_url}
                    </a>
                    <a href={agent.repo_url} target="_blank" rel="noreferrer">
                      <Button variant="outline" size="sm">
                        在 Gitea 编辑代码
                      </Button>
                    </a>
                  </div>
                ) : (
                  '—'
                )}
                <div className="text-muted-foreground">描述</div>
                <div>{agent.description || '—'}</div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>最新版本</CardTitle>
              </CardHeader>
              <CardContent className="space-y-2 text-sm">
                {latest ? (
                  <>
                    <div className="flex items-center gap-2">
                      <span className="text-muted-foreground">版本</span>
                      <span className="font-mono">{formatVersion(latest.version)}</span>
                      {latest.is_latest && <Badge variant="outline">latest</Badge>}
                    </div>
                    <div className="text-muted-foreground">状态</div>
                    {getStatusBadge(latest.status)}
                    {latest.published_at && (
                      <div className="text-xs text-muted-foreground">
                        发布时间: {new Date(latest.published_at).toLocaleString('zh-CN')}
                      </div>
                    )}
                  </>
                ) : (
                  <div className="text-muted-foreground">暂无版本</div>
                )}
              </CardContent>
            </Card>
          </div>
        </TabsContent>

        {/* Tab 2: 节点拓扑与 I/O */}
        <TabsContent value="topology" className="space-y-4">
          {latest ? (
            <Card>
              <CardHeader>
                <CardTitle>节点拓扑与 I/O</CardTitle>
              </CardHeader>
              <CardContent>
                <Tabs defaultValue="visualization" className="space-y-4">
                  <TabsList>
                    <TabsTrigger value="visualization">可视化</TabsTrigger>
                    <TabsTrigger value="json">JSON 数据</TabsTrigger>
                  </TabsList>
                  <TabsContent value="visualization">
                    <AtomicAgentTopologyViewer
                      topologyJson={latest.topology_json}
                      nodes={nodesWithDetails}
                      edges={latest.edges}
                      height="600px"
                      globalInputSchema={schema?.input_schema}
                      globalOutputSchema={schema?.output_schema}
                    />
                  </TabsContent>
                  <TabsContent value="json">
                    <div className="space-y-4">
                      <div>
                        <div className="text-sm font-semibold mb-2">拓扑 JSON</div>
                        <div className="border rounded-lg overflow-hidden">
                          <JsonViewer data={latest.topology_json || {}} />
                        </div>
                      </div>
                      {latest.nodes && latest.nodes.length > 0 && (
                        <div>
                          <div className="text-sm font-semibold mb-2">节点列表 ({latest.nodes.length})</div>
                          <div className="border rounded-lg overflow-hidden">
                            <JsonViewer data={latest.nodes} />
                          </div>
                        </div>
                      )}
                      {latest.edges && latest.edges.length > 0 && (
                        <div>
                          <div className="text-sm font-semibold mb-2">边列表 ({latest.edges.length})</div>
                          <div className="border rounded-lg overflow-hidden">
                            <JsonViewer data={latest.edges} />
                          </div>
                        </div>
                      )}
                    </div>
                  </TabsContent>
                </Tabs>
              </CardContent>
            </Card>
          ) : (
            <Card>
              <CardContent className="py-8 text-center text-muted-foreground">
                暂无版本信息
              </CardContent>
            </Card>
          )}
        </TabsContent>

        {/* Tab 3: 源码 */}
        <TabsContent value="code" className="space-y-4 min-w-0 max-w-full overflow-hidden">
          {agent.repo_url ? (
            <AgentCodeBrowser agentKey={agent.key} defaultRef="main" repoUrl={agent.repo_url} />
          ) : (
            <Card>
              <CardContent className="py-8 text-center text-muted-foreground">
                此 Agent 未关联代码仓库
              </CardContent>
            </Card>
          )}
        </TabsContent>

        {/* Tab 4: 版本管理 */}
        {agent.repo_url && (
          <TabsContent value="versions" className="space-y-4">
            <MetaAgentVersionManagement agentId={agent.id} />
          </TabsContent>
        )}

        {/* Tab 5: 审查历史 */}
        <TabsContent value="reviews" className="space-y-4">
          {reviewsLoading ? (
            <Card>
              <CardContent className="py-8 text-center text-muted-foreground">
                加载中...
              </CardContent>
            </Card>
          ) : reviews.length === 0 ? (
            <Card>
              <CardContent className="py-8 text-center space-y-4">
                <div className="text-muted-foreground">暂无审查记录</div>
                {agent.repo_url && (
                  <Button variant="outline" onClick={() => setReviewDialogOpen(true)}>
                    <FileCheck className="w-4 h-4 mr-2" />
                    触发审查
                  </Button>
                )}
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-4">
              {reviews.map((review) => (
                <ReviewReportViewer key={review.id} review={review} />
              ))}
            </div>
          )}
        </TabsContent>

        {/* 新增：测试运行 Tab */}
        {agent.repo_url && (
          <TabsContent value="test">
            <AgentTestPanel
              agent={agent}
              inputSchema={schema?.input_schema}
            />
          </TabsContent>
        )}
      </Tabs>
    </div>
  );
}

export default AtomicAgentDetailPage;
