/**
 * 布局组件 - Sidebar (左侧菜单栏)
 * P2-1: 支持响应式折叠
 */
'use client'

import React, { useState, useEffect, createContext, useContext } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { ChevronDownIcon, ChevronRightIcon, ChevronLeftIcon, MenuIcon } from 'lucide-react';
import { useCurrentUser } from '@/hooks/use-current-user';
import { cn } from '@/lib/utils';

// 菜单展开状态缓存键
const MENU_EXPANDED_KEY = 'zijin_sidebar_expanded';
const SIDEBAR_COLLAPSED_KEY = 'zijin_sidebar_collapsed';

// Sidebar Context - 用于子组件访问折叠状态
interface SidebarContextValue {
  isCollapsed: boolean;
  setIsCollapsed: (collapsed: boolean) => void;
  isMobileOpen: boolean;
  setIsMobileOpen: (open: boolean) => void;
}

const SidebarContext = createContext<SidebarContextValue | null>(null);

export function useSidebar() {
  const context = useContext(SidebarContext);
  if (!context) {
    throw new Error('useSidebar must be used within SidebarProvider');
  }
  return context;
}

// Provider 组件
export function SidebarProvider({ children }: { children: React.ReactNode }) {
  const [isCollapsed, setIsCollapsed] = useState(() => {
    if (typeof window === 'undefined') return false;
    try {
      return localStorage.getItem(SIDEBAR_COLLAPSED_KEY) === 'true';
    } catch {
      return false;
    }
  });
  const [isMobileOpen, setIsMobileOpen] = useState(false);

  // 响应式处理：在小屏幕上自动折叠
  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth < 1024) {
        setIsCollapsed(true);
      }
    };

    // 初始检查
    handleResize();

    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  // 保存折叠状态
  useEffect(() => {
    if (typeof window !== 'undefined') {
      try {
        localStorage.setItem(SIDEBAR_COLLAPSED_KEY, String(isCollapsed));
      } catch {
        // 忽略
      }
    }
  }, [isCollapsed]);

  return (
    <SidebarContext.Provider value={{ isCollapsed, setIsCollapsed, isMobileOpen, setIsMobileOpen }}>
      {children}
    </SidebarContext.Provider>
  );
}

// 菜单组类型定义（符合设计文档 frontend-interaction-design.md）
interface MenuItem {
  label: string;
  href: string;
  icon?: string; // 图标名称（可选，当前未使用）
  badge?: 'new' | 'beta';
  permission?: 'admin' | 'operator' | 'observer';
  hidden?: boolean; // 用于隐藏老路由
}

interface MenuGroup {
  id: string;
  label: string;
  items: MenuItem[];
  adminOnly?: boolean;
}

// 菜单项定义（符合设计文档要求）
const menuGroups: MenuGroup[] = [
  {
    id: 'workspace',
    label: '工作台',
    items: [
      { label: '仪表盘', href: '/dashboard' },
      { label: '运行监控', href: '/plan-runs' },
      { label: '审核工作台', href: '/approvals' },
    ],
  },
  {
    id: 'agent-management',
    label: 'Agent 管理',
    items: [
      { label: 'Agent 列表', href: '/atomic-agents', badge: 'new' },
      { label: 'Meta-Agent (原子架构师)', href: '/meta-agent' },
      // 老路由 - 菜单隐藏，代码保留
      { label: 'Agent 名录', href: '/agents', hidden: true },
    ],
  },
  {
    id: 'plan-orchestration',
    label: '计划编排',
    items: [
      { label: 'Plan 列表', href: '/site-plans', badge: 'new' },
      { label: 'Plan-Agent (站点架构师)', href: '/plan-architect' },
      { label: '影响分析', href: '/plan-impact' },
      // 老路由 - 菜单隐藏，代码保留
      { label: '计划管理', href: '/plans', hidden: true },
    ],
  },
  {
    id: 'site-management',
    label: '站点管理',
    items: [
      { label: '站点列表', href: '/sites' },
      { label: '站点组', href: '/site-groups', permission: 'admin' },
      { label: '调度器', href: '/scheduler' },
    ],
  },
  {
    id: 'assets-knowledge',
    label: '资产与知识',
    items: [
      { label: '素材库', href: '/assets' },
      { label: '知识库', href: '/knowledge' },
      { label: '合规中心', href: '/compliance', permission: 'admin' },
    ],
  },
  {
    id: 'platform-engines',
    label: '平台引擎',
    adminOnly: true,
    items: [
      { label: '引擎配置', href: '/platform-engines' },
    ],
  },
  {
    id: 'gateway',
    label: 'LLM 网关',
    adminOnly: true,
    items: [
      { label: '模型路由', href: '/gateway/models' },
      { label: '凭证管理', href: '/gateway/credentials' },
      { label: 'Playground', href: '/gateway/playground' },
      { label: '调用日志', href: '/gateway/logs' },
    ],
  },
];

