/**
 * Agent 版本对比组件
 */
'use client';

import React, { useState, useEffect } from 'react';
import dynamic from 'next/dynamic';

import {
  compareAgentVersions,
  getAgents,
  type AgentVersionCompareResponse,
  type AgentRead,
  type AgentPromptSnapshot,
} from '@/lib/api/registry/endpoints';
import { RegistryError } from '@/lib/api/registry/client';
import { showErrorToast } from '@/lib/toast';
import { useAgentPrompts } from '@/hooks/useAgentPrompts';
import { Button } from '@/components/ui/Button';
import { Select, SelectTrigger, SelectContent, SelectItem, SelectValue } from '@/components/ui/select';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { JsonViewer } from '@/components/ui/JsonViewer';

const ReactDiffViewer = dynamic(() => import('react-diff-viewer-continued'), { ssr: false });

interface AgentVersionCompareProps {
  agentId: string;
  currentVersion: string;
  module: string;
  initialVersion1?: string;
  initialVersion2?: string;
  onVersionSelectionChange?: (version1: string, version2: string) => void;
  /** 紧凑模式 - 用于侧边栏等空间受限的场景 */
  compact?: boolean;
}

export function AgentVersionCompare({
  agentId,
  currentVersion,
  module,
  initialVersion1,
  initialVersion2,
  onVersionSelectionChange,
  compact = false,
}: AgentVersionCompareProps) {
  const [versions, setVersions] = useState<AgentRead[]>([]);
  const [selectedVersion1, setSelectedVersion1] = useState<string>(currentVersion);
  const [selectedVersion2, setSelectedVersion2] = useState<string>('');
  const [compareResult, setCompareResult] = useState<AgentVersionCompareResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isLoadingVersions, setIsLoadingVersions] = useState(true);

  // 加载所有版本
  useEffect(() => {
    async function fetchVersions() {
      setIsLoadingVersions(true);
      try {
        const response = await getAgents({
          module,
          search: agentId,
          limit: 100,
        });
        // 过滤出相同 agent_id 的所有版本
        const filtered = response.agents
          .filter((a) => a.agent_id === agentId)
          .sort((a, b) => {
            // 简单版本排序（可以改进为语义化版本排序）
            return b.version.localeCompare(a.version);
          });
        setVersions(filtered);
        if (filtered.length > 0 && !selectedVersion2) {
          // 默认选择第一个不同的版本
          const otherVersion = filtered.find((v) => v.version !== currentVersion);
          if (otherVersion) {
            setSelectedVersion2(otherVersion.version);
          }
        }
      } catch (err) {
        showErrorToast(err, '加载版本列表失败');
      } finally {
        setIsLoadingVersions(false);
      }
    }

    fetchVersions();
  }, [agentId, module, currentVersion, selectedVersion2]);

  // 同步初始版本
  useEffect(() => {
    setSelectedVersion1((prev) => {
      if (initialVersion1 && initialVersion1 !== prev) {
        return initialVersion1;
      }
      return prev || currentVersion;
    });
  }, [initialVersion1, currentVersion]);

  useEffect(() => {
    setSelectedVersion2((prev) => {
      if (initialVersion2 && initialVersion2 !== prev) {
        return initialVersion2;
      }
      return prev;
    });
  }, [initialVersion2]);

  useEffect(() => {
    if (selectedVersion1 && selectedVersion2 && onVersionSelectionChange) {
      onVersionSelectionChange(selectedVersion1, selectedVersion2);
    }
  }, [selectedVersion1, selectedVersion2, onVersionSelectionChange]);

  const promptsVersion1 = useAgentPrompts(agentId, selectedVersion1 || currentVersion);
  const promptsVersion2 = useAgentPrompts(agentId, selectedVersion2 || undefined);

  // 执行对比
  const handleCompare = async () => {
    if (!selectedVersion1 || !selectedVersion2) {
      showErrorToast('请选择两个版本进行对比');
      return;
    }

    setIsLoading(true);
    try {
      const result = await compareAgentVersions(agentId, selectedVersion1, selectedVersion2);
      setCompareResult(result);
    } catch (err) {
      showErrorToast(err, '版本对比失败');
    } finally {
      setIsLoading(false);
    }
  };

  // 紧凑模式 - 只显示版本选择器和摘要
  if (compact) {
    return (
      <div className="space-y-3">
        <div className="space-y-2">
          <div>
            <label className="text-xs text-muted-foreground mb-1 block">对比版本</label>
            <Select value={selectedVersion2} onValueChange={setSelectedVersion2}>
              <SelectTrigger className="h-8 text-sm">
                <SelectValue placeholder="选择版本" />
              </SelectTrigger>
              <SelectContent>
                {versions
                  .filter((v) => v.version !== currentVersion)
                  .map((v) => (
                    <SelectItem key={v.version} value={v.version}>
                      v{v.version}
                    </SelectItem>
                  ))}
              </SelectContent>
            </Select>
          </div>
          <Button
            size="sm"
            className="w-full"
            onClick={handleCompare}
            disabled={isLoading || !selectedVersion2}
          >
            {isLoading ? '对比中...' : '开始对比'}
          </Button>
        </div>

        {/* 紧凑模式下的对比结果摘要 */}
        {compareResult && (
          <div className="space-y-2 pt-2 border-t">
            <div className="text-xs text-muted-foreground">
              v{selectedVersion1} vs v{selectedVersion2}
            </div>
            {compareResult.diffs.length === 0 &&
            compareResult.node_config_diffs.length === 0 &&
            compareResult.prompt_binding_diffs.length === 0 &&
            (!compareResult.prompt_changes ||
              Object.values(compareResult.prompt_changes).every((diff) => !diff.changed)) ? (
              <p className="text-sm text-muted-foreground">无差异</p>
            ) : (
              <div className="space-y-1">
                {compareResult.diffs.length > 0 && (
                  <div className="flex items-center justify-between text-sm">
                    <span>基础字段</span>
                    <Badge variant="outline" className="text-xs">
                      {compareResult.diffs.length} 处变更
                    </Badge>
                  </div>
                )}
                {compareResult.node_config_diffs.length > 0 && (
                  <div className="flex items-center justify-between text-sm">
                    <span>节点配置</span>
                    <Badge variant="outline" className="text-xs">
                      {compareResult.node_config_diffs.length} 处变更
                    </Badge>
                  </div>
                )}
                {compareResult.prompt_changes &&
                  Object.values(compareResult.prompt_changes).some((diff) => diff.changed) && (
                    <div className="flex items-center justify-between text-sm">
                      <span>Prompt 内容</span>
                      <Badge variant="outline" className="text-xs">
                        {Object.values(compareResult.prompt_changes).filter((diff) => diff.changed).length} 处变更
                      </Badge>
                    </div>
                  )}
              </div>
            )}
          </div>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* 版本选择器 */}
      <Card>
        <CardHeader>
          <CardTitle>版本对比</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="text-sm font-medium text-gray-700 mb-2 block">版本 1</label>
              <Select value={selectedVersion1} onValueChange={setSelectedVersion1}>
                <SelectTrigger>
                  <SelectValue placeholder="选择版本" />
                </SelectTrigger>
                <SelectContent>
                  {versions.map((v) => (
                    <SelectItem key={v.version} value={v.version}>
                      {v.version} {v.version === currentVersion && '(当前)'}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
            <div>
              <label className="text-sm font-medium text-gray-700 mb-2 block">版本 2</label>
              <Select value={selectedVersion2} onValueChange={setSelectedVersion2}>
                <SelectTrigger>
                  <SelectValue placeholder="选择版本" />
                </SelectTrigger>
                <SelectContent>
                  {versions.map((v) => (
                    <SelectItem key={v.version} value={v.version}>
                      {v.version} {v.version === currentVersion && '(当前)'}
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
            </div>
          </div>
          <Button onClick={handleCompare} disabled={isLoading || !selectedVersion1 || !selectedVersion2}>
            {isLoading ? '对比中...' : '开始对比'}
          </Button>
        </CardContent>
      </Card>

      {/* 对比结果 */}
      {compareResult && (
        <div className="space-y-4">
          {/* 基础字段差异 */}
          {compareResult.diffs.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>基础字段差异</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {compareResult.diffs.map((diff, idx) => (
                    <div key={idx} className="border rounded p-3">
                      <div className="flex items-center gap-2 mb-2">
                        <Badge
                          variant={
                            diff.change_type === 'added'
                              ? 'default'
                              : diff.change_type === 'removed'
                              ? 'destructive'
                              : 'outline'
                          }
                        >
                          {diff.change_type === 'added' ? '新增' : diff.change_type === 'removed' ? '删除' : '修改'}
                        </Badge>
                        <span className="font-medium">{diff.field}</span>
                      </div>
                      {diff.change_type === 'removed' && (
                        <div className="text-sm text-red-600">
                          <div className="font-medium">旧值：</div>
                          <JsonViewer data={diff.old_value} />
                        </div>
                      )}
                      {diff.change_type === 'added' && (
                        <div className="text-sm text-green-600">
                          <div className="font-medium">新值：</div>
                          <JsonViewer data={diff.new_value} />
                        </div>
                      )}
                      {diff.change_type === 'modified' && (
                        <div className="grid grid-cols-2 gap-4">
                          <div className="text-sm text-red-600">
                            <div className="font-medium">旧值：</div>
                            <JsonViewer data={diff.old_value} />
                          </div>
                          <div className="text-sm text-green-600">
                            <div className="font-medium">新值：</div>
                            <JsonViewer data={diff.new_value} />
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}

          {/* 节点配置差异 */}
          {compareResult.node_config_diffs.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>节点配置差异</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {compareResult.node_config_diffs.map((diff, idx) => (
                    <div key={idx} className="border rounded p-3">
                      <div className="flex items-center gap-2 mb-2">
                        <Badge
                          variant={
                            diff.change_type === 'added'
                              ? 'default'
                              : diff.change_type === 'removed'
                              ? 'destructive'
                              : 'outline'
                          }
                        >
                          {diff.change_type === 'added' ? '新增' : diff.change_type === 'removed' ? '删除' : '修改'}
                        </Badge>
                        <span className="font-medium">节点: {diff.node_id}</span>
                      </div>
                      {diff.change_type === 'removed' && diff.config && (
                        <div className="text-sm">
                          <JsonViewer data={diff.config} />
                        </div>
                      )}
                      {diff.change_type === 'added' && diff.config && (
                        <div className="text-sm">
                          <JsonViewer data={diff.config} />
                        </div>
                      )}
                      {diff.change_type === 'modified' && (
                        <div className="grid grid-cols-2 gap-4">
                          <div className="text-sm text-red-600">
                            <div className="font-medium">旧配置：</div>
                            <JsonViewer data={diff.old_config} />
                          </div>
                          <div className="text-sm text-green-600">
                            <div className="font-medium">新配置：</div>
                            <JsonViewer data={diff.new_config} />
                          </div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}

          {/* Prompt 绑定差异 */}
          {compareResult.prompt_binding_diffs.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Prompt 绑定差异</CardTitle>
              </CardHeader>
              <CardContent>
                <div className="space-y-3">
                  {compareResult.prompt_binding_diffs.map((diff, idx) => (
                    <div key={idx} className="border rounded p-3">
                      <div className="flex items-center gap-2 mb-2">
                        <Badge
                          variant={
                            diff.change_type === 'added'
                              ? 'default'
                              : diff.change_type === 'removed'
                              ? 'destructive'
                              : 'outline'
                          }
                        >
                          {diff.change_type === 'added' ? '新增' : diff.change_type === 'removed' ? '删除' : '修改'}
                        </Badge>
                        <span className="font-medium">
                          节点: {diff.node_id} - Prompt: {diff.prompt_name}
                        </span>
                      </div>
                      {diff.change_type === 'modified' && (
                        <div className="text-sm">
                          <div>版本变更: {diff.old_version} → {diff.new_version}</div>
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              </CardContent>
            </Card>
          )}

          {/* Prompt 内容差异 */}
          {compareResult.prompt_changes && Object.keys(compareResult.prompt_changes).length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Prompt 内容差异</CardTitle>
              </CardHeader>
              <CardContent className="space-y-4">
                {Object.entries(compareResult.prompt_changes).map(([slot, diff]) => {
                  const snapshotV1 = promptsVersion1.data?.prompts?.[slot];
                  const snapshotV2 = promptsVersion2.data?.prompts?.[slot];
                  const oldText = formatPromptSnapshot(snapshotV1);
                  const newText = formatPromptSnapshot(snapshotV2);
                  const changed = diff.changed;
                  const statusLabel = changed ? '已变更' : '未变更';
                  const statusVariant = changed ? 'default' : 'outline';
                  return (
                    <div key={slot} className="rounded-md border p-4 space-y-4">
                      <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
                        <div>
                          <div className="flex items-center gap-3">
                            <Badge variant={statusVariant}>{statusLabel}</Badge>
                            <span className="font-medium">{slot}</span>
                          </div>
                          <p className="text-xs text-muted-foreground mt-1">
                            Hash: {diff.from_hash ?? '—'} → {diff.to_hash ?? '—'}
                          </p>
                        </div>
                      </div>
                      {changed ? (
                        <div className="overflow-auto">
                          <ReactDiffViewer
                            oldValue={oldText}
                            newValue={newText}
                            splitView
                            hideLineNumbers={false}
                          />
                        </div>
                      ) : (
                        <p className="text-sm text-muted-foreground">该 Slot 的 Prompt 内容一致，无差异。</p>
                      )}
                    </div>
                  );
                })}
              </CardContent>
            </Card>
          )}

          {compareResult.diffs.length === 0 &&
            compareResult.node_config_diffs.length === 0 &&
            compareResult.prompt_binding_diffs.length === 0 &&
            (!compareResult.prompt_changes ||
              Object.values(compareResult.prompt_changes).every((diff) => !diff.changed)) && (
              <Card>
                <CardContent className="py-8 text-center text-gray-500">
                  两个版本完全相同，无差异
                </CardContent>
              </Card>
            )}
        </div>
      )}
    </div>
  );
}

function formatPromptSnapshot(snapshot?: AgentPromptSnapshot): string {
  if (!snapshot) {
    return '';
  }
  const system = snapshot.system_prompt ?? '';
  const user = snapshot.user_prompt_template ?? '';
  return `[SYSTEM]\n${system}\n\n[USER]\n${user}`;
}
