/**
 * 发布版本对话框组件
 */
'use client';

import React, { useState, useEffect } from 'react';
import { metaAgentApi } from '@/lib/api/meta-agent/client';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogFooter,
} from '@/components/ui/Dialog';
import { Button } from '@/components/ui/Button';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
import { Card, CardContent } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { GitCommit, Tag, AlertCircle } from 'lucide-react';
import { Select, SelectTrigger, SelectValue, SelectContent, SelectItem } from '@/components/ui/select';
import type { RuntimeInfo } from '@/lib/api/meta-agent/types';

interface ReleaseVersionDialogProps {
  agentId: string;
  open: boolean;
  onClose: () => void;
  onSuccess: () => void;
  latestReleaseVersion?: string;
}

export function ReleaseVersionDialog({
  agentId,
  open,
  onClose,
  onSuccess,
  latestReleaseVersion,
}: ReleaseVersionDialogProps) {
  const [version, setVersion] = useState('');
  const [description, setDescription] = useState('');
  const [baseCommit, setBaseCommit] = useState('');
  const [loading, setLoading] = useState(false);
  const [runtimeInfo, setRuntimeInfo] = useState<RuntimeInfo | null>(null);

  useEffect(() => {
    if (open) {
      loadRuntimeInfo();
      // 自动生成下一个版本号
      if (latestReleaseVersion) {
        const nextVersion = getNextVersion(latestReleaseVersion);
        setVersion(nextVersion);
      } else {
        setVersion('v1.0');
      }
    } else {
      // 关闭时重置
      setVersion('');
      setDescription('');
      setBaseCommit('');
    }
  }, [open, latestReleaseVersion]);

  const loadRuntimeInfo = async () => {
    try {
      const info = await metaAgentApi.getRuntimeInfo(agentId);
      setRuntimeInfo(info);
      setBaseCommit(info.latest_commit.sha);
    } catch (error) {
      console.error('Failed to load runtime info:', error);
    }
  };

  const getNextVersion = (currentVersion: string): string => {
    // 简单的版本号递增逻辑
    const match = currentVersion.match(/v?(\d+)\.(\d+)/);
    if (match) {
      const major = parseInt(match[1], 10);
      const minor = parseInt(match[2], 10);
      return `v${major}.${minor + 1}`;
    }
    return 'v1.0';
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!version.trim()) {
      showErrorToast('请输入版本号');
      return;
    }

    if (!description.trim()) {
      showErrorToast('请输入版本说明');
      return;
    }

    setLoading(true);
    try {
      await metaAgentApi.createReleaseVersion(agentId, {
        version: version.trim(),
        description: description.trim(),
        base_commit: baseCommit || undefined,
      });
      onSuccess();
    } catch (error) {
      showErrorToast(error, '发布版本失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Tag className="w-5 h-5" />
            发布新版本
          </DialogTitle>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-6">
          {/* 基于提交 */}
          {runtimeInfo && (
            <div className="space-y-2">
              <Label>基于提交</Label>
              <Card>
                <CardContent className="p-3">
                  <div className="flex items-center justify-between">
                    <div className="flex-1">
                      <div className="flex items-center gap-2 mb-1">
                        <GitCommit className="w-4 h-4 text-muted-foreground" />
                        <code className="text-sm font-mono">
                          {runtimeInfo.latest_commit.sha.substring(0, 8)}
                        </code>
                        <Badge variant="secondary" className="text-xs">main HEAD</Badge>
                      </div>
                      <div className="text-sm text-muted-foreground">
                        {runtimeInfo.latest_commit.message}
                      </div>
                    </div>
                  </div>
                </CardContent>
              </Card>
            </div>
          )}

          {/* 版本号 */}
          <div className="space-y-2">
            <Label htmlFor="version">
              版本号 <span className="text-red-500">*</span>
            </Label>
            <Input
              id="version"
              value={version}
              onChange={(e) => setVersion(e.target.value)}
              placeholder="v1.0"
              required
            />
            {latestReleaseVersion && (
              <div className="text-xs text-muted-foreground">
                上一个版本: {latestReleaseVersion}
              </div>
            )}
          </div>

          {/* 版本说明 */}
          <div className="space-y-2">
            <Label htmlFor="description">
              版本说明 <span className="text-red-500">*</span>
            </Label>
            <Textarea
              id="description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="描述本次版本的主要变更..."
              rows={4}
              required
            />
          </div>

          {/* 预览变更提示 */}
          {runtimeInfo?.latest_release && (
            <div className="bg-blue-50 dark:bg-blue-900/20 border border-blue-200 dark:border-blue-800 rounded-lg p-3">
              <div className="flex items-start gap-2">
                <AlertCircle className="w-5 h-5 text-blue-600 dark:text-blue-500 mt-0.5" />
                <div className="flex-1 text-sm">
                  <div className="font-medium text-blue-800 dark:text-blue-200 mb-1">
                    提示
                  </div>
                  <div className="text-blue-700 dark:text-blue-300">
                    发布后，系统将对比当前代码与最新发布版本（{runtimeInfo.latest_release.version}）的差异。
                  </div>
                </div>
              </div>
            </div>
          )}

          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose} disabled={loading}>
              取消
            </Button>
            <Button type="submit" disabled={loading || !version.trim() || !description.trim()}>
              {loading ? '发布中...' : '发布'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
