'use client';

/**
 * 阶段配置项组件
 * 展示单个阶段的配置信息
 */
import React from 'react';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/Button';
import { type PlatformEngineConfig } from '@/lib/api/platform-engine/types';
import { Edit, TestTube } from 'lucide-react';

interface StageConfigItemProps {
  config: PlatformEngineConfig;
  onEdit: () => void;
  onTest: () => void;
  onView: () => void;
}

export function StageConfigItem({ config, onEdit, onTest, onView }: StageConfigItemProps) {
  const statusIcon = config.is_active ? '🟢' : '⚫';
  const statusText = config.is_active ? '启用' : '禁用';

  return (
    <div className="border rounded-lg p-4 space-y-3 cursor-pointer hover:bg-muted/50 transition-colors" onClick={onView}>
      {/* 阶段标题和状态 */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
          <span className="font-medium">{config.stage}</span>
          <Badge variant="outline" className="text-xs">
            {config.name || config.stage}
          </Badge>
        </div>
        <div className="flex items-center gap-2" onClick={(e) => e.stopPropagation()}>
          <span className="text-sm">{statusIcon} {statusText}</span>
          <div className="flex gap-1">
            <Button
              variant="ghost"
              size="sm"
              onClick={onEdit}
              className="h-8"
            >
              <Edit className="w-4 h-4 mr-1" />
              编辑
            </Button>
            <Button
              variant="ghost"
              size="sm"
              onClick={onTest}
              className="h-8"
            >
              <TestTube className="w-4 h-4 mr-1" />
              测试
            </Button>
          </div>
        </div>
      </div>

      {/* LLM Provider 信息 */}
      <div className="grid grid-cols-2 gap-4 text-sm">
        <div>
          <span className="text-muted-foreground">模型:</span>
          <span className="ml-2 font-mono">{config.model_alias}</span>
        </div>
        <div>
          <span className="text-muted-foreground">凭证:</span>
          <span className="ml-2">
            {config.credential_id ? '已配置' : '(未设置)'}
          </span>
        </div>
      </div>

      {/* LLM 参数 */}
      <div className="flex items-center gap-4 text-sm text-muted-foreground">
        <span>temp={config.temperature ?? 0.7}</span>
        <span>max={config.max_tokens ?? 2000}</span>
        <span>top_p={config.top_p ?? 1.0}</span>
        <span>timeout={(config.timeout_ms ?? 30000) / 1000}s</span>
      </div>
    </div>
  );
}

