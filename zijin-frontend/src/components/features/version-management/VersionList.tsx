/**
 * 版本列表组件
 */
'use client';

import React from 'react';
import type { SnapshotRead } from '@/lib/api/meta-agent/types';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/Button';
import { Tabs, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Tag, Eye, GitBranch, Calendar, User, GitCommit, Package } from 'lucide-react';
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

interface VersionListProps {
  agentId: string;
  versions: SnapshotRead[];
  total: number;
  page: number;
  pageSize: number;
  versionType: 'all' | 'design' | 'release';
  onVersionTypeChange: (type: 'all' | 'design' | 'release') => void;
  onPageChange: (page: number) => void;
  onVersionClick: (versionId: string) => void;
  onCompareClick: (versionId: string) => void;
}

export function VersionList({
  versions,
  total,
  page,
  pageSize,
  versionType,
  onVersionTypeChange,
  onPageChange,
  onVersionClick,
  onCompareClick,
}: VersionListProps) {
  const formatDate = (dateStr: string) => {
    try {
      return formatDistanceToNow(new Date(dateStr));
    } catch {
      return dateStr;
    }
  };

  const formatVersionType = (type: string) => {
    return type === 'design' ? '📝 设计版本' : '📦 发布版本';
  };

  const totalPages = Math.ceil(total / pageSize);

  return (
    <div className="space-y-4">
      {/* 类型过滤 */}
      <Tabs value={versionType} onValueChange={(v) => onVersionTypeChange(v as any)}>
        <TabsList>
          <TabsTrigger value="all">全部</TabsTrigger>
          <TabsTrigger value="design">设计版本</TabsTrigger>
          <TabsTrigger value="release">发布版本</TabsTrigger>
        </TabsList>
      </Tabs>

      {/* 版本列表 */}
      <div className="space-y-3">
        {versions.length === 0 ? (
          <Card>
            <CardContent className="py-12 text-center text-muted-foreground">
              暂无版本记录
            </CardContent>
          </Card>
        ) : (
          versions.map((version) => (
            <Card key={version.id} className="hover:shadow-md transition-shadow">
              <CardContent className="p-4">
                <div className="flex items-start justify-between">
                  <div className="flex-1 space-y-3">
                    <div className="flex items-center gap-3">
                      <div className="flex items-center gap-2">
                        {version.snapshot_type === 'design' ? (
                          <Tag className="w-5 h-5 text-blue-600" />
                        ) : (
                          <Package className="w-5 h-5 text-green-600" />
                        )}
                        <span className="font-semibold">{formatVersionType(version.snapshot_type)}</span>
                      </div>
                      <Badge variant="outline" className="font-mono">
                        {version.git_tag}
                      </Badge>
                      <Badge variant="secondary">{version.version}</Badge>
                      {version.source === 'ai_generated' && (
                        <Badge variant="secondary" className="text-xs">AI 生成</Badge>
                      )}
                    </div>

                    {version.description && (
                      <div className="text-sm text-foreground">{version.description}</div>
                    )}

                    <div className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
                      <span className="flex items-center gap-1">
                        <GitCommit className="w-3 h-3" />
                        {version.git_commit_sha.substring(0, 8)}
                      </span>
                      {version.topology_snapshot?.nodes && (
                        <span>
                          节点: {version.topology_snapshot.nodes.length}
                        </span>
                      )}
                      {version.input_schema?.properties && (
                        <span>
                          输入: {Object.keys(version.input_schema.properties).length}
                        </span>
                      )}
                      {version.output_schema?.properties && (
                        <span>
                          输出: {Object.keys(version.output_schema.properties).length}
                        </span>
                      )}
                      {version.code_stats && (
                        <span>
                          代码: {version.code_stats.total_files} 文件, {version.code_stats.total_lines} 行
                        </span>
                      )}
                      <span className="flex items-center gap-1">
                        <Calendar className="w-3 h-3" />
                        {formatDate(version.created_at)}
                      </span>
                      {version.created_by && (
                        <span className="flex items-center gap-1">
                          <User className="w-3 h-3" />
                          {version.created_by}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex gap-2 ml-4">
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => onVersionClick(version.id)}
                    >
                      <Eye className="w-4 h-4 mr-1" />
                      查看详情
                    </Button>
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => onCompareClick(version.id)}
                    >
                      <GitBranch className="w-4 h-4 mr-1" />
                      对比
                    </Button>
                  </div>
                </div>
              </CardContent>
            </Card>
          ))
        )}
      </div>

      {/* 分页 */}
      {totalPages > 1 && (
        <div className="flex items-center justify-between">
          <div className="text-sm text-muted-foreground">
            共 {total} 个版本，第 {page} / {totalPages} 页
          </div>
          <div className="flex gap-2">
            <Button
              variant="outline"
              size="sm"
              onClick={() => onPageChange(page - 1)}
              disabled={page <= 1}
            >
              上一页
            </Button>
            <Button
              variant="outline"
              size="sm"
              onClick={() => onPageChange(page + 1)}
              disabled={page >= totalPages}
            >
              下一页
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
