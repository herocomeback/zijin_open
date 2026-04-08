'use client';

/**
 * 引擎卡片组件
 * 展示单个引擎的所有阶段配置
 */
import React from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { type PlatformEngineConfig } from '@/lib/api/platform-engine/types';
import { StageConfigItem } from './StageConfigItem';

interface EngineCardProps {
  engineType: string;
  engineName: string;
  engineDescription: string;
  engineIcon: string;
  engineStatus: 'implemented' | 'reserved';
  engineUsage?: string; // 引擎用途说明
  configs: PlatformEngineConfig[];
  onEdit: (config: PlatformEngineConfig) => void;
  onTest: (config: PlatformEngineConfig) => void;
  onView: (config: PlatformEngineConfig) => void;
}

export function EngineCard({
  engineType,
  engineName,
  engineDescription,
  engineIcon,
  engineStatus,
  engineUsage,
  configs,
  onEdit,
  onTest,
  onView,
}: EngineCardProps) {
  return (
    <Card className="w-full">
      <CardHeader>
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-3">
            <span className="text-2xl">{engineIcon}</span>
            <div>
              <CardTitle className="text-lg">
                {engineName} ({engineType})
              </CardTitle>
              <p className="text-sm text-muted-foreground mt-1">{engineDescription}</p>
              {engineUsage && (
                <p className="text-xs text-muted-foreground mt-1 italic">💡 {engineUsage}</p>
              )}
            </div>
          </div>
          <Badge variant={engineStatus === 'implemented' ? 'default' : 'secondary'}>
            {engineStatus === 'implemented' ? '✅ 已实现' : '🔮 预留'}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {configs.length === 0 ? (
          <div className="text-sm text-muted-foreground text-center py-4">
            暂无配置
          </div>
        ) : (
          configs.map((config) => (
            <StageConfigItem
              key={config.key}
              config={config}
              onEdit={() => onEdit(config)}
              onTest={() => onTest(config)}
              onView={() => onView(config)}
            />
          ))
        )}
      </CardContent>
    </Card>
  );
}

