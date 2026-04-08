/**
 * 通用表单弹窗组件
 * 基于 shadcn Dialog 封装，统一表单提交体验
 */
'use client';

import React from 'react';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/Dialog';
import { Button } from '@/components/ui/Button';

/**
 * FormDialog Props
 */
export interface FormDialogProps {
  open: boolean;
  title: string;
  description?: string;
  confirmText?: string;
  cancelText?: string;
  confirmLoading?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
  children: React.ReactNode;
}

/**
 * 通用表单弹窗组件
 * 用法示例:
 * ```tsx
 * <FormDialog
 *   open={isOpen}
 *   title="创建模型"
 *   description="输入模型信息"
 *   onConfirm={() => handleSubmit()}
 *   onCancel={() => setIsOpen(false)}
 * >
 *   <form onSubmit={handleSubmit}>
 *     <Input placeholder="模型名称" />
 *   </form>
 * </FormDialog>
 * ```
 */
export function FormDialog({
  open,
  title,
  description,
  confirmText = '确定',
  cancelText = '取消',
  confirmLoading = false,
  onConfirm,
  onCancel,
  children,
}: FormDialogProps) {
  // 回车键提交表单
  const handleKeyDown = (e: React.KeyboardEvent<HTMLDivElement>) => {
    if (e.key === 'Enter' && e.ctrlKey) {
      e.preventDefault();
      onConfirm();
    }
  };

  return (
    <Dialog open={open} onOpenChange={(isOpen: boolean) => !isOpen && onCancel()}>
      <DialogContent onKeyDown={handleKeyDown} className="max-w-md max-h-[90vh] flex flex-col">
        <DialogHeader>
          <DialogTitle>{title}</DialogTitle>
          {description && <DialogDescription>{description}</DialogDescription>}
        </DialogHeader>

        {/* 表单内容 - 可滚动 */}
        <div className="py-4 overflow-y-auto flex-1 pr-2">{children}</div>

        {/* 页脚操作按钮 - 固定在底部 */}
        <DialogFooter className="gap-2 flex-shrink-0 mt-4">
          <Button variant="outline" onClick={onCancel} disabled={confirmLoading}>
            {cancelText}
          </Button>
          <Button onClick={onConfirm} disabled={confirmLoading} className="gap-2">
            {confirmLoading && <span className="inline-block w-4 h-4 border-2 border-transparent border-t-white rounded-full animate-spin" />}
            {confirmText}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}
