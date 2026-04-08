/**
 * 版本详情组件（对话框）
 */
'use client';

import React, { useState, useEffect } from 'react';
import { metaAgentApi } from '@/lib/api/meta-agent/client';
import type { SnapshotRead } from '@/lib/api/meta-agent/types';
import { showErrorToast } from '@/lib/toast';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/Dialog';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Calendar, User, GitCommit, Package, Tag } from 'lucide-react';
import { AtomicAgentTopologyViewer } from '../AtomicAgentTopologyViewer';

// 简单的日期格式化函数
const formatDistanceToNow = (date: Date) => {
  const now = new Date();
  const diff = now.getTime() - date.getTime();
  const seconds = Math.floor(diff / 1000);
  const minutes = Math.floor(seconds / 60);
  const hours = Math.floor(minutes / 60);
  const days = Math.floor(hours / 24);

  if (days > 0) return `${days} 天前`;
  if (hours > 0) return `${hours} 小时前`;
  if (minutes > 0) return `${minutes} 分钟前`;
  return '刚刚';
};

interface VersionDetailProps {
  agentId: string;
  snapshotId: string;
  open: boolean;
  onClose: () => void;
}

export function VersionDetail({ agentId, snapshotId, open, onClose }: VersionDetailProps) {
  const [snapshot, setSnapshot] = useState<SnapshotRead | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (open && snapshotId) {
      loadDetail();
    }
  }, [open, snapshotId, agentId]);

  const loadDetail = async () => {
    setLoading(true);
    try {
      const data = await metaAgentApi.getVersionDetail(agentId, snapshotId);
      setSnapshot(data);
    } catch (error) {
      showErrorToast(error, '加载版本详情失败');
      onClose();
    } finally {
      setLoading(false);
    }
  };

  const formatDate = (dateStr: string) => {
    try {
      return formatDistanceToNow(new Date(dateStr));
    } catch {
      return dateStr;
    }
  };

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-5xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            {snapshot?.snapshot_type === 'design' ? (
              <Tag className="w-5 h-5 text-blue-600" />
            ) : (
              <Package className="w-5 h-5 text-green-600" />
            )}
            版本详情 - {snapshot?.git_tag || snapshotId}
          </DialogTitle>
        </DialogHeader>

        {loading ? (
          <div className="py-8 text-center text-muted-foreground">加载中...</div>
        ) : snapshot ? (
          <div className="space-y-4">
            {/* 基本信息 */}
            <Card>
              <CardHeader>
                <CardTitle>基本信息</CardTitle>
              </CardHeader>
              <CardContent className="space-y-3">
                <div className="grid gap-3 md:grid-cols-2">
                  <div>
                    <div className="text-sm text-muted-foreground mb-1">版本号</div>
                    <Badge variant="outline" className="font-mono">{snapshot.version}</Badge>
                  </div>
                  <div>
                    <div className="text-sm text-muted-foreground mb-1">类型</div>
                    <Badge>
                      {snapshot.snapshot_type === 'design' ? '设计版本' : '发布版本'}
                    </Badge>
                  </div>
                  <div>
                    <div className="text-sm text-muted-foreground mb-1">Git Tag</div>
                    <code className="text-sm">{snapshot.git_tag}</code>
                  </div>
                  <div>
                    <div className="text-sm text-muted-foreground mb-1">Commit SHA</div>
                    <code className="text-sm">{snapshot.git_commit_sha.substring(0, 8)}</code>
                  </div>
                  <div>
                    <div className="text-sm text-muted-foreground mb-1">创建时间</div>
                    <div className="flex items-center gap-1 text-sm">
                      <Calendar className="w-4 h-4" />
                      {formatDate(snapshot.created_at)}
                    </div>
                  </div>
                  {snapshot.created_by && (
                    <div>
                      <div className="text-sm text-muted-foreground mb-1">创建者</div>
                      <div className="flex items-center gap-1 text-sm">
                        <User className="w-4 h-4" />
                        {snapshot.created_by}
                      </div>
                    </div>
                  )}
                </div>
                {snapshot.description && (
                  <div>
                    <div className="text-sm text-muted-foreground mb-1">说明</div>
                    <div className="text-sm">{snapshot.description}</div>
                  </div>
                )}
              </CardContent>
            </Card>

            {/* 详细内容 */}
            <Tabs defaultValue="topology" className="space-y-4">
              <TabsList>
                <TabsTrigger value="topology">拓扑图</TabsTrigger>
                <TabsTrigger value="schema">输入/输出 Schema</TabsTrigger>
                {snapshot.dependencies && <TabsTrigger value="dependencies">依赖关系</TabsTrigger>}
                {snapshot.code_stats && <TabsTrigger value="stats">代码统计</TabsTrigger>}
                <TabsTrigger value="json">原始 JSON</TabsTrigger>
              </TabsList>

              <TabsContent value="topology">
                <Card>
                  <CardHeader>
                    <CardTitle>拓扑图</CardTitle>
                  </CardHeader>
                  <CardContent>
                    {snapshot.topology_snapshot?.nodes && snapshot.topology_snapshot.nodes.length > 0 ? (
                      <AtomicAgentTopologyViewer
                        topologyJson={snapshot.topology_snapshot}
                        nodes={snapshot.topology_snapshot.nodes.map((n) => ({
                          ...n,
                          node_key: n.id,
                          name: n.name,
                          node_type: n.type,
                        }))}
                        edges={(snapshot.topology_snapshot.edges || []).map((e) => ({
                          source_node: e.from,
                          target_node: e.to,
                          edge_type: e.label,
                        }))}
                        height="500px"
                      />
                    ) : (
                      <div className="py-8 text-center text-muted-foreground">暂无拓扑信息</div>
                    )}
                  </CardContent>
                </Card>
              </TabsContent>

              <TabsContent value="schema">
                <div className="grid gap-4 md:grid-cols-2">
                  <Card>
                    <CardHeader>
                      <CardTitle>输入 Schema</CardTitle>
                    </CardHeader>
                    <CardContent>
                      {snapshot.input_schema ? (
                        <JsonViewer data={snapshot.input_schema} />
                      ) : (
                        <div className="py-4 text-center text-muted-foreground">无输入 Schema</div>
                      )}
                    </CardContent>
                  </Card>
                  <Card>
                    <CardHeader>
                      <CardTitle>输出 Schema</CardTitle>
                    </CardHeader>
                    <CardContent>
                      {snapshot.output_schema ? (
                        <JsonViewer data={snapshot.output_schema} />
                      ) : (
                        <div className="py-4 text-center text-muted-foreground">无输出 Schema</div>
                      )}
                    </CardContent>
                  </Card>
                </div>
              </TabsContent>

              {snapshot.dependencies && (
                <TabsContent value="dependencies">
                  <Card>
                    <CardHeader>
                      <CardTitle>依赖关系</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <JsonViewer data={snapshot.dependencies} />
                    </CardContent>
                  </Card>
                </TabsContent>
              )}

              {snapshot.code_stats && (
                <TabsContent value="stats">
                  <Card>
                    <CardHeader>
                      <CardTitle>代码统计</CardTitle>
                    </CardHeader>
                    <CardContent>
                      <JsonViewer data={snapshot.code_stats} />
                    </CardContent>
                  </Card>
                </TabsContent>
              )}

              <TabsContent value="json">
                <Card>
                  <CardHeader>
                    <CardTitle>完整 JSON 数据</CardTitle>
                  </CardHeader>
                  <CardContent>
                    <JsonViewer data={snapshot} />
                  </CardContent>
                </Card>
              </TabsContent>
            </Tabs>
          </div>
        ) : null}
      </DialogContent>
    </Dialog>
  );
}
