/**
 * 创建设计版本对话框组件
 */
'use client';

import React, { useState } from 'react';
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
import { Tag, Lightbulb } from 'lucide-react';

interface DesignVersionDialogProps {
  agentId: string;
  open: boolean;
  onClose: () => void;
  onSuccess: () => void;
}

export function DesignVersionDialog({
  agentId,
  open,
  onClose,
  onSuccess,
}: DesignVersionDialogProps) {
  const [version, setVersion] = useState('v1.0');
  const [description, setDescription] = useState('');
  const [source, setSource] = useState<'ai_generated' | 'human_refined'>('ai_generated');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!version.trim()) {
      showErrorToast('请输入版本号');
      return;
    }

    setLoading(true);
    try {
      await metaAgentApi.createDesignVersion(agentId, {
        version: version.trim(),
        description: description.trim() || undefined,
        source,
      });
      onSuccess();
    } catch (error) {
      showErrorToast(error, '创建设计版本失败');
    } finally {
      setLoading(false);
    }
  };

  return (
    <Dialog open={open} onOpenChange={onClose}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle className="flex items-center gap-2">
            <Lightbulb className="w-5 h-5" />
            创建设计版本
          </DialogTitle>
        </DialogHeader>

        <form onSubmit={handleSubmit} className="space-y-6">
          <div className="space-y-2">
            <Label htmlFor="design-version">
              版本号 <span className="text-red-500">*</span>
            </Label>
            <Input
              id="design-version"
              value={version}
              onChange={(e) => setVersion(e.target.value)}
              placeholder="v1.0"
              required
            />
          </div>

          <div className="space-y-2">
            <Label htmlFor="design-description">版本说明</Label>
            <Textarea
              id="design-description"
              value={description}
              onChange={(e) => setDescription(e.target.value)}
              placeholder="描述设计版本的内容..."
              rows={3}
            />
          </div>

          <div className="space-y-2">
            <Label>来源</Label>
            <div className="flex gap-4">
              <label className="flex items-center gap-2">
                <input
                  type="radio"
                  value="ai_generated"
                  checked={source === 'ai_generated'}
                  onChange={(e) => setSource(e.target.value as any)}
                />
                <span className="text-sm">AI 生成</span>
              </label>
              <label className="flex items-center gap-2">
                <input
                  type="radio"
                  value="human_refined"
                  checked={source === 'human_refined'}
                  onChange={(e) => setSource(e.target.value as any)}
                />
                <span className="text-sm">人工设计</span>
              </label>
            </div>
          </div>

          <DialogFooter>
            <Button type="button" variant="outline" onClick={onClose} disabled={loading}>
              取消
            </Button>
            <Button type="submit" disabled={loading || !version.trim()}>
              {loading ? '创建中...' : '创建'}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
