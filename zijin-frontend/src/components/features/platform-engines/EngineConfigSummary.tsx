/**
 * 引擎配置摘要组件（只读）
 * 用于功能页面展示当前配置，提供跳转到配置中心的链接
 */
'use client';

import React, { useState, useEffect } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Loader2, ExternalLink, Settings } from 'lucide-react';
import Link from 'next/link';
import { getEngineConfig, type PlatformEngineConfig } from '@/lib/api/platform-engine';
import { getCredentials } from '@/lib/api/gateway-admin/endpoints';
import type { CredentialMeta } from '@/lib/api/gateway-admin/types';

interface EngineConfigSummaryProps {
  /** 配置 key，如 'meta_agent_generate' 或 'plan_architect_decompose' */
  configKey: string;
  /** 阶段名称，用于显示 */
  stageName?: string;
  /** 加载失败时的回调 */
  onError?: (error: Error) => void;
}

export function EngineConfigSummary({ configKey, stageName, onError }: EngineConfigSummaryProps) {
  const [config, setConfig] = useState<PlatformEngineConfig | null>(null);
  const [loading, setLoading] = useState(true);
  const [credentialLabel, setCredentialLabel] = useState<string>('');

  useEffect(() => {
    loadConfig();
  }, [configKey]);

  async function loadConfig() {
    setLoading(true);
    try {
      const configData = await getEngineConfig(configKey);
      setConfig(configData);

      // 如果有 credential_id，加载凭证标签
      if (configData.credential_id) {
        try {
          const credentials = await getCredentials({ status: 'active', limit: 200 });
          const credential = credentials.items?.find((c) => c.id === configData.credential_id);
          if (credential) {
            setCredentialLabel(credential.label || credential.id);
          }
        } catch (err) {
          console.error('加载凭证信息失败:', err);
        }
      }
    } catch (err: any) {
      console.error('加载引擎配置失败:', err);
      if (onError) {
        onError(err);
      }
    } finally {
      setLoading(false);
    }
  }

  if (loading) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Settings className="h-4 w-4" />
            当前 LLM 配置
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="flex items-center justify-center py-8">
            <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
            <span className="ml-2 text-sm text-muted-foreground">加载中...</span>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (!config) {
    return (
      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <Settings className="h-4 w-4" />
            当前 LLM 配置
          </CardTitle>
        </CardHeader>
        <CardContent>
          <div className="text-sm text-muted-foreground">配置未找到</div>
        </CardContent>
      </Card>
    );
  }

  const statusBadge = config.is_active ? (
    <Badge variant="default" className="bg-green-500">
      🟢 启用
    </Badge>
  ) : (
    <Badge variant="secondary">⚫ 禁用</Badge>
  );

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle className="flex items-center gap-2">
            <Settings className="h-4 w-4" />
            当前 LLM 配置
          </CardTitle>
          <Link href="/platform-engines">
            <Button variant="outline" size="sm" className="gap-2">
              去配置中心修改
              <ExternalLink className="h-4 w-4" />
            </Button>
          </Link>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        {stageName && (
          <div>
            <div className="text-sm font-medium text-muted-foreground mb-2">{stageName} 阶段</div>
            <div className="border rounded-lg p-4 space-y-3 bg-muted/30">
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <span className="text-muted-foreground">模型:</span>
                  <span className="ml-2 font-mono">{config.model_alias || '-'}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">凭证:</span>
                  <span className="ml-2">{credentialLabel || config.credential_id || '未设置'}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">温度:</span>
                  <span className="ml-2">{config.temperature ?? '-'}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">状态:</span>
                  <span className="ml-2">{statusBadge}</span>
                </div>
              </div>
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <span className="text-muted-foreground">Max Tokens:</span>
                  <span className="ml-2">{config.max_tokens ?? '-'}</span>
                </div>
                <div>
                  <span className="text-muted-foreground">Top-P:</span>
                  <span className="ml-2">{config.top_p ?? '-'}</span>
                </div>
              </div>
            </div>
          </div>
        )}

        {!stageName && (
          <div className="border rounded-lg p-4 space-y-3 bg-muted/30">
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <span className="text-muted-foreground">模型:</span>
                <span className="ml-2 font-mono">{config.model_alias || '-'}</span>
              </div>
              <div>
                <span className="text-muted-foreground">凭证:</span>
                <span className="ml-2">{credentialLabel || config.credential_id || '未设置'}</span>
              </div>
              <div>
                <span className="text-muted-foreground">温度:</span>
                <span className="ml-2">{config.temperature ?? '-'}</span>
              </div>
              <div>
                <span className="text-muted-foreground">状态:</span>
                <span className="ml-2">{statusBadge}</span>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <span className="text-muted-foreground">Max Tokens:</span>
                <span className="ml-2">{config.max_tokens ?? '-'}</span>
              </div>
              <div>
                <span className="text-muted-foreground">Top-P:</span>
                <span className="ml-2">{config.top_p ?? '-'}</span>
              </div>
            </div>
          </div>
        )}

        <div className="text-xs text-muted-foreground flex items-center gap-1">
          <span>ⓘ</span>
          <span>如需修改配置，请前往「平台引擎配置中心」</span>
        </div>
      </CardContent>
    </Card>
  );
}

