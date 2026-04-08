/**
 * Mermaid 图形渲染组件
 * 用于在 Agent 详情页渲染执行流程图
 */
'use client';

import React, { useEffect, useRef, useState } from 'react';
import mermaid from 'mermaid';

interface MermaidViewerProps {
  content: string;
  className?: string;
}

export function MermaidViewer({ content, className = '' }: MermaidViewerProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!containerRef.current || !content) {
      setIsLoading(false);
      return;
    }

    // 初始化 Mermaid
    mermaid.initialize({
      startOnLoad: true,
      theme: 'default',
      securityLevel: 'loose',
      flowchart: {
        useMaxWidth: true,
        htmlLabels: true,
        curve: 'basis',
      },
    });

    // 清空容器
    containerRef.current.innerHTML = '';

    // 生成唯一 ID
    const id = `mermaid-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`;

    // 渲染 Mermaid 图形
    mermaid
      .render(id, content)
      .then((result) => {
        if (containerRef.current) {
          containerRef.current.innerHTML = result.svg;
          setIsLoading(false);
          setError(null);
        }
      })
      .catch((err) => {
        // 使用 Sentry 记录错误（如果可用）
        if (typeof window !== 'undefined' && (window as any).Sentry) {
          (window as any).Sentry.captureException(err);
        }
        setError(err instanceof Error ? err.message : '渲染失败');
        setIsLoading(false);
      });
  }, [content]);

  if (error) {
    return (
      <div className={`bg-red-50 border border-red-200 text-red-800 px-4 py-3 rounded ${className}`}>
        <p className="font-medium">Mermaid 渲染失败</p>
        <p className="text-sm mt-1">{error}</p>
        <details className="mt-2">
          <summary className="cursor-pointer text-sm">查看原始内容</summary>
          <pre className="mt-2 text-xs bg-red-100 p-2 rounded overflow-auto">
            {content}
          </pre>
        </details>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className={`flex items-center justify-center py-8 ${className}`}>
        <div className="text-gray-500">正在渲染图形...</div>
      </div>
    );
  }

  return (
    <div
      ref={containerRef}
      className={`mermaid-container ${className}`}
      style={{ overflow: 'auto', maxWidth: '100%' }}
    />
  );
}

