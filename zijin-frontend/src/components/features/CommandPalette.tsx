'use client';

import * as React from 'react';
import { useRouter } from 'next/navigation';
import { Command } from 'cmdk';
import { cn } from '@/lib/utils';
import {
  Bot,
  FileText,
  Globe,
  Play,
  Plus,
  Search,
  Settings,
  Calendar,
  BarChart,
  Shield,
  Key,
  Database,
  X,
} from 'lucide-react';

interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

interface SearchResult {
  id: string;
  type: 'agent' | 'plan' | 'site' | 'run' | 'action';
  title: string;
  description?: string;
  href?: string;
  action?: () => void;
  icon?: React.ReactNode;
}

// 快捷操作
const QUICK_ACTIONS: SearchResult[] = [
  {
    id: 'new-agent',
    type: 'action',
    title: '新建 Agent',
    description: '创建一个新的 Agent',
    href: '/agents/editor/new',
    icon: <Plus className="h-4 w-4" />,
  },
  {
    id: 'new-plan',
    type: 'action',
    title: '新建计划',
    description: '创建一个新的执行计划',
    href: '/plans/editor/new',
    icon: <Plus className="h-4 w-4" />,
  },
  {
    id: 'new-site',
    type: 'action',
    title: '新建站点',
    description: '配置一个新的站点',
    href: '/sites',
    icon: <Plus className="h-4 w-4" />,
  },
  {
    id: 'new-schedule',
    type: 'action',
    title: '新建调度任务',
    description: '创建定时任务',
    href: '/scheduler',
    icon: <Plus className="h-4 w-4" />,
  },
];

// 导航页面
const NAVIGATION_PAGES: SearchResult[] = [
  {
    id: 'nav-dashboard',
    type: 'action',
    title: '仪表盘',
    description: '查看系统概览',
    href: '/dashboard',
    icon: <BarChart className="h-4 w-4" />,
  },
  {
    id: 'nav-agents',
    type: 'action',
    title: 'Agent 管理',
    description: '管理所有 Agent',
    href: '/agents',
    icon: <Bot className="h-4 w-4" />,
  },
  {
    id: 'nav-plans',
    type: 'action',
    title: '计划管理',
    description: '管理执行计划',
    href: '/plans',
    icon: <FileText className="h-4 w-4" />,
  },
  {
    id: 'nav-sites',
    type: 'action',
    title: '站点管理',
    description: '管理站点配置',
    href: '/sites',
    icon: <Globe className="h-4 w-4" />,
  },
  {
    id: 'nav-runs',
    type: 'action',
    title: '运行记录',
    description: '查看执行历史',
    href: '/runs',
    icon: <Play className="h-4 w-4" />,
  },
  {
    id: 'nav-scheduler',
    type: 'action',
    title: '调度器',
    description: '管理定时任务',
    href: '/scheduler',
    icon: <Calendar className="h-4 w-4" />,
  },
  {
    id: 'nav-approvals',
    type: 'action',
    title: '审批中心',
    description: '处理待审批任务',
    href: '/approvals',
    icon: <Shield className="h-4 w-4" />,
  },
  {
    id: 'nav-credentials',
    type: 'action',
    title: '凭证管理',
    description: '管理 API 凭证',
    href: '/gateway/credentials',
    icon: <Key className="h-4 w-4" />,
  },
  {
    id: 'nav-models',
    type: 'action',
    title: '模型配置',
    description: '管理 LLM 模型',
    href: '/gateway/models',
    icon: <Database className="h-4 w-4" />,
  },
  {
    id: 'nav-insights',
    type: 'action',
    title: '洞见分析',
    description: '查看内容表现',
    href: '/insights',
    icon: <BarChart className="h-4 w-4" />,
  },
];

// 类型图标
function getTypeIcon(type: string) {
  switch (type) {
    case 'agent':
      return <Bot className="h-4 w-4" />;
    case 'plan':
      return <FileText className="h-4 w-4" />;
    case 'site':
      return <Globe className="h-4 w-4" />;
    case 'run':
      return <Play className="h-4 w-4" />;
    default:
      return <Settings className="h-4 w-4" />;
  }
}

