/**
 * 代码浏览组件
 * 支持文件树浏览、代码查看、版本切换
 */
'use client';

import React, { useState, useEffect } from 'react';
import { getRepoTree, getRepoFile, getRepoRefs, type RepoTreeEntry, type RepoFileResponse, type RepoRefsResponse } from '@/lib/api/registry/endpoints';
import { CodeViewer } from '../CodeViewer';
import { Button } from '@/components/ui/Button';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Input } from '@/components/ui/input';
import { File, Folder, ExternalLink, ChevronRight, ChevronDown, Loader2 } from 'lucide-react';
import { showErrorToast } from '@/lib/toast';

interface CodeBrowserProps {
  agentKey: string;
  repoUrl?: string;
}

interface FileTreeNode {
  name: string;
  type: 'dir' | 'file';
  path: string;
  size?: number;
  children?: FileTreeNode[];
  expanded?: boolean;
}

function buildFileTree(entries: RepoTreeEntry[]): FileTreeNode[] {
  const tree: FileTreeNode[] = [];
  const pathMap = new Map<string, FileTreeNode>();

  // 先创建所有节点
  entries.forEach((entry) => {
    const node: FileTreeNode = {
      name: entry.name,
      type: entry.type,
      path: entry.path,
      size: entry.size,
      children: entry.type === 'dir' ? [] : undefined,
      expanded: false,
    };
    pathMap.set(entry.path, node);
  });

  // 构建树结构
  entries.forEach((entry) => {
    const node = pathMap.get(entry.path)!;
    if (entry.path === '/') {
      tree.push(node);
    } else {
      const parentPath = entry.path.substring(0, entry.path.lastIndexOf('/')) || '/';
      const parent = pathMap.get(parentPath);
      if (parent && parent.type === 'dir') {
        parent.children = parent.children || [];
        parent.children.push(node);
      } else {
        tree.push(node);
      }
    }
  });

  // 排序：目录在前，文件在后
  const sortNodes = (nodes: FileTreeNode[]) => {
    nodes.sort((a, b) => {
      if (a.type !== b.type) {
        return a.type === 'dir' ? -1 : 1;
      }
      return a.name.localeCompare(b.name);
    });
    nodes.forEach((node) => {
      if (node.children) {
        sortNodes(node.children);
      }
    });
  };

  sortNodes(tree);
  return tree;
}

function getLanguageFromPath(path: string): string {
  const ext = path.split('.').pop()?.toLowerCase() || '';
  const langMap: Record<string, string> = {
    py: 'python',
    yaml: 'yaml',
    yml: 'yaml',
    json: 'json',
    js: 'javascript',
    ts: 'typescript',
    tsx: 'typescript',
    jsx: 'javascript',
    sh: 'bash',
    bash: 'bash',
    dockerfile: 'dockerfile',
    md: 'markdown',
    txt: 'text',
  };
  return langMap[ext] || 'text';
}

