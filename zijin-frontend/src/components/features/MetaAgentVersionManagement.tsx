/**
 * Meta-Agent 版本管理组件
 * 包含运行时状态、版本列表、版本详情和版本对比功能
 */
'use client';

import React, { useState, useEffect } from 'react';
import { metaAgentApi } from '@/lib/api/meta-agent/client';
import type { SnapshotRead, RuntimeInfo, SnapshotListResponse } from '@/lib/api/meta-agent/types';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsList, TabsTrigger, TabsContent } from '@/components/ui/tabs';
import { RefreshCw, Tag, GitBranch, Calendar, User, GitCommit } from 'lucide-react';
import { VersionList } from './version-management/VersionList';
import { VersionDetail } from './version-management/VersionDetail';
import { VersionCompare } from './version-management/VersionCompare';
import { ReleaseVersionDialog } from './version-management/ReleaseVersionDialog';
import { DesignVersionDialog } from './version-management/DesignVersionDialog';
import { RuntimeInfoCard } from './version-management/RuntimeInfoCard';

interface MetaAgentVersionManagementProps {
  agentId: string;
}

export function MetaAgentVersionManagement({ agentId }: MetaAgentVersionManagementProps) {
  const [runtimeInfo, setRuntimeInfo] = useState<RuntimeInfo | null>(null);
  const [versions, setVersions] = useState<SnapshotRead[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [selectedVersion, setSelectedVersion] = useState<string | null>(null);
  const [compareLeft, setCompareLeft] = useState<string | null>(null);
  const [compareRight, setCompareRight] = useState<string | null>(null);
  const [releaseDialogOpen, setReleaseDialogOpen] = useState(false);
  const [designDialogOpen, setDesignDialogOpen] = useState(false);
  const [versionType, setVersionType] = useState<'all' | 'design' | 'release'>('all');
  const [page, setPage] = useState(1);
  const [total, setTotal] = useState(0);
  const [activeTab, setActiveTab] = useState<'list' | 'compare'>('list');
  const pageSize = 20;

  // 加载运行时信息
  const loadRuntimeInfo = async () => {
    try {
      const info = await metaAgentApi.getRuntimeInfo(agentId);
      setRuntimeInfo(info);
    } catch (error) {
      console.error('Failed to load runtime info:', error);
      showErrorToast(error, '加载运行时信息失败');
    }
  };

  // 加载版本列表
  const loadVersions = async () => {
    try {
      const response = await metaAgentApi.listVersions(agentId, {
        type: versionType === 'all' ? undefined : versionType,
        page,
        page_size: pageSize,
      });
      setVersions(response.items);
      setTotal(response.total);
    } catch (error) {
      console.error('Failed to load versions:', error);
      showErrorToast(error, '加载版本列表失败');
    }
  };

  // 初始加载
  useEffect(() => {
    if (!agentId) return;
    
    async function load() {
      setLoading(true);
      await Promise.all([loadRuntimeInfo(), loadVersions()]);
      setLoading(false);
    }
    load();
    // 注意：不在依赖中包含 loadRuntimeInfo 和 loadVersions，避免重复加载
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [agentId]);

  // 当版本类型或页码变化时重新加载（不包括初始加载）
  useEffect(() => {
    if (!agentId || loading) return; // 避免初始加载时重复调用
    
    loadVersions();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [versionType, page]);

  // 刷新
  const handleRefresh = async () => {
    setRefreshing(true);
    await Promise.all([loadRuntimeInfo(), loadVersions()]);
    setRefreshing(false);
    showSuccessToast('已刷新');
  };

  // 发布版本成功回调
  const handleReleaseSuccess = () => {
    setReleaseDialogOpen(false);
    loadRuntimeInfo();
    loadVersions();
    showSuccessToast('发布版本成功');
  };

  // 创建设计版本成功回调
  const handleDesignSuccess = () => {
    setDesignDialogOpen(false);
    loadVersions();
    showSuccessToast('创建设计版本成功');
  };

  if (loading) {
    return (
      <div className="p-6 text-center text-muted-foreground">
        <RefreshCw className="w-6 h-6 animate-spin mx-auto mb-2" />
        加载中...
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* 运行时状态 */}
      {runtimeInfo && (
        <RuntimeInfoCard
          runtimeInfo={runtimeInfo}
          onReleaseClick={() => setReleaseDialogOpen(true)}
          onRefresh={handleRefresh}
          refreshing={refreshing}
        />
      )}

      {/* 版本管理标签页 */}
      <Tabs value={activeTab} onValueChange={(v) => setActiveTab(v as any)} className="space-y-4">
        <div className="flex items-center justify-between">
          <TabsList>
            <TabsTrigger value="list">版本历史</TabsTrigger>
            <TabsTrigger value="compare">版本对比</TabsTrigger>
          </TabsList>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setDesignDialogOpen(true)}
          >
            创建设计版本
          </Button>
        </div>

        {/* 版本列表 */}
        <TabsContent value="list" className="space-y-4">
          <VersionList
            agentId={agentId}
            versions={versions}
            total={total}
            page={page}
            pageSize={pageSize}
            versionType={versionType}
            onVersionTypeChange={setVersionType}
            onPageChange={setPage}
            onVersionClick={(versionId) => setSelectedVersion(versionId)}
            onCompareClick={(versionId) => {
              setCompareLeft(versionId);
              setCompareRight(null);
              setActiveTab('compare');
            }}
          />
        </TabsContent>

        {/* 版本对比 */}
        <TabsContent value="compare" className="space-y-4">
          <VersionCompare
            agentId={agentId}
            leftSnapshotId={compareLeft}
            rightSnapshotId={compareRight}
            onLeftChange={setCompareLeft}
            onRightChange={setCompareRight}
            versions={versions}
          />
        </TabsContent>
      </Tabs>

      {/* 版本详情对话框 */}
      {selectedVersion && (
        <VersionDetail
          agentId={agentId}
          snapshotId={selectedVersion}
          open={!!selectedVersion}
          onClose={() => setSelectedVersion(null)}
        />
      )}

      {/* 发布版本对话框 */}
      <ReleaseVersionDialog
        agentId={agentId}
        open={releaseDialogOpen}
        onClose={() => setReleaseDialogOpen(false)}
        onSuccess={handleReleaseSuccess}
        latestReleaseVersion={runtimeInfo?.latest_release?.version}
      />

      {/* 创建设计版本对话框 */}
      <DesignVersionDialog
        agentId={agentId}
        open={designDialogOpen}
        onClose={() => setDesignDialogOpen(false)}
        onSuccess={handleDesignSuccess}
      />
    </div>
  );
}
