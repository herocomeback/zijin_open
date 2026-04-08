/**
 * 运行时信息卡片组件
 */
'use client';

import React from 'react';
import { RuntimeInfo } from '@/lib/api/meta-agent/types';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { RefreshCw, GitBranch, GitCommit, Calendar, Tag, AlertCircle, User } from 'lucide-react';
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

interface RuntimeInfoCardProps {
  runtimeInfo: RuntimeInfo;
  onReleaseClick: () => void;
  onRefresh: () => void;
  refreshing: boolean;
}

export function RuntimeInfoCard({
  runtimeInfo,
  onReleaseClick,
  onRefresh,
  refreshing,
}: RuntimeInfoCardProps) {
  const formatDate = (dateStr: string) => {
    try {
      return formatDistanceToNow(new Date(dateStr));
    } catch {
      return dateStr;
    }
  };

  // 检查是否有未发布的提交：比较当前最新 commit SHA 和最新发布版本的 commit_hash
  const hasUnpublishedCommits = runtimeInfo.latest_release
    ? runtimeInfo.latest_commit.sha !== (runtimeInfo.latest_release.commit_hash || '')
    : true;

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <GitBranch className="w-5 h-5" />
            运行时状态
          </CardTitle>
          <div className="flex gap-2">
            <Button variant="outline" size="sm" onClick={onRefresh} disabled={refreshing}>
              <RefreshCw className={`w-4 h-4 mr-2 ${refreshing ? 'animate-spin' : ''}`} />
              刷新
            </Button>
            {hasUnpublishedCommits && (
              <Button size="sm" onClick={onReleaseClick}>
                <Tag className="w-4 h-4 mr-2" />
                发布新版本
              </Button>
            )}
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div className="grid gap-4 md:grid-cols-2">
          <div className="space-y-2">
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <GitBranch className="w-4 h-4" />
              分支
            </div>
            <div className="font-mono">{runtimeInfo.branch}</div>
          </div>

          <div className="space-y-2">
            <div className="flex items-center gap-2 text-sm text-muted-foreground">
              <Tag className="w-4 h-4" />
              最新发布
            </div>
            {runtimeInfo.latest_release ? (
              <div>
                <Badge variant="outline">{runtimeInfo.latest_release.version}</Badge>
                <span className="text-xs text-muted-foreground ml-2">
                  {formatDate(runtimeInfo.latest_release.released_at)}
                </span>
              </div>
            ) : (
              <div className="text-muted-foreground">暂无发布版本</div>
            )}
          </div>
        </div>

        <div className="space-y-2 border-t pt-4">
          <div className="flex items-center gap-2 text-sm font-medium">
            <GitCommit className="w-4 h-4" />
            最新提交
          </div>
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <code className="text-xs bg-muted px-2 py-1 rounded font-mono">
                {runtimeInfo.latest_commit.sha.substring(0, 8)}
              </code>
              {hasUnpublishedCommits && (
                <Badge variant="secondary" className="text-xs">
                  <AlertCircle className="w-3 h-3 mr-1" />
                  未发布
                </Badge>
              )}
            </div>
            <div className="text-sm">{runtimeInfo.latest_commit.message}</div>
            <div className="flex items-center gap-4 text-xs text-muted-foreground">
              <span className="flex items-center gap-1">
                <User className="w-3 h-3" />
                {runtimeInfo.latest_commit.author}
              </span>
              <span className="flex items-center gap-1">
                <Calendar className="w-3 h-3" />
                {formatDate(runtimeInfo.latest_commit.date)}
              </span>
            </div>
          </div>
        </div>

        {hasUnpublishedCommits && (
          <div className="bg-yellow-50 dark:bg-yellow-900/20 border border-yellow-200 dark:border-yellow-800 rounded-lg p-3">
            <div className="flex items-start gap-2">
              <AlertCircle className="w-5 h-5 text-yellow-600 dark:text-yellow-500 mt-0.5" />
              <div className="flex-1">
                <div className="text-sm font-medium text-yellow-800 dark:text-yellow-200">
                  有未发布的提交
                </div>
                <div className="text-xs text-yellow-700 dark:text-yellow-300 mt-1">
                  当前 main 分支有新的提交尚未发布为版本，建议及时发布。
                </div>
              </div>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