export function CodeBrowser({ agentKey, repoUrl }: CodeBrowserProps) {
  const [selectedRef, setSelectedRef] = useState<string>('main');
  const [selectedPath, setSelectedPath] = useState<string>('');
  const [expandedPaths, setExpandedPaths] = useState<Set<string>>(new Set());

  const [refs, setRefs] = useState<RepoRefsResponse | null>(null);
  const [treeData, setTreeData] = useState<{ ref: string; path: string; entries: RepoTreeEntry[] } | null>(null);
  const [fileData, setFileData] = useState<RepoFileResponse | null>(null);
  const [refsLoading, setRefsLoading] = useState(false);
  const [treeLoading, setTreeLoading] = useState(false);
  const [fileLoading, setFileLoading] = useState(false);

  // 获取分支/标签列表
  useEffect(() => {
    if (!repoUrl) return;
    setRefsLoading(true);
    getRepoRefs(agentKey)
      .then(setRefs)
      .catch((err) => {
        console.error('Failed to fetch refs:', err);
        showErrorToast('获取分支/标签列表失败');
      })
      .finally(() => setRefsLoading(false));
  }, [agentKey, repoUrl]);

  // 获取文件树
  useEffect(() => {
    if (!repoUrl) return;
    setTreeLoading(true);
    getRepoTree(agentKey, selectedRef, selectedPath)
      .then(setTreeData)
      .catch((err) => {
        console.error('Failed to fetch tree:', err);
        showErrorToast('获取文件树失败');
      })
      .finally(() => setTreeLoading(false));
  }, [agentKey, selectedRef, selectedPath, repoUrl]);

  // 获取文件内容
  useEffect(() => {
    if (!repoUrl || !selectedPath || selectedPath.endsWith('/')) {
      setFileData(null);
      return;
    }
    setFileLoading(true);
    getRepoFile(agentKey, selectedPath, selectedRef)
      .then(setFileData)
      .catch((err) => {
        console.error('Failed to fetch file:', err);
        showErrorToast('获取文件内容失败');
      })
      .finally(() => setFileLoading(false));
  }, [agentKey, selectedPath, selectedRef, repoUrl]);

  // 构建文件树
  const fileTree = treeData ? buildFileTree(treeData.entries) : [];

  // 切换展开/折叠
  const toggleExpand = (path: string) => {
    const newExpanded = new Set(expandedPaths);
    if (newExpanded.has(path)) {
      newExpanded.delete(path);
    } else {
      newExpanded.add(path);
    }
    setExpandedPaths(newExpanded);
  };

  // 选择文件
  const handleSelectFile = (path: string, type: 'dir' | 'file') => {
    if (type === 'dir') {
      toggleExpand(path);
    } else {
      setSelectedPath(path);
    }
  };

  // 渲染文件树节点
  const renderTreeNode = (node: FileTreeNode, level: number = 0) => {
    const isExpanded = expandedPaths.has(node.path);
    const isSelected = selectedPath === node.path && node.type === 'file';

    return (
      <div key={node.path}>
        <div
          className={`flex items-center gap-1 px-2 py-1 cursor-pointer hover:bg-muted rounded text-sm ${
            isSelected ? 'bg-muted font-medium' : ''
          }`}
          style={{ paddingLeft: `${level * 16 + 8}px` }}
          onClick={() => handleSelectFile(node.path, node.type)}
        >
          {node.type === 'dir' ? (
            <>
              {isExpanded ? (
                <ChevronDown className="w-4 h-4 text-muted-foreground" />
              ) : (
                <ChevronRight className="w-4 h-4 text-muted-foreground" />
              )}
              <Folder className="w-4 h-4 text-blue-500" />
            </>
          ) : (
            <>
              <div className="w-4 h-4" /> {/* 占位符 */}
              <File className="w-4 h-4 text-gray-500" />
            </>
          )}
          <span className="flex-1 truncate">{node.name}</span>
          {node.size !== undefined && (
            <span className="text-xs text-muted-foreground">
              {(node.size / 1024).toFixed(1)} KB
            </span>
          )}
        </div>
        {node.type === 'dir' && isExpanded && node.children && (
          <div>{node.children.map((child) => renderTreeNode(child, level + 1))}</div>
        )}
      </div>
    );
  };

  // 所有可用的 ref（分支 + 标签）
  const allRefs: string[] = [];
  if (refs) {
    allRefs.push(...refs.branches.map((b) => b.name));
    allRefs.push(...refs.tags.map((t) => t.name));
  }

  if (!repoUrl) {
    return (
      <div className="flex flex-col items-center justify-center h-64 text-muted-foreground">
        <File className="w-16 h-16 mb-4 opacity-50" />
        <p className="text-lg font-medium mb-2">暂无代码仓库</p>
        <p className="text-sm">此 Agent 未关联 Git 代码仓库</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full">
      {/* 工具栏 */}
      <div className="flex items-center gap-4 p-4 border-b bg-muted/30">
        <div className="flex items-center gap-2">
          <label className="text-sm text-muted-foreground">分支/版本:</label>
          <Select value={selectedRef} onValueChange={setSelectedRef} disabled={refsLoading}>
            <SelectTrigger className="w-48">
              <SelectValue placeholder="选择分支/版本" />
            </SelectTrigger>
            <SelectContent>
              {allRefs.map((ref) => (
                <SelectItem key={ref} value={ref}>
                  {ref}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        </div>
        <a
          href={repoUrl}
          target="_blank"
          rel="noopener noreferrer"
          className="ml-auto flex items-center gap-1 text-sm text-blue-600 hover:underline"
        >
          <ExternalLink className="w-4 h-4" />
          在 Gitea 中打开
        </a>
      </div>

      {/* 主内容区 */}
      <div className="flex flex-1 overflow-hidden">
        {/* 文件树 */}
        <div className="w-64 border-r overflow-auto bg-muted/20">
          {treeLoading ? (
            <div className="flex items-center justify-center p-8">
              <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
            </div>
          ) : fileTree.length === 0 ? (
            <div className="p-4 text-sm text-muted-foreground text-center">空目录</div>
          ) : (
            <div className="p-2">{fileTree.map((node) => renderTreeNode(node))}</div>
          )}
        </div>

        {/* 文件内容 */}
        <div className="flex-1 overflow-auto">
          {fileLoading ? (
            <div className="flex items-center justify-center h-full">
              <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
            </div>
          ) : fileData ? (
            <div className="h-full flex flex-col">
              {/* 文件头 */}
              <div className="flex items-center justify-between p-3 border-b bg-muted/30">
                <span className="font-mono text-sm">{fileData.path}</span>
                <div className="flex items-center gap-4 text-sm text-muted-foreground">
                  <span>{(fileData.size / 1024).toFixed(1)} KB</span>
                  <span>{fileData.content.split('\n').length} 行</span>
                  <span>{getLanguageFromPath(fileData.path)}</span>
                </div>
              </div>

              {/* 代码内容 */}
              <div className="flex-1 overflow-auto">
                <CodeViewer
                  code={fileData.content}
                  language={getLanguageFromPath(fileData.path)}
                  filename={fileData.name}
                  maxHeight="100%"
                />
              </div>

              {/* 提交信息 */}
              {fileData.last_commit && (
                <div className="p-2 border-t bg-muted/30 text-xs text-muted-foreground">
                  最后提交: {fileData.last_commit.sha} "{fileData.last_commit.message}" (
                  {new Date(fileData.last_commit.date).toLocaleString('zh-CN')})
                </div>
              )}
            </div>
          ) : (
            <div className="flex items-center justify-center h-full text-muted-foreground">
              选择文件查看内容
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

