'use client';

/**
 * 平台引擎配置中心 V2
 * 统一管理所有平台引擎的 LLM 配置
 * 
 * 设计理念：
 * - 引擎是平台内置的，配置已存在于数据库中
 * - 用户只需编辑现有配置，无需「创建」
 * - 按引擎分组展示，直观展示每个引擎的阶段配置
 */
import React, { useState, useEffect, useMemo } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import {
  listEngineConfigs,
  type PlatformEngineConfig,
} from '@/lib/api/platform-engine';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { EngineStageEditor } from '@/components/features/platform-engines/EngineStageEditor';
import { ConfigDetailDrawer } from '@/components/features/platform-engines/ConfigDetailDrawer';
import { EngineCard } from '@/components/features/platform-engines/EngineCard';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/Dialog';
import { testEngineConfig } from '@/lib/api/platform-engine';
import { Loader2 } from 'lucide-react';

// 引擎元信息
const ENGINE_META: Record<string, {
  name: string;
  englishName: string;
  icon: string;
  status: 'implemented' | 'reserved';
  description?: string;
}> = {
  meta_agent: {
    name: '原子架构师',
    englishName: 'Meta-Agent',
    icon: '⚛️',
    status: 'implemented' as const,
  },
  plan_architect: {
    name: '站点架构师',
    englishName: 'Plan-Architect',
    icon: '📋',
    status: 'implemented' as const,
  },
  pangu: {
    name: '规划器',
    englishName: 'Pangu',
    icon: '🗺️',
    status: 'reserved' as const,
    description: '用于 Plan 编辑器的智能编排功能，根据用户需求自动生成 Plan DSL',
  },
  hongjun: {
    name: '学习器',
    englishName: 'Hongjun',
    icon: '📊',
    status: 'reserved' as const,
  },
  shangshu: {
    name: '格式器',
    englishName: 'Shangshu',
    icon: '📝',
    status: 'reserved' as const,
  },
  luban: {
    name: '投递器',
    englishName: 'Luban',
    icon: '🚀',
    status: 'reserved' as const,
  },
  rag: {
    name: '检索增强',
    englishName: 'RAG',
    icon: '🔍',
    status: 'reserved' as const,
  },
  compliance: {
    name: '合规引擎',
    englishName: 'Compliance',
    icon: '🛡️',
    status: 'reserved' as const,
  },
} as const;