export const Sidebar: React.FC = () => {
  const pathname = usePathname();
  const { isAdmin = false, role } = useCurrentUser();
  
  // 检查菜单项权限
  const hasPermission = (item: MenuItem): boolean => {
    // 如果菜单项被隐藏，直接返回 false
    if (item.hidden) {
      return false;
    }
    
    // 如果没有指定权限要求，所有人都可以访问
    if (!item.permission) {
      return true;
    }
    
    // 权限检查
    if (item.permission === 'admin') {
      return isAdmin;
    }
    // operator 和 observer 暂时都允许（未来可以细化）
    if (item.permission === 'operator' || item.permission === 'observer') {
      return role !== null; // 只要有角色就可以
    }
    
    return true;
  };
  const [isCollapsed, setIsCollapsed] = useState(() => {
    if (typeof window === 'undefined') return false;
    try {
      return localStorage.getItem(SIDEBAR_COLLAPSED_KEY) === 'true';
    } catch {
      return false;
    }
  });

  // 从 localStorage 加载菜单展开状态
  const loadExpandedState = (): Record<string, boolean> => {
    if (typeof window === 'undefined') return {};
    try {
      const saved = localStorage.getItem(MENU_EXPANDED_KEY);
      return saved ? JSON.parse(saved) : {};
    } catch {
      return {};
    }
  };

  // 保存菜单展开状态到 localStorage
  const saveExpandedState = (state: Record<string, boolean>) => {
    if (typeof window === 'undefined') return;
    try {
      localStorage.setItem(MENU_EXPANDED_KEY, JSON.stringify(state));
    } catch {
      // 忽略存储错误
    }
  };

  // 保存折叠状态
  const saveCollapsedState = (collapsed: boolean) => {
    if (typeof window === 'undefined') return;
    try {
      localStorage.setItem(SIDEBAR_COLLAPSED_KEY, String(collapsed));
    } catch {
      // 忽略
    }
  };

  // 初始化展开状态
  const [expandedMenus, setExpandedMenus] = useState<Record<string, boolean>>(() => {
    const saved = loadExpandedState();
    // 如果当前路径匹配某个菜单组，自动展开
    const autoExpand: Record<string, boolean> = { ...saved };
    menuGroups.forEach((group) => {
      // 在初始化时，简单检查路径匹配（不进行权限检查，因为权限检查需要 role）
      if (group.items.some(item => !item.hidden && (pathname === item.href || pathname.startsWith(item.href + '/')))) {
        autoExpand[group.id] = true;
      }
    });
    return autoExpand;
  });

  // 响应式处理
  useEffect(() => {
    const handleResize = () => {
      if (window.innerWidth < 1024) {
        // 小屏幕自动折叠
        setIsCollapsed(true);
      } else {
        // 大屏幕时，恢复 localStorage 中保存的状态
        // 如果 localStorage 中没有保存状态，默认展开
        try {
          const saved = localStorage.getItem(SIDEBAR_COLLAPSED_KEY);
          if (saved === null) {
            // 如果没有保存的状态，默认展开
            setIsCollapsed(false);
          } else {
            // 使用保存的状态
            setIsCollapsed(saved === 'true');
          }
        } catch {
          // 如果读取失败，默认展开
          setIsCollapsed(false);
        }
      }
    };
    handleResize();
    window.addEventListener('resize', handleResize);
    return () => window.removeEventListener('resize', handleResize);
  }, []);

  // 当路径变化时，自动展开匹配的菜单组
  useEffect(() => {
    setExpandedMenus(prev => {
      const newExpanded: Record<string, boolean> = { ...prev };
      let changed = false;
      
      menuGroups.forEach((group) => {
        const visibleItems = group.items.filter(item => hasPermission(item));
        const shouldExpand = visibleItems.some(
          item => pathname === item.href || pathname.startsWith(item.href + '/')
        );
        if (shouldExpand && !newExpanded[group.id]) {
          newExpanded[group.id] = true;
          changed = true;
        }
      });
      
      if (changed) {
        saveExpandedState(newExpanded);
        return newExpanded;
      }
      return prev;
    });
  }, [pathname, isAdmin, role]);

  // 切换菜单展开状态
  const toggleMenu = (groupId: string) => {
    if (isCollapsed) return; // 折叠状态下不切换菜单
    const newExpanded = {
      ...expandedMenus,
      [groupId]: !expandedMenus[groupId],
    };
    setExpandedMenus(newExpanded);
    saveExpandedState(newExpanded);
  };

  // 切换侧边栏折叠状态
  const toggleCollapsed = () => {
    const newCollapsed = !isCollapsed;
    setIsCollapsed(newCollapsed);
    saveCollapsedState(newCollapsed);
  };

  // 检查路径是否匹配菜单项
  const isActive = (href: string): boolean => {
    if (pathname === href) return true;
    // 特殊处理：/agents
    if (href === '/agents') {
      if (pathname === '/agents') {
        return true;
      }
      if (!pathname.startsWith('/agents/')) {
        return false;
      }
      if (pathname.startsWith('/agents/editor')) {
        return false;
      }
      const excluded = ['/agents/factory', '/agents/getting-started', '/agents/manifest-generator'];
      return !excluded.includes(pathname);
    }
    // 特殊处理：/plans
    if (href === '/plans') {
      return pathname.startsWith('/plans');
    }
    // 特殊处理：/plan-runs
    if (href === '/plan-runs') {
      return pathname.startsWith('/plan-runs');
    }
    return false;
  };

  // 获取菜单组的第一个活跃项（用于折叠状态显示）
  const getFirstActiveItem = (items: MenuItem[]): MenuItem | null => {
    return items.find(item => isActive(item.href)) || null;
  };

  return (
    <aside
      className={cn(
        'bg-card border-r border-border h-screen overflow-y-auto transition-all duration-300 flex flex-col',
        isCollapsed ? 'w-16' : 'w-64'
      )}
      role="navigation"
      aria-label="主导航"
    >
      {/* Logo 和折叠按钮 */}
      <div className={cn(
        'flex items-center p-4 border-b border-border',
        isCollapsed ? 'justify-center' : 'justify-between'
      )}>
        {!isCollapsed && (
          <h1 className="text-xl font-bold text-foreground">紫金平台</h1>
        )}
        <button
          onClick={toggleCollapsed}
          className="p-2 rounded-lg hover:bg-muted transition-colors"
          aria-label={isCollapsed ? '展开侧边栏' : '折叠侧边栏'}
        >
          {isCollapsed ? (
            <MenuIcon className="w-5 h-5" />
          ) : (
            <ChevronLeftIcon className="w-5 h-5" />
          )}
        </button>
      </div>

      <nav className="flex-1 p-2 space-y-1 text-sm">
        {menuGroups
          .filter((group) => {
            // 如果是管理员专用菜单且用户不是管理员，则过滤掉
            if (group.adminOnly && !isAdmin) {
              return false;
            }
            // 过滤掉所有菜单项都被隐藏的组
            const visibleItems = group.items.filter(item => hasPermission(item));
            return visibleItems.length > 0;
          })
          .map((group) => {
          const isExpanded = expandedMenus[group.id] || false;
          const visibleItems = group.items.filter(item => hasPermission(item));
          const hasActiveItem = visibleItems.some(item => isActive(item.href));
          const activeItem = getFirstActiveItem(visibleItems);

          // 折叠状态 - 只显示图标和活跃指示
          if (isCollapsed) {
            return (
              <div key={group.id} className="relative group">
                <Link
                  href={activeItem?.href || visibleItems[0]?.href || '#'}
                  className={cn(
                    'flex items-center justify-center p-3 rounded-lg transition-colors',
                    hasActiveItem
                      ? 'bg-primary/20 text-primary'
                      : 'hover:bg-muted text-foreground'
                  )}
                  title={group.label}
                >
                  <span className="w-5 h-5 flex items-center justify-center text-xs font-bold">
                    {group.label.charAt(0)}
                  </span>
                </Link>
                {/* Tooltip */}
                <div className="absolute left-full ml-2 top-1/2 -translate-y-1/2 z-50 hidden group-hover:block">
                  <div className="bg-popover border border-border rounded-lg shadow-lg p-2 min-w-[160px]">
                    <p className="font-semibold text-sm mb-2">{group.label}</p>
                    <div className="space-y-1">
                      {visibleItems.map((item) => (
                        <Link
                          key={item.href}
                          href={item.href}
                          className={cn(
                            'block px-2 py-1 rounded text-sm',
                            isActive(item.href)
                              ? 'bg-primary/20 text-primary'
                              : 'hover:bg-muted'
                          )}
                        >
                          {item.label}
                          {item.badge && (
                            <span className={cn(
                              'ml-1 px-1.5 py-0.5 text-xs rounded',
                              item.badge === 'new' ? 'bg-green-500/20 text-green-600' : 'bg-blue-500/20 text-blue-600'
                            )}>
                              {item.badge === 'new' ? 'NEW' : 'BETA'}
                            </span>
                          )}
                        </Link>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            );
          }

          // 展开状态
          return (
            <div key={group.id} className="space-y-1">
              {/* 一级菜单标题（可点击展开/收起） */}
              <button
                onClick={() => toggleMenu(group.id)}
                className={cn(
                  'w-full flex items-center justify-between p-2 rounded-lg transition-colors',
                  hasActiveItem
                    ? 'bg-primary/20 text-primary border-l-2 border-primary'
                    : 'hover:bg-muted text-foreground'
                )}
                aria-expanded={isExpanded}
                aria-controls={`menu-${group.id}`}
              >
                <span className="font-semibold text-sm">{group.label}</span>
                {isExpanded ? (
                  <ChevronDownIcon className="w-4 h-4" />
                ) : (
                  <ChevronRightIcon className="w-4 h-4" />
                )}
              </button>

              {/* 二级菜单项（展开时显示） */}
              {isExpanded && (
                <div id={`menu-${group.id}`} className="ml-2 space-y-1" role="menu">
                  {visibleItems.map((item) => {
                    const active = isActive(item.href);
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        className={cn(
                          'flex items-center justify-between p-2 rounded-lg transition-colors text-sm',
                          active
                            ? 'bg-primary/20 text-primary font-medium border-l-2 border-primary'
                            : 'hover:bg-muted text-foreground'
                        )}
                        role="menuitem"
                        aria-current={active ? 'page' : undefined}
                      >
                        <span>{item.label}</span>
                        {item.badge && (
                          <span className={cn(
                            'ml-2 px-1.5 py-0.5 text-xs rounded font-medium',
                            item.badge === 'new' ? 'bg-green-500/20 text-green-600 dark:text-green-400' : 'bg-blue-500/20 text-blue-600 dark:text-blue-400'
                          )}>
                            {item.badge === 'new' ? 'NEW' : 'BETA'}
                          </span>
                        )}
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </nav>

      {/* 底部状态 */}
      {!isCollapsed && (
        <div className="p-4 border-t border-border text-xs text-muted-foreground">
          <p>⌘K 快速搜索</p>
        </div>
      )}
    </aside>
  );
};
