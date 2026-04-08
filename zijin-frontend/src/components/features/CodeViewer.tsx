/**
 * 代码查看器组件
 * 用于显示代码内容，支持语法高亮
 */
'use client';

import React from 'react';

interface CodeViewerProps {
  code: string;
  language?: string;
  filename?: string;
  maxHeight?: string;
}

export const CodeViewer: React.FC<CodeViewerProps> = ({
  code,
  language = 'text',
  filename,
  maxHeight = '400px',
}) => {
  // 简单的语法高亮（基于语言类型）
  const getLanguageClass = (lang: string) => {
    const langMap: Record<string, string> = {
      python: 'python',
      yaml: 'yaml',
      yml: 'yaml',
      json: 'json',
      javascript: 'javascript',
      typescript: 'typescript',
      bash: 'bash',
      shell: 'bash',
      dockerfile: 'dockerfile',
      markdown: 'markdown',
      text: 'text',
    };
    return langMap[lang.toLowerCase()] || 'text';
  };

  const langClass = getLanguageClass(language);

  return (
    <div className="border rounded-lg overflow-hidden">
      {filename && (
        <div className="bg-gray-100 dark:bg-gray-800 px-4 py-2 border-b text-sm font-mono text-gray-700 dark:text-gray-300">
          {filename}
        </div>
      )}
      <div className="relative">
        <pre
          className={`bg-gray-900 text-gray-100 p-4 font-mono text-sm overflow-auto ${langClass}`}
          style={{ maxHeight }}
        >
          <code>{code}</code>
        </pre>
        <button
          onClick={() => {
            navigator.clipboard.writeText(code);
          }}
          className="absolute top-2 right-2 px-2 py-1 bg-gray-700 hover:bg-gray-600 text-white text-xs rounded opacity-75 hover:opacity-100 transition-opacity"
          title="复制代码"
        >
          复制
        </button>
      </div>
    </div>
  );
};