export default function PlatformEnginesPage() {
  const [configs, setConfigs] = useState<PlatformEngineConfig[]>([]);
  const [loading, setLoading] = useState(false);
  const [selectedConfig, setSelectedConfig] = useState<PlatformEngineConfig | null>(null);
  const [detailDrawerOpen, setDetailDrawerOpen] = useState(false);
  const [editorOpen, setEditorOpen] = useState(false);
  const [editingConfig, setEditingConfig] = useState<PlatformEngineConfig | null>(null);
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    loadConfigs();
  }, []);

  const loadConfigs = async () => {
    setLoading(true);
    try {
      const response = await listEngineConfigs();
      setConfigs(response.items || []);
    } catch (error: any) {
      showErrorToast(`加载配置失败: ${error.message}`);
    } finally {
      setLoading(false);
    }
  };

  // 按引擎分组
  const groupedConfigs = useMemo(() => {
    const groups = new Map<string, PlatformEngineConfig[]>();

    configs.forEach((config) => {
      const list = groups.get(config.engine_type) || [];
      list.push(config);
      groups.set(config.engine_type, list);
    });

    // 按引擎类型排序
    const sortedGroups = new Map<string, PlatformEngineConfig[]>();
    Object.keys(ENGINE_META).forEach((engineType) => {
      if (groups.has(engineType)) {
        sortedGroups.set(engineType, groups.get(engineType)!);
      }
    });

    return sortedGroups;
  }, [configs]);

  // 过滤后的配置（用于搜索）
  const filteredConfigs = useMemo(() => {
    if (!searchQuery) {
      return groupedConfigs;
    }

    const query = searchQuery.toLowerCase();
    const filtered = new Map<string, PlatformEngineConfig[]>();

    groupedConfigs.forEach((configs, engineType) => {
      const matched = configs.filter(
        (c) =>
          c.engine_type.toLowerCase().includes(query) ||
          c.stage.toLowerCase().includes(query) ||
          c.name?.toLowerCase().includes(query) ||
          c.model_alias.toLowerCase().includes(query)
      );
      if (matched.length > 0) {
        filtered.set(engineType, matched);
      }
    });

    return filtered;
  }, [groupedConfigs, searchQuery]);

  // KPI 统计
  const stats = useMemo(() => {
    const engineTypes = new Set(configs.map((c) => c.engine_type));
    const activeCount = configs.filter((c) => c.is_active).length;
    const latestUpdate = configs
      .filter((c) => c.updated_at)
      .sort((a, b) => new Date(b.updated_at).getTime() - new Date(a.updated_at).getTime())[0];

    return {
      engineCount: engineTypes.size,
      stageCount: configs.length,
      activeCount,
      latestUpdate: latestUpdate
        ? {
            by: latestUpdate.updated_by || '未知',
            at: new Date(latestUpdate.updated_at).toLocaleString('zh-CN'),
          }
        : null,
    };
  }, [configs]);

  const handleEdit = (config: PlatformEngineConfig) => {
    setEditingConfig(config);
    setEditorOpen(true);
  };

  const handleTest = async (config: PlatformEngineConfig) => {
    try {
      const result = await testEngineConfig(config.key, { dry_run: true });
      if (result.success) {
        showSuccessToast(`测试成功 (延迟: ${result.latency_ms}ms)`);
      } else {
        showErrorToast(`测试失败: ${result.error}`);
      }
    } catch (error: any) {
      showErrorToast(`测试失败: ${error.message}`);
    }
  };

  const handleSave = async () => {
    await loadConfigs();
    setEditorOpen(false);
    setEditingConfig(null);
  };

  return (
    <div className="container mx-auto p-6 space-y-6">
      {/* 页面标题 */}
      <div>
        <h1 className="text-3xl font-bold mb-2">平台引擎配置中心</h1>
        <p className="text-muted-foreground">
          管理所有平台引擎的 LLM 配置
        </p>
      </div>

      {/* KPI 卡片 */}
      <div className="grid grid-cols-1 md:grid-cols-4 gap-4">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              已配置引擎数
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats.engineCount}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              配置阶段数
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats.stageCount}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              启用中
            </CardTitle>
          </CardHeader>
          <CardContent>
            <div className="text-2xl font-bold">{stats.activeCount}</div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-sm font-medium text-muted-foreground">
              最近修改
            </CardTitle>
          </CardHeader>
          <CardContent>
            {stats.latestUpdate ? (
              <div className="text-sm">
                <div className="font-medium">{stats.latestUpdate.by}</div>
                <div className="text-muted-foreground text-xs">{stats.latestUpdate.at}</div>
              </div>
            ) : (
              <div className="text-sm text-muted-foreground">暂无</div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* 搜索 */}
      <div className="flex gap-4 items-end">
        <div className="flex-1">
          <label className="text-sm text-muted-foreground mb-1 block">搜索</label>
          <Input
            placeholder="搜索引擎、阶段、模型..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
      </div>

      {/* 引擎卡片列表 */}
      {loading ? (
        <div className="flex items-center justify-center py-12">
          <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
        </div>
      ) : filteredConfigs.size === 0 ? (
        <Card>
          <CardContent className="py-12 text-center text-muted-foreground">
            暂无配置数据
          </CardContent>
        </Card>
      ) : (
        <div className="space-y-6">
          {Array.from(filteredConfigs.entries()).map(([engineType, configs]) => {
            const meta = ENGINE_META[engineType as keyof typeof ENGINE_META];
            if (!meta) return null;

            return (
              <EngineCard
                key={engineType}
                engineType={engineType}
                engineName={meta.name}
                engineDescription={meta.englishName}
                engineIcon={meta.icon}
                engineStatus={meta.status}
                engineUsage={meta.description}
                configs={configs}
                onEdit={handleEdit}
                onTest={handleTest}
                onView={(config) => {
                  setSelectedConfig(config);
                  setDetailDrawerOpen(true);
                }}
              />
            );
          })}
        </div>
      )}

      {/* 详情 Drawer */}
      {selectedConfig && (
        <ConfigDetailDrawer
          config={selectedConfig}
          open={detailDrawerOpen}
          onOpenChange={setDetailDrawerOpen}
          onEdit={() => {
            setDetailDrawerOpen(false);
            handleEdit(selectedConfig);
          }}
          onCopy={() => {
            // 复制功能暂时保留，但不在卡片中显示
            showSuccessToast('复制功能已移除，请直接编辑配置');
          }}
        />
      )}

      {/* 编辑弹窗 */}
      <Dialog
        open={editorOpen}
        onOpenChange={(open) => {
          if (!open) {
            setEditorOpen(false);
            setEditingConfig(null);
          }
        }}
      >
        <DialogContent className="max-w-5xl max-h-[90vh] overflow-y-auto">
          <DialogHeader>
            <DialogTitle>
              编辑配置: {editingConfig?.name || `${editingConfig?.engine_type} / ${editingConfig?.stage}`}
            </DialogTitle>
          </DialogHeader>
          {editingConfig && (
            <EngineStageEditor
              config={editingConfig}
              onSave={handleSave}
              onCancel={() => {
                setEditorOpen(false);
                setEditingConfig(null);
              }}
            />
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}
