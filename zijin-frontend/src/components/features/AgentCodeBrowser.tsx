'use client';

import React, { useState, useEffect } from 'react';
import { getAgentCode, getRepoRefs, type RepoTreeResponseWithType, type RepoFileResponse, type RepoRefsResponse } from '@/lib/api/registry/endpoints';
import { Button } from '@/components/ui/Button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { showErrorToast } from '@/lib/toast';
import { Loader2, File, Folder, RefreshCw, ChevronRight, ChevronDown, ExternalLink, Copy } from 'lucide-react';
// 暂时使用简单的代码显示，后续可以安装 react-syntax-highlighter 增强语法高亮

interface AgentCodeBrowserProps {
  agentKey: string;
  defaultRef?: string;
  repoUrl?: string;
}

interface FileTreeEntry {
  name: string;
  path: string;
  type: 'dir' | 'file';
  size?: number;
}

export function AgentCodeBrowser({ agentKey, defaultRef = 'main', repoUrl }: AgentCodeBrowserProps) {
  const [ref, setRef] = useState<string>(defaultRef);
  const [refs, setRefs] = useState<RepoRefsResponse | null>(null);
  const [selectedPath, setSelectedPath] = useState<string>('');
  const [allTreeEntries, setAllTreeEntries] = useState<FileTreeEntry[]>([]); // 存储所有文件树条目
  const [fileData, setFileData] = useState<RepoFileResponse | null>(null);
  const [expandedPaths, setExpandedPaths] = useState<Set<string>>(new Set([''])); // 默认展开根目录
  const [loading, setLoading] = useState(false);
  const [loadingRefs, setLoadingRefs] = useState(false);
  const [loadingFile, setLoadingFile] = useState(false);

  // 加载分支/标签列表
  useEffect(() => {
    async function loadRefs() {
      setLoadingRefs(true);
      try {
        const data = await getRepoRefs(agentKey);
        setRefs(data);
      } catch (err: any) {
        showErrorToast(err, '加载分支/标签失败');
      } finally {
        setLoadingRefs(false);
      }
    }
    loadRefs();
  }, [agentKey]);

  // 递归加载整个文件树
  const loadFullTree = async (path: string = '', entries: FileTreeEntry[] = []): Promise<FileTreeEntry[]> => {
    try {
      const data = await getAgentCode(agentKey, ref, path);
      if (data.type === 'tree') {
        const currentEntries = (data.entries || []).map((e) => ({
          name: e.name,
          path: e.path,
          type: e.type,
          size: e.size,
        }));
        
        // 添加当前路径的条目
        entries.push(...currentEntries);
        
        // 递归加载所有子目录
        for (const entry of currentEntries) {
          if (entry.type === 'dir') {
            await loadFullTree(entry.path, entries);
          }
        }
      }
    } catch (err: any) {
      // 忽略单个目录加载失败，继续加载其他目录
      console.warn(`Failed to load tree for path ${path}:`, err);
    }
    return entries;
  };

  // 加载文件树
  const loadTree = async () => {
    setLoading(true);
    try {
      const allEntries = await loadFullTree();
      setAllTreeEntries(allEntries);
    } catch (err: any) {
      showErrorToast(err, '加载文件树失败');
    } finally {
      setLoading(false);
    }
  };

  // 加载文件内容
  const loadFile = async (path: string) => {
    setLoadingFile(true);
    try {
      const data = await getAgentCode(agentKey, ref, path);
      if (data.type === 'file') {
        setFileData(data);
        setSelectedPath(path);
      }
    } catch (err: any) {
      showErrorToast(err, '加载文件失败');
    } finally {
      setLoadingFile(false);
    }
  };

  // 初始加载文件树
  useEffect(() => {
    loadTree();
    setSelectedPath('');
    setFileData(null);
  }, [agentKey, ref]);

  // 处理目录点击（展开/折叠）
  const handleDirClick = (path: string) => {
    const newExpanded = new Set(expandedPaths);
    if (newExpanded.has(path)) {
      newExpanded.delete(path);
    } else {
      newExpanded.add(path);
    }
    setExpandedPaths(newExpanded);
  };

  // 处理文件点击
  const handleFileClick = (path: string) => {
    loadFile(path);
  };

  // 获取指定路径的直接子项
  const getChildren = (parentPath: string): FileTreeEntry[] => {
    return allTreeEntries.filter((entry) => {
      if (parentPath === '') {
        // 根目录：只显示顶层文件/目录
        return !entry.path.includes('/');
      } else {
        // 子目录：显示直接子项
        const relativePath = entry.path.replace(parentPath + '/', '');
        return entry.path.startsWith(parentPath + '/') && !relativePath.includes('/');
      }
    });
  };

  // 渲染文件树节点
  const renderTreeNode = (entry: FileTreeEntry, level: number = 0) => {
    const isExpanded = expandedPaths.has(entry.path);
    const isSelected = selectedPath === entry.path;
    const children = entry.type === 'dir' ? getChildren(entry.path) : [];

    if (entry.type === 'dir') {
      return (
        <div key={entry.path}>
          <button
            onClick={() => handleDirClick(entry.path)}
            className={`w-full text-left px-2 py-1.5 hover:bg-muted rounded flex items-center gap-2 text-sm ${
              isSelected ? 'bg-muted' : ''
            }`}
            style={{ paddingLeft: `${8 + level * 16}px` }}
          >
            {isExpanded ? (
              <ChevronDown className="w-4 h-4 flex-shrink-0" />
            ) : (
              <ChevronRight className="w-4 h-4 flex-shrink-0" />
            )}
            <Folder className="w-4 h-4 text-blue-500 flex-shrink-0" />
            <span className="truncate">{entry.name}</span>
          </button>
          {isExpanded && children.length > 0 && (
            <div>
              {children
                .sort((a, b) => {
                  // 目录在前，文件在后，然后按名称排序
                  if (a.type !== b.type) {
                    return a.type === 'dir' ? -1 : 1;
                  }
                  return a.name.localeCompare(b.name);
                })
                .map((child) => renderTreeNode(child, level + 1))}
            </div>
          )}
        </div>
      );
    } else {
      return (
        <button
          key={entry.path}
          onClick={() => handleFileClick(entry.path)}
          className={`w-full text-left px-2 py-1.5 hover:bg-muted rounded flex items-center gap-2 text-sm ${
            isSelected ? 'bg-muted font-medium' : ''
          }`}
          style={{ paddingLeft: `${8 + level * 16}px` }}
        >
          <span className="w-4 h-4 flex-shrink-0" /> {/* 占位符，对齐目录的图标 */}
          <File className="w-4 h-4 text-gray-500 flex-shrink-0" />
          <span className="truncate flex-1">{entry.name}</span>
          {entry.size && (
            <span className="text-xs text-muted-foreground ml-auto flex-shrink-0">
              {(entry.size / 1024).toFixed(1)} KB
            </span>
          )}
        </button>
      );
    }
  };

  // 获取文件语言类型
  const getLanguage = (filename: string): string => {
    const ext = filename.split('.').pop()?.toLowerCase() || '';
    const langMap: Record<string, string> = {
      py: 'python',
      js: 'javascript',
      jsx: 'javascript',
      ts: 'typescript',
      tsx: 'typescript',
      yaml: 'yaml',
      yml: 'yaml',
      json: 'json',
      md: 'markdown',
      txt: 'text',
      sh: 'bash',
      dockerfile: 'dockerfile',
      xml: 'xml',
      html: 'html',
      css: 'css',
    };
    return langMap[ext] || 'text';
  };

  // 复制代码
  const handleCopyCode = () => {
    if (fileData?.content) {
      navigator.clipboard.writeText(fileData.content);
      showErrorToast(null, '代码已复制到剪贴板');
    }
  };

  return (
    <Card className="h-full flex flex-col min-w-0">
      <CardHeader className="flex-shrink-0">
        <div className="flex items-center justify-between">
          <CardTitle>代码浏览</CardTitle>
          <div className="flex items-center gap-2">
            <select
              value={ref}
              onChange={(e) => setRef(e.target.value)}
              className="px-3 py-1.5 text-sm border rounded-md bg-background"
              disabled={loadingRefs}
            >
              {refs?.branches.map((branch) => (
                <option key={branch.name} value={branch.name}>
                  {branch.name} (branch)
                </option>
              ))}
              {refs?.tags.map((tag) => (
                <option key={tag.name} value={tag.name}>
                  {tag.name} (tag)
                </option>
              ))}
            </select>
            <Button variant="outline" size="sm" onClick={() => loadTree()} disabled={loading}>
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
            </Button>
            {repoUrl && (
              <Button variant="outline" size="sm" asChild>
                <a href={repoUrl} target="_blank" rel="noreferrer" className="flex items-center gap-1">
                  <ExternalLink className="w-4 h-4" />
                  在 Gitea 中打开
                </a>
              </Button>
            )}
          </div>
        </div>
      </CardHeader>
      <CardContent className="flex-1 flex gap-4 overflow-hidden p-4 min-w-0">
        {/* 左侧：文件树 */}
        <div className="w-64 border rounded-lg overflow-auto flex-shrink-0">
          {loading ? (
            <div className="flex items-center justify-center py-8">
              <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
            </div>
          ) : allTreeEntries.length > 0 ? (
            <div className="p-2">
              {getChildren('')
                .sort((a, b) => {
                  // 目录在前，文件在后，然后按名称排序
                  if (a.type !== b.type) {
                    return a.type === 'dir' ? -1 : 1;
                  }
                  return a.name.localeCompare(b.name);
                })
                .map((entry) => renderTreeNode(entry, 0))}
            </div>
          ) : (
            <div className="flex items-center justify-center py-8 text-muted-foreground text-sm">
              暂无文件
            </div>
          )}
        </div>

        {/* 右侧：文件内容 */}
        <div className="flex-1 flex flex-col overflow-hidden border rounded-lg min-w-0">
          {loadingFile ? (
            <div className="flex items-center justify-center py-8 flex-1">
              <Loader2 className="w-6 h-6 animate-spin text-muted-foreground" />
            </div>
          ) : fileData ? (
            <>
              {/* 文件头部 */}
              <div className="flex items-center justify-between px-4 py-2 border-b bg-muted/50 flex-shrink-0">
                <div className="flex items-center gap-2 min-w-0">
                  <File className="w-4 h-4 text-muted-foreground flex-shrink-0" />
                  <span className="font-mono text-sm truncate">{fileData.path}</span>
                </div>
                <div className="flex items-center gap-3 flex-shrink-0">
                  {fileData.last_commit && (
                    <span className="text-xs text-muted-foreground whitespace-nowrap">
                      最后提交: {fileData.last_commit.sha.slice(0, 7)} by {fileData.last_commit.author}
                    </span>
                  )}
                  <Button variant="ghost" size="sm" onClick={handleCopyCode}>
                    <Copy className="w-4 h-4" />
                  </Button>
                </div>
              </div>

              {/* 代码内容 */}
              <div className="flex-1 overflow-auto bg-gray-900 text-gray-100 min-w-0">
                <div className="overflow-x-auto">
                  <pre className="p-4 font-mono text-sm whitespace-pre min-w-fit">
                    <code className="block">
                      {fileData.content.split('\n').map((line, idx) => (
                        <div key={idx} className="flex whitespace-nowrap">
                          <span className="text-gray-500 mr-4 select-none w-12 text-right flex-shrink-0">
                            {idx + 1}
                          </span>
                          <span className="whitespace-pre">{line || ' '}</span>
                        </div>
                      ))}
                    </code>
                  </pre>
                </div>
              </div>
            </>
          ) : (
            <div className="flex items-center justify-center flex-1 text-muted-foreground">
              选择文件查看内容
            </div>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
