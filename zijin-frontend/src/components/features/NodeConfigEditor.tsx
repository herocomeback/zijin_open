'use client';

import React, { useState, useEffect } from 'react';
import { Checkbox } from '@/components/ui/checkbox';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import type { NodeLLMConfig } from '@/lib/api/meta-agent/types';
import type { AtomicAgentNode } from '@/lib/api/registry/types';
import type { CredentialMeta } from '@/lib/api/gateway-admin/types';

interface NodeConfigEditorProps {
  node: AtomicAgentNode;
  config?: NodeLLMConfig;
  credentials: CredentialMeta[];
  onChange: (config: NodeLLMConfig | undefined) => void;
}

export function NodeConfigEditor({ 
  node, 
  config, 
  credentials, 
  onChange 
}: NodeConfigEditorProps) {
  const [enabled, setEnabled] = useState(!!config);
  const [localConfig, setLocalConfig] = useState<NodeLLMConfig>(config || {});

  useEffect(() => {
    if (config) {
      setLocalConfig(config);
      setEnabled(true);
    } else {
      setLocalConfig({});
      setEnabled(false);
    }
  }, [config]);

  const handleToggle = (checked: boolean) => {
    setEnabled(checked);
    if (!checked) {
      onChange(undefined);
    } else {
      onChange(localConfig);
    }
  };

  const updateField = <K extends keyof NodeLLMConfig>(
    field: K,
    value: NodeLLMConfig[K]
  ) => {
    const newConfig = { ...localConfig, [field]: value };
    setLocalConfig(newConfig);
    if (enabled) {
      onChange(newConfig);
    }
  };

  return (
    <div className="border rounded-lg p-4 space-y-3">
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Checkbox
            checked={enabled}
            onCheckedChange={handleToggle}
          />
          <span className="font-medium">{node.name || node.node_key}</span>
          {node.node_type && (
            <Badge variant="outline" className="text-xs">
              {node.node_type}
            </Badge>
          )}
        </div>
      </div>

      {enabled && (
        <div className="grid grid-cols-2 gap-3 pl-6">
          {/* 凭证选择 */}
          <div>
            <Label className="text-xs">LLM 凭证</Label>
            <Select
              value={localConfig.credential_id || ''}
              onValueChange={(v) => updateField('credential_id', v || undefined)}
            >
              <SelectTrigger className="h-8">
                <SelectValue placeholder="使用全局凭证" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="">使用全局凭证</SelectItem>
                {credentials.map(cred => (
                  <SelectItem key={cred.id} value={cred.id}>
                    {cred.label} ({cred.provider})
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          {/* 模型别名 */}
          <div>
            <Label className="text-xs">模型</Label>
            <Input
              className="h-8"
              value={localConfig.model_alias || ''}
              onChange={(e) => updateField('model_alias', e.target.value || undefined)}
              placeholder="如 gpt-4o"
            />
          </div>

          {/* 温度 */}
          <div>
            <Label className="text-xs">Temperature</Label>
            <Input
              className="h-8"
              type="number"
              step="0.1"
              min="0"
              max="2"
              value={localConfig.temperature ?? ''}
              onChange={(e) => updateField('temperature', e.target.value ? parseFloat(e.target.value) : undefined)}
              placeholder="默认"
            />
          </div>

          {/* Max Tokens */}
          <div>
            <Label className="text-xs">Max Tokens</Label>
            <Input
              className="h-8"
              type="number"
              min="1"
              value={localConfig.max_tokens ?? ''}
              onChange={(e) => updateField('max_tokens', e.target.value ? parseInt(e.target.value) : undefined)}
              placeholder="默认"
            />
          </div>

          {/* Top-P */}
          <div>
            <Label className="text-xs">Top-P</Label>
            <Input
              className="h-8"
              type="number"
              step="0.1"
              min="0"
              max="1"
              value={localConfig.top_p ?? ''}
              onChange={(e) => updateField('top_p', e.target.value ? parseFloat(e.target.value) : undefined)}
              placeholder="默认"
            />
          </div>

          {/* 超时 */}
          <div>
            <Label className="text-xs">超时 (ms)</Label>
            <Input
              className="h-8"
              type="number"
              min="1000"
              value={localConfig.timeout_ms ?? ''}
              onChange={(e) => updateField('timeout_ms', e.target.value ? parseInt(e.target.value) : undefined)}
              placeholder="默认"
            />
          </div>
        </div>
      )}
    </div>
  );
}
