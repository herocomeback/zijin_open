/**
 * JSON 查看器组件 - 用于展示 Run 的 IO 快照
 */
'use client';

import React, { useState, useEffect } from 'react';
import { Button } from '@/components/ui/Button';

interface JsonViewerProps {
  data: any;
  collapsed?: number; // Optional prop to control default collapse level, ignored in this simple implementation for now but added for type compatibility
}

export const JsonViewer: React.FC<JsonViewerProps> = ({ data, collapsed }) => {
  const [expanded, setExpanded] = useState<Set<string>>(new Set());
  const [mounted, setMounted] = useState(false);

  // 确保只在客户端渲染，避免 hydration 错误
  useEffect(() => {
    setMounted(true);
  }, []);

  const toggleExpanded = (key: string) => {
    const newExpanded = new Set(expanded);
    if (newExpanded.has(key)) {
      newExpanded.delete(key);
    } else {
      newExpanded.add(key);
    }
    setExpanded(newExpanded);
  };

  // 递归展开所有节点
  const expandAll = (value: any, path: string = '', paths: Set<string>): void => {
    if (Array.isArray(value)) {
      // 添加当前路径（包括根路径）
      paths.add(path);
      // 递归展开数组中的每个元素
      value.forEach((item, idx) => {
        const itemPath = path ? `${path}[${idx}]` : `[${idx}]`;
        expandAll(item, itemPath, paths);
      });
    } else if (value !== null && typeof value === 'object') {
      // 添加当前路径（包括根路径）
      paths.add(path);
      // 递归展开对象中的每个属性
      Object.entries(value).forEach(([key, val]) => {
        const keyPath = path ? `${path}.${key}` : key;
        expandAll(val, keyPath, paths);
      });
    }
    // 基本类型不需要展开，直接返回
  };

  const handleExpandAll = () => {
    const allPaths = new Set<string>();
    expandAll(data, '', allPaths);
    setExpanded(allPaths);
  };

  const handleCollapseAll = () => {
    setExpanded(new Set());
  };

  const renderValue = (value: any, path: string = ''): JSX.Element => {
    if (value === null) return <span className="text-red-600 dark:text-red-400">null</span>;
    if (typeof value === 'boolean') return <span className="text-purple-600 dark:text-purple-400">{String(value)}</span>;
    if (typeof value === 'number') return <span className="text-orange-600 dark:text-orange-400">{value}</span>;
    if (typeof value === 'string') return <span className="text-green-600 dark:text-green-400">"{value}"</span>;

    if (Array.isArray(value)) {
      const isExpanded = expanded.has(path);
      const itemPath = (idx: number) => path ? `${path}[${idx}]` : `[${idx}]`;
      return (
        <div>
          <button onClick={() => toggleExpanded(path)} className="text-blue-600 dark:text-blue-400 hover:underline">
            {isExpanded ? '▼' : '▶'} [{value.length}]
          </button>
          {isExpanded && (
            <div className="ml-4">
              {value.map((item, idx) => (
                <div key={idx}>{renderValue(item, itemPath(idx))}</div>
              ))}
            </div>
          )}
        </div>
      );
    }

    if (typeof value === 'object') {
      const isExpanded = expanded.has(path);
      const keyPath = (key: string) => path ? `${path}.${key}` : key;
      return (
        <div>
          <button onClick={() => toggleExpanded(path)} className="text-blue-600 dark:text-blue-400 hover:underline">
            {isExpanded ? '▼' : '▶'} {'{...}'}
          </button>
          {isExpanded && (
            <div className="ml-4">
              {Object.entries(value).map(([key, val]) => (
                <div key={key}>
                  <span className="text-gray-700 dark:text-gray-300">{key}:</span> {renderValue(val, keyPath(key))}
                </div>
              ))}
            </div>
          )}
        </div>
      );
    }

    return <span>{String(value)}</span>;
  };

  // 服务端渲染时返回简单的 JSON 字符串，避免 hydration 错误
  if (!mounted) {
    return (
      <div className="space-y-2">
        <div className="flex justify-end gap-2">
          <Button variant="outline" size="sm" onClick={handleExpandAll}>
            展开全部
          </Button>
          <Button variant="outline" size="sm" onClick={handleCollapseAll}>
            折叠全部
          </Button>
        </div>
        <pre className="bg-gray-900 dark:bg-gray-950 text-gray-100 dark:text-gray-200 p-4 rounded font-mono text-sm overflow-auto border border-border">
          {JSON.stringify(data, null, 2)}
        </pre>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <div className="flex justify-end gap-2">
        <Button variant="outline" size="sm" onClick={handleExpandAll}>
          展开全部
        </Button>
        <Button variant="outline" size="sm" onClick={handleCollapseAll}>
          折叠全部
        </Button>
      </div>
      <pre className="bg-gray-900 dark:bg-gray-950 text-gray-100 dark:text-gray-200 p-4 rounded font-mono text-sm overflow-auto border border-border">
        {renderValue(data)}
      </pre>
    </div>
  );
};
