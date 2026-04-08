/**
 * 版本对比组件
 */
'use client';

import React, { useState, useEffect } from 'react';
import { metaAgentApi } from '@/lib/api/meta-agent/client';
import type { SnapshotRead, VersionDiff } from '@/lib/api/meta-agent/types';
import { showErrorToast } from '@/lib/toast';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/Button';
import { Select, SelectTrigger, SelectValue, SelectContent, SelectItem } from '@/components/ui/select';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { GitBranch, ArrowRight } from 'lucide-react';

interface VersionCompareProps {
  agentId: string;
  leftSnapshotId: string | null;
  rightSnapshotId: string | null;
  onLeftChange: (id: string | null) => void;
  onRightChange: (id: string | null) => void;
  versions: SnapshotRead[];
}

export function VersionCompare({
  agentId,
  leftSnapshotId,
  rightSnapshotId,
  onLeftChange,
  onRightChange,
  versions,
}: VersionCompareProps) {
  const [diff, setDiff] = useState<VersionDiff | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (leftSnapshotId && rightSnapshotId) {
      loadDiff();
    } else {
      setDiff(null);
    }
  }, [leftSnapshotId, rightSnapshotId, agentId]);

  const loadDiff = async () => {
    if (!leftSnapshotId || !rightSnapshotId) return;

    setLoading(true);
    try {
      const result = await metaAgentApi.compareVersions(agentId, leftSnapshotId, rightSnapshotId);
      setDiff(result);
    } catch (error) {
      showErrorToast(error, '版本对比失败');
      setDiff(null);
    } finally {
      setLoading(false);
    }
  };

  const getVersionLabel = (snapshotId: string) => {
    const version = versions.find((v) => v.id === snapshotId);
    if (!version) return snapshotId.substring(0, 8);
    return `${version.git_tag} (${version.version})`;
  };

  return (
    <div className="space-y-4">
      {/* 版本选择器 */}
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <GitBranch className="w-5 h-5" />
            选择对比版本
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="grid gap-4 md:grid-cols-2">
            <div className="space-y-2">
              <label className="text-sm font-medium">左侧版本</label>
              <Select
                value={leftSnapshotId || ''}
                onValueChange={(value) => onLeftChange(value || null)}
              >
                <SelectTrigger>
                  <SelectValue placeholder="选择版本" />
                </SelectTrigger>
                <SelectContent>
                  {versions.map((v) => (
                    <SelectItem key={v.id} value={v.id}>
                      {v.git_tag} ({v.version})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {leftSnapshotId && (
                <div className="text-xs text-muted-foreground">
                  {getVersionLabel(leftSnapshotId)}
                </div>
              )}
            </div>

            <div className="space-y-2">
              <label className="text-sm font-medium">右侧版本</label>
              <Select
                value={rightSnapshotId || ''}
                onValueChange={(value) => onRightChange(value || null)}
              >
                <SelectTrigger>
                  <SelectValue placeholder="选择版本" />
                </SelectTrigger>
                <SelectContent>
                  {versions
                    .filter((v) => v.id !== leftSnapshotId)
                    .map((v) => (
                      <SelectItem key={v.id} value={v.id}>
                        {v.git_tag} ({v.version})
                      </SelectItem>
                    ))}
                </SelectContent>
              </Select>
              {rightSnapshotId && (
                <div className="text-xs text-muted-foreground">
                  {getVersionLabel(rightSnapshotId)}
                </div>
              )}
            </div>
          </div>
        </CardContent>
      </Card>

      {/* 对比结果 */}
      {loading ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            对比中...
          </CardContent>
        </Card>
      ) : diff ? (
        <div className="space-y-4">
          {/* 对比摘要 */}
          <Card>
            <CardHeader>
              <CardTitle>变更摘要</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="space-y-3">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Badge variant="outline">{diff.left.git_tag}</Badge>
                    <ArrowRight className="w-4 h-4" />
                    <Badge variant="outline">{diff.right.git_tag}</Badge>
                  </div>
                </div>
                <div className="text-sm">{diff.summary || '无变更'}</div>
              </div>
            </CardContent>
          </Card>

          {/* 详细差异 */}
          <Tabs defaultValue="topology" className="space-y-4">
            <TabsList>
              <TabsTrigger value="topology">拓扑差异</TabsTrigger>
              <TabsTrigger value="input_schema">输入 Schema</TabsTrigger>
              <TabsTrigger value="output_schema">输出 Schema</TabsTrigger>
              <TabsTrigger value="dependencies">依赖关系</TabsTrigger>
              <TabsTrigger value="code_stats">代码统计</TabsTrigger>
            </TabsList>

            <TabsContent value="topology">
              <Card>
                <CardHeader>
                  <CardTitle>拓扑图差异</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    {diff.diff.topology.added_nodes.length > 0 && (
                      <div>
                        <div className="text-sm font-medium text-green-600 mb-2">
                          新增节点 ({diff.diff.topology.added_nodes.length})
                        </div>
                        <JsonViewer data={diff.diff.topology.added_nodes} />
                      </div>
                    )}
                    {diff.diff.topology.removed_nodes.length > 0 && (
                      <div>
                        <div className="text-sm font-medium text-red-600 mb-2">
                          删除节点 ({diff.diff.topology.removed_nodes.length})
                        </div>
                        <JsonViewer data={diff.diff.topology.removed_nodes} />
                      </div>
                    )}
                    {diff.diff.topology.modified_nodes.length > 0 && (
                      <div>
                        <div className="text-sm font-medium text-yellow-600 mb-2">
                          修改节点 ({diff.diff.topology.modified_nodes.length})
                        </div>
                        <JsonViewer data={diff.diff.topology.modified_nodes} />
                      </div>
                    )}
                    {diff.diff.topology.added_edges.length > 0 && (
                      <div>
                        <div className="text-sm font-medium text-green-600 mb-2">
                          新增边 ({diff.diff.topology.added_edges.length})
                        </div>
                        <JsonViewer data={diff.diff.topology.added_edges} />
                      </div>
                    )}
                    {diff.diff.topology.removed_edges.length > 0 && (
                      <div>
                        <div className="text-sm font-medium text-red-600 mb-2">
                          删除边 ({diff.diff.topology.removed_edges.length})
                        </div>
                        <JsonViewer data={diff.diff.topology.removed_edges} />
                      </div>
                    )}
                    {diff.diff.topology.added_nodes.length === 0 &&
                      diff.diff.topology.removed_nodes.length === 0 &&
                      diff.diff.topology.modified_nodes.length === 0 &&
                      diff.diff.topology.added_edges.length === 0 &&
                      diff.diff.topology.removed_edges.length === 0 && (
                        <div className="py-4 text-center text-muted-foreground">拓扑图无差异</div>
                      )}
                  </div>
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="input_schema">
              <Card>
                <CardHeader>
                  <CardTitle>输入 Schema 差异</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    {diff.diff.input_schema.added_fields.length > 0 && (
                      <div>
                        <div className="text-sm font-medium text-green-600 mb-2">
                          新增字段 ({diff.diff.input_schema.added_fields.length})
                        </div>
                        <JsonViewer data={diff.diff.input_schema.added_fields} />
                      </div>
                    )}
                    {diff.diff.input_schema.removed_fields.length > 0 && (
                      <div>
                        <div className="text-sm font-medium text-red-600 mb-2">
                          删除字段 ({diff.diff.input_schema.removed_fields.length})
                        </div>
                        <JsonViewer data={diff.diff.input_schema.removed_fields} />
                      </div>
                    )}
                    {diff.diff.input_schema.modified_fields.length > 0 && (
                      <div>
                        <div className="text-sm font-medium text-yellow-600 mb-2">
                          修改字段 ({diff.diff.input_schema.modified_fields.length})
                        </div>
                        <JsonViewer data={diff.diff.input_schema.modified_fields} />
                      </div>
                    )}
                    {diff.diff.input_schema.added_fields.length === 0 &&
                      diff.diff.input_schema.removed_fields.length === 0 &&
                      diff.diff.input_schema.modified_fields.length === 0 && (
                        <div className="py-4 text-center text-muted-foreground">输入 Schema 无差异</div>
                      )}
                  </div>
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="output_schema">
              <Card>
                <CardHeader>
                  <CardTitle>输出 Schema 差异</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    {diff.diff.output_schema.added_fields.length > 0 && (
                      <div>
                        <div className="text-sm font-medium text-green-600 mb-2">
                          新增字段 ({diff.diff.output_schema.added_fields.length})
                        </div>
                        <JsonViewer data={diff.diff.output_schema.added_fields} />
                      </div>
                    )}
                    {diff.diff.output_schema.removed_fields.length > 0 && (
                      <div>
                        <div className="text-sm font-medium text-red-600 mb-2">
                          删除字段 ({diff.diff.output_schema.removed_fields.length})
                        </div>
                        <JsonViewer data={diff.diff.output_schema.removed_fields} />
                      </div>
                    )}
                    {diff.diff.output_schema.modified_fields.length > 0 && (
                      <div>
                        <div className="text-sm font-medium text-yellow-600 mb-2">
                          修改字段 ({diff.diff.output_schema.modified_fields.length})
                        </div>
                        <JsonViewer data={diff.diff.output_schema.modified_fields} />
                      </div>
                    )}
                    {diff.diff.output_schema.added_fields.length === 0 &&
                      diff.diff.output_schema.removed_fields.length === 0 &&
                      diff.diff.output_schema.modified_fields.length === 0 && (
                        <div className="py-4 text-center text-muted-foreground">输出 Schema 无差异</div>
                      )}
                  </div>
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="dependencies">
              <Card>
                <CardHeader>
                  <CardTitle>依赖关系差异</CardTitle>
                </CardHeader>
                <CardContent>
                  {diff.diff.dependencies.changed ? (
                    <div className="grid gap-4 md:grid-cols-2">
                      <div>
                        <div className="text-sm font-medium mb-2">左侧版本</div>
                        <JsonViewer data={diff.diff.dependencies.left} />
                      </div>
                      <div>
                        <div className="text-sm font-medium mb-2">右侧版本</div>
                        <JsonViewer data={diff.diff.dependencies.right} />
                      </div>
                    </div>
                  ) : (
                    <div className="py-4 text-center text-muted-foreground">依赖关系无差异</div>
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="code_stats">
              <Card>
                <CardHeader>
                  <CardTitle>代码统计差异</CardTitle>
                </CardHeader>
                <CardContent>
                  <div className="space-y-4">
                    <div className="grid gap-4 md:grid-cols-2">
                      <div>
                        <div className="text-sm font-medium mb-2">左侧版本</div>
                        <JsonViewer data={diff.diff.code_stats.left} />
                      </div>
                      <div>
                        <div className="text-sm font-medium mb-2">右侧版本</div>
                        <JsonViewer data={diff.diff.code_stats.right} />
                      </div>
                    </div>
                    <div className="border-t pt-4">
                      <div className="text-sm font-medium mb-2">差异统计</div>
                      <div className="space-y-1 text-sm">
                        <div>
                          文件数: {diff.diff.code_stats.files_diff > 0 ? '+' : ''}
                          {diff.diff.code_stats.files_diff}
                        </div>
                        <div>
                          代码行数: {diff.diff.code_stats.lines_diff > 0 ? '+' : ''}
                          {diff.diff.code_stats.lines_diff}
                        </div>
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </div>
      ) : (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            请选择两个版本进行对比
          </CardContent>
        </Card>
      )}
    </div>
  );
}