export function CommandPalette({ open, onOpenChange }: CommandPaletteProps) {
  const router = useRouter();
  const [search, setSearch] = React.useState('');
  const [searchResults, setSearchResults] = React.useState<SearchResult[]>([]);
  const [isSearching, setIsSearching] = React.useState(false);

  // 搜索逻辑（模拟，实际应调用 API）
  React.useEffect(() => {
    if (!search.trim()) {
      setSearchResults([]);
      return;
    }

    setIsSearching(true);
    // 模拟搜索延迟
    const timer = setTimeout(() => {
      // 这里应该调用实际的搜索 API
      // 目前只是过滤导航页面
      const filtered = NAVIGATION_PAGES.filter(
        (page) =>
          page.title.toLowerCase().includes(search.toLowerCase()) ||
          page.description?.toLowerCase().includes(search.toLowerCase())
      );
      setSearchResults(filtered);
      setIsSearching(false);
    }, 200);

    return () => clearTimeout(timer);
  }, [search]);

  const handleSelect = (result: SearchResult) => {
    if (result.href) {
      router.push(result.href);
    } else if (result.action) {
      result.action();
    }
    onOpenChange(false);
    setSearch('');
  };

  // 键盘快捷键
  React.useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key === 'k') {
        e.preventDefault();
        onOpenChange(!open);
      }
      if (e.key === 'Escape') {
        onOpenChange(false);
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => document.removeEventListener('keydown', handleKeyDown);
  }, [open, onOpenChange]);

  if (!open) return null;

  return (
    <div className="fixed inset-0 z-50">
      {/* 背景遮罩 */}
      <div
        className="fixed inset-0 bg-black/50"
        onClick={() => onOpenChange(false)}
      />

      {/* 命令面板 */}
      <div className="fixed top-[20%] left-1/2 -translate-x-1/2 w-full max-w-[640px] mx-4">
        <Command
          className="bg-card border shadow-2xl rounded-xl overflow-hidden"
          shouldFilter={false}
        >
          {/* 搜索输入 */}
          <div className="flex items-center border-b px-4">
            <Search className="h-4 w-4 text-muted-foreground" />
            <Command.Input
              value={search}
              onValueChange={setSearch}
              placeholder="搜索 Agent、计划、站点..."
              className="flex-1 px-3 py-4 text-sm bg-transparent outline-none placeholder:text-muted-foreground"
            />
            <kbd className="hidden sm:inline-flex px-2 py-1 text-xs text-muted-foreground bg-muted rounded">
              ESC
            </kbd>
            <button
              onClick={() => onOpenChange(false)}
              className="ml-2 p-1 hover:bg-muted rounded"
            >
              <X className="h-4 w-4" />
            </button>
          </div>

          {/* 搜索结果 */}
          <Command.List className="max-h-[400px] overflow-y-auto p-2">
            {isSearching && (
              <Command.Loading className="py-6 text-center text-sm text-muted-foreground">
                搜索中...
              </Command.Loading>
            )}

            <Command.Empty className="py-6 text-center text-sm text-muted-foreground">
              未找到结果
            </Command.Empty>

            {/* 搜索结果 */}
            {searchResults.length > 0 && (
              <Command.Group heading="搜索结果">
                {searchResults.map((result) => (
                  <Command.Item
                    key={result.id}
                    value={result.id}
                    onSelect={() => handleSelect(result)}
                    className="flex items-center gap-3 px-3 py-2 rounded-lg cursor-pointer hover:bg-accent aria-selected:bg-accent"
                  >
                    <span className="text-muted-foreground">
                      {result.icon || getTypeIcon(result.type)}
                    </span>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium truncate">{result.title}</p>
                      {result.description && (
                        <p className="text-xs text-muted-foreground truncate">
                          {result.description}
                        </p>
                      )}
                    </div>
                  </Command.Item>
                ))}
              </Command.Group>
            )}

            {/* 快捷操作 */}
            {!search && (
              <>
                <Command.Group heading="快捷操作">
                  {QUICK_ACTIONS.map((action) => (
                    <Command.Item
                      key={action.id}
                      value={action.id}
                      onSelect={() => handleSelect(action)}
                      className="flex items-center gap-3 px-3 py-2 rounded-lg cursor-pointer hover:bg-accent aria-selected:bg-accent"
                    >
                      <span className="text-muted-foreground">{action.icon}</span>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium">{action.title}</p>
                        <p className="text-xs text-muted-foreground">
                          {action.description}
                        </p>
                      </div>
                    </Command.Item>
                  ))}
                </Command.Group>

                <Command.Group heading="导航">
                  {NAVIGATION_PAGES.slice(0, 6).map((page) => (
                    <Command.Item
                      key={page.id}
                      value={page.id}
                      onSelect={() => handleSelect(page)}
                      className="flex items-center gap-3 px-3 py-2 rounded-lg cursor-pointer hover:bg-accent aria-selected:bg-accent"
                    >
                      <span className="text-muted-foreground">{page.icon}</span>
                      <div className="flex-1 min-w-0">
                        <p className="text-sm font-medium">{page.title}</p>
                        <p className="text-xs text-muted-foreground">
                          {page.description}
                        </p>
                      </div>
                    </Command.Item>
                  ))}
                </Command.Group>
              </>
            )}
          </Command.List>

          {/* 底部提示 */}
          <div className="border-t px-4 py-2 flex items-center justify-between text-xs text-muted-foreground">
            <div className="flex items-center gap-4">
              <span className="flex items-center gap-1">
                <kbd className="px-1.5 py-0.5 bg-muted rounded">↑↓</kbd>
                导航
              </span>
              <span className="flex items-center gap-1">
                <kbd className="px-1.5 py-0.5 bg-muted rounded">↵</kbd>
                选择
              </span>
              <span className="flex items-center gap-1">
                <kbd className="px-1.5 py-0.5 bg-muted rounded">ESC</kbd>
                关闭
              </span>
            </div>
            <span>⌘K 打开命令面板</span>
          </div>
        </Command>
      </div>
    </div>
  );
}

// 命令面板 Provider
export function useCommandPalette() {
  const [open, setOpen] = React.useState(false);

  return {
    open,
    setOpen,
    toggle: () => setOpen((prev) => !prev),
  };
}
