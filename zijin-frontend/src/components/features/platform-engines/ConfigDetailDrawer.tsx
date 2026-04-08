'use client';

/**
 * 配置详情 Drawer 组件
 * 显示配置的详细信息、变量、版本记录等
 */
import React from 'react';
import {
  Dialog,
  DialogContent,
  DialogHeader,
  DialogTitle,
  DialogDescription,
} from '@/components/ui/Dialog';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import { Separator } from '@/components/ui/separator';
import type { PlatformEngineConfig } from '@/lib/api/platform-engine/types';
import { Edit, Copy, TestTube, Loader2 } from 'lucide-react';
import { testEngineConfig } from '@/lib/api/platform-engine';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { useState } from 'react';

interface ConfigDetailDrawerProps {
  config: PlatformEngineConfig;
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onEdit: () => void;
  onCopy: () => void;
}

export function ConfigDetailDrawer({
  config,
  open,
  onOpenChange,
  onEdit,
  onCopy,
}: ConfigDetailDrawerProps) {
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{ success: boolean; response?: string; error?: string; latency_ms?: number } | null>(null);

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const result = await testEngineConfig(config.key, { dry_run: true });
      setTestResult({
        success: result.success,
        response: result.response || undefined,
        error: result.error || undefined,
        latency_ms: result.latency_ms || undefined,
      });
      if (result.success) {
        showSuccessToast('测试成功');
      } else {
        showErrorToast(`测试失败: ${result.error}`);
      }
    } catch (error: any) {
      showErrorToast(`测试失败: ${error.message}`);
      setTestResult({ success: false, error: error.message });
    } finally {
      setTesting(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[90vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <span>{config.name || `${config.engine_type} / ${config.stage}`}</span>
            <Badge variant={config.is_active ? 'default' : 'secondary'}>
              {config.is_active ? '启用' : '禁用'}
            </Badge>
          </DialogTitle>
          <DialogDescription>{config.description || '无描述'}</DialogDescription>
        </DialogHeader>

        <div className="space-y-6 py-4">
          {/* 基本信息 */}
          <div>
            <h3 className="font-medium mb-3">基本信息</h3>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <span className="text-muted-foreground">配置 Key:</span>
                <div className="font-mono text-xs mt-1">{config.key}</div>
              </div>
              <div>
                <span className="text-muted-foreground">引擎类型:</span>
                <div className="mt-1">{config.engine_type}</div>
              </div>
              <div>
                <span className="text-muted-foreground">阶段:</span>
                <div className="mt-1">{config.stage}</div>
              </div>
              <div>
                <span className="text-muted-foreground">最后更新:</span>
                <div className="mt-1">
                  {config.updated_by || '未知'} · {new Date(config.updated_at).toLocaleString('zh-CN')}
                </div>
              </div>
            </div>
          </div>

          <Separator />

          {/* LLM 配置 */}
          <div>
            <h3 className="font-medium mb-3">LLM 配置</h3>
            <div className="grid grid-cols-2 gap-4 text-sm">
              <div>
                <span className="text-muted-foreground">模型:</span>
                <div className="font-mono text-xs mt-1">{config.model_alias}</div>
              </div>
              <div>
                <span className="text-muted-foreground">凭证:</span>
                <div className="mt-1">{config.credential_id ? '已配置' : '未配置'}</div>
              </div>
              <div>
                <span className="text-muted-foreground">Temperature:</span>
                <div className="mt-1">{config.temperature}</div>
              </div>
              <div>
                <span className="text-muted-foreground">Max Tokens:</span>
                <div className="mt-1">{config.max_tokens}</div>
              </div>
              <div>
                <span className="text-muted-foreground">Top-P:</span>
                <div className="mt-1">{config.top_p ?? 1.0}</div>
              </div>
              <div>
                <span className="text-muted-foreground">超时:</span>
                <div className="mt-1">{(config.timeout_ms ?? 30000) / 1000}s</div>
              </div>
            </div>
          </div>

          <Separator />

          {/* Prompt 预览 */}
          <div>
            <h3 className="font-medium mb-3">Prompt</h3>
            <div className="space-y-3">
              <div>
                <span className="text-sm text-muted-foreground">System Prompt:</span>
                <div className="mt-1 p-3 bg-muted rounded text-xs font-mono max-h-32 overflow-y-auto">
                  {config.system_prompt}
                </div>
              </div>
              {config.user_prompt_template && (
                <div>
                  <span className="text-sm text-muted-foreground">User Prompt 模板:</span>
                  <div className="mt-1 p-3 bg-muted rounded text-xs font-mono max-h-32 overflow-y-auto">
                    {config.user_prompt_template}
                  </div>
                </div>
              )}
            </div>
          </div>

          {/* 变量说明 */}
          {config.variables && Object.keys(config.variables).length > 0 && (
            <>
              <Separator />
              <div>
                <h3 className="font-medium mb-3">可用变量</h3>
                <div className="space-y-2">
                  {Object.entries(config.variables).map(([key, desc]) => (
                    <div key={key} className="text-sm">
                      <code className="bg-muted px-2 py-1 rounded text-xs">{`{${key}}`}</code>
                      <span className="ml-2 text-muted-foreground">{String(desc)}</span>
                    </div>
                  ))}
                </div>
              </div>
            </>
          )}

          {/* 测试结果 */}
          {testResult && (
            <>
              <Separator />
              <div>
                <h3 className="font-medium mb-3">测试结果</h3>
                <div className={`p-3 rounded text-sm ${testResult.success ? 'bg-green-50 dark:bg-green-900/20' : 'bg-red-50 dark:bg-red-900/20'}`}>
                  {testResult.success ? (
                    <div className="space-y-2">
                      <div className="font-medium text-green-700 dark:text-green-300">✓ 测试成功</div>
                      {testResult.latency_ms && (
                        <div className="text-xs text-muted-foreground">延迟: {testResult.latency_ms}ms</div>
                      )}
                      {testResult.response && (
                        <div className="mt-2 p-2 bg-background rounded text-xs font-mono max-h-32 overflow-y-auto">
                          {testResult.response}
                        </div>
                      )}
                    </div>
                  ) : (
                    <div className="text-red-700 dark:text-red-300">
                      ✗ 测试失败: {testResult.error || '未知错误'}
                    </div>
                  )}
                </div>
              </div>
            </>
          )}

          {/* 操作按钮 */}
          <div className="flex gap-2 pt-4">
            <Button variant="outline" onClick={onEdit} className="flex-1">
              <Edit className="w-4 h-4 mr-2" />
              编辑
            </Button>
            <Button variant="outline" onClick={onCopy} className="flex-1">
              <Copy className="w-4 h-4 mr-2" />
              复制
            </Button>
            <Button variant="outline" onClick={handleTest} disabled={testing} className="flex-1">
              {testing ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  测试中...
                </>
              ) : (
                <>
                  <TestTube className="w-4 h-4 mr-2" />
                  测试
                </>
              )}
            </Button>
          </div>
        </div>
      </DialogContent>
    </Dialog>
  );
}

