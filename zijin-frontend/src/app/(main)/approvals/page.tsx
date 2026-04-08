'use client';

import React, { useEffect, useState } from 'react';
import { useRouter } from 'next/navigation';
import { listApprovals, approveStep, rejectStep, Approval } from '@/lib/api/engine/approvals';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Badge } from '@/components/ui/badge';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/Dialog';
import { Textarea } from '@/components/ui/textarea';
import { useToast } from '@/components/ui/use-toast';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { CheckIcon, Cross2Icon, ReloadIcon } from '@radix-ui/react-icons';

export default function ApprovalsPage() {
  const [approvals, setApprovals] = useState<Approval[]>([]);
  const [loading, setLoading] = useState(true);
  const [selectedApproval, setSelectedApproval] = useState<Approval | null>(null);
  const [actionType, setActionType] = useState<'approve' | 'reject' | null>(null);
  const [comment, setComment] = useState('');
  const [processing, setProcessing] = useState(false);
  
  const router = useRouter();
  const { toast } = useToast();

  const loadApprovals = async () => {
    try {
      setLoading(true);
      const data = await listApprovals({ status: 'pending' }); // Default to pending
      setApprovals(data);
    } catch (error) {
      toast({
        variant: 'destructive',
        title: '加载失败',
        description: String(error),
      });
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadApprovals();
  }, []);

  const handleAction = async () => {
    if (!selectedApproval || !actionType) return;
    
    try {
      setProcessing(true);
      if (actionType === 'approve') {
        await approveStep(selectedApproval.id, { comment });
        toast({ title: '已通过审核', description: '任务将继续执行' });
      } else {
        await rejectStep(selectedApproval.id, { 
          comment, 
          rejection_reason: comment || 'Rejected by user' 
        });
        toast({ title: '已拒绝审核', description: '任务将终止' });
      }
      setSelectedApproval(null);
      setActionType(null);
      setComment('');
      loadApprovals();
    } catch (error) {
      toast({
        variant: 'destructive',
        title: '操作失败',
        description: String(error),
      });
    } finally {
      setProcessing(false);
    }
  };

  const openDialog = (approval: Approval, type: 'approve' | 'reject') => {
    setSelectedApproval(approval);
    setActionType(type);
    setComment('');
  };

  return (
    <div className="container mx-auto p-6 space-y-6">
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold">审核工作台 (Approvals)</h1>
        <Button variant="outline" onClick={loadApprovals} disabled={loading}>
          <ReloadIcon className={`mr-2 h-4 w-4 ${loading ? 'animate-spin' : ''}`} /> 
          刷新
        </Button>
      </div>

      {loading && approvals.length === 0 ? (
        <div className="text-center py-10 text-muted-foreground">加载中...</div>
      ) : approvals.length === 0 ? (
        <div className="text-center py-20 bg-card border border-border rounded-lg border-dashed text-muted-foreground">
          当前没有待审核的任务
        </div>
      ) : (
        <div className="space-y-4">
          {approvals.map((approval) => (
            <Card key={approval.id} className="overflow-hidden">
              <CardHeader className="bg-muted/50 pb-3">
                <div className="flex justify-between items-start">
                  <div>
                    <CardTitle className="text-lg flex items-center gap-2">
                      {approval.title || 'Approval Required'}
                      <Badge variant={approval.status === 'pending' ? 'secondary' : 'default'}>
                        {approval.status}
                      </Badge>
                    </CardTitle>
                    <div className="text-sm text-muted-foreground mt-1">
                      Run ID: <span className="font-mono">{approval.run_id.slice(0, 8)}</span> • 
                      Step: <span className="font-mono">{approval.step_id}</span> • 
                      Created: {new Date(approval.created_at).toLocaleString()}
                    </div>
                  </div>
                  <div className="flex gap-2">
                    <Button 
                      variant="default" 
                      className="bg-green-600 hover:bg-green-700"
                      onClick={() => openDialog(approval, 'approve')}
                    >
                      <CheckIcon className="mr-1 h-4 w-4" /> 通过
                    </Button>
                    <Button 
                      variant="destructive"
                      onClick={() => openDialog(approval, 'reject')}
                    >
                      <Cross2Icon className="mr-1 h-4 w-4" /> 拒绝
                    </Button>
                  </div>
                </div>
              </CardHeader>
              <CardContent className="p-4">
                {approval.description && (
                  <div className="mb-4 text-sm text-foreground bg-yellow-50 dark:bg-yellow-900/20 p-3 rounded border border-yellow-200 dark:border-yellow-800">
                    <span className="font-semibold block mb-1">说明:</span>
                    {approval.description}
                  </div>
                )}
                
                <div className="space-y-2">
                  <h4 className="text-sm font-semibold text-foreground">快照数据 (Snapshot):</h4>
                  <div className="bg-muted rounded p-2 max-h-60 overflow-y-auto border border-border">
                    <JsonViewer data={approval.content_snapshot} collapsed={1} />
                  </div>
                </div>
              </CardContent>
            </Card>
          ))}
        </div>
      )}

      <Dialog open={!!selectedApproval} onOpenChange={(open: boolean) => !open && setSelectedApproval(null)}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>
              {actionType === 'approve' ? '确认通过审核?' : '确认拒绝审核?'}
            </DialogTitle>
          </DialogHeader>
          
          <div className="space-y-4 py-4">
            <p className="text-sm text-muted-foreground">
              {actionType === 'approve' 
                ? '通过后，流水线将恢复执行下一节点。' 
                : '拒绝后，流水线将终止或进入错误处理流程。'}
            </p>
            <div className="space-y-2">
              <label className="text-sm font-medium">批注 / 原因 (可选)</label>
              <Textarea 
                value={comment}
                onChange={(e) => setComment(e.target.value)}
                placeholder={actionType === 'reject' ? '请填写拒绝原因...' : '填写审核批注...'}
                rows={4}
              />
            </div>
          </div>

          <DialogFooter>
            <Button variant="outline" onClick={() => setSelectedApproval(null)}>取消</Button>
            <Button 
              variant={actionType === 'approve' ? 'default' : 'destructive'}
              onClick={handleAction}
              disabled={processing}
              className={actionType === 'approve' ? 'bg-green-600 hover:bg-green-700' : ''}
            >
              {processing ? '提交中...' : '确认提交'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </div>
  );
}

