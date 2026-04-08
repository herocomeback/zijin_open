'use client'

import * as React from 'react'
import Link from 'next/link'
import { usePathname } from 'next/navigation'
import { cn } from '@/lib/utils'
import { useBreadcrumbData } from './BreadcrumbContext'
import { ChevronRight, Home } from 'lucide-react'

export interface BreadcrumbItem {
  label: string
  href?: string
}

// 路由配置：定义每个路由对应的面包屑
const routeConfig: Record<string, BreadcrumbItem[]> = {
  '/dashboard': [{ label: '仪表盘' }],

  // Agents
  '/agents': [{ label: 'Agent 管理' }],
  '/agents/new': [
    { label: 'Agent 管理', href: '/agents' },
    { label: '新建 Agent' },
  ],
  '/agents/[id]': [
    { label: 'Agent 管理', href: '/agents' },
    { label: '{name}' },
  ],
  '/agents/editor/[id]': [
    { label: 'Agent 管理', href: '/agents' },
    { label: '{name}', href: '/agents/{id}' },
    { label: '编辑' },
  ],
  '/agents/factory': [
    { label: 'Agent 管理', href: '/agents' },
    { label: 'Agent 工厂（Legacy）' },
  ],
  '/agents/getting-started': [
    { label: 'Agent 管理', href: '/agents' },
    { label: '创建引导' },
  ],
  '/agents/manifest-generator': [
    { label: 'Agent 管理', href: '/agents' },
    { label: 'Manifest 生成器' },
  ],

  // Plans
  '/plans': [{ label: '计划管理' }],
  '/plans/new': [
    { label: '计划管理', href: '/plans' },
    { label: '新建计划' },
  ],
  '/plans/[id]': [
    { label: '计划管理', href: '/plans' },
    { label: '{name}' },
  ],
  '/plans/editor/[id]': [
    { label: '计划管理', href: '/plans' },
    { label: '{name}' },
    { label: '编辑' },
  ],

  // Sites
  '/sites': [{ label: '站点管理' }],
  '/sites/new': [
    { label: '站点管理', href: '/sites' },
    { label: '新建站点' },
  ],
  '/sites/[id]': [
    { label: '站点管理', href: '/sites' },
    { label: '{name}' },
  ],

  // Runs
  '/runs': [{ label: '运行台' }],
  '/runs/[id]': [
    { label: '运行台', href: '/runs' },
    { label: '运行详情' },
  ],

  // Scheduler
  '/scheduler': [{ label: '调度中心' }],

  // Approvals
  '/approvals': [{ label: '审批中心' }],
  '/approvals/[id]': [
    { label: '审批中心', href: '/approvals' },
    { label: '审批详情' },
  ],

  // Insights
  '/insights': [{ label: '智慧书阁' }],

  // Assets
  '/assets': [{ label: '资产库' }],

  // Knowledge
  '/knowledge': [{ label: '知识库' }],
  '/knowledge/[id]': [
    { label: '知识库', href: '/knowledge' },
    { label: '{name}' },
  ],

  // Compliance
  '/compliance': [{ label: '合规中心' }],

  // Site Groups
  '/site-groups': [{ label: '站点分组' }],
  '/site-groups/[id]': [
    { label: '站点分组', href: '/site-groups' },
    { label: '{name}' },
  ],

  // Gateway
  '/gateway': [{ label: 'LLM 网关' }],
  '/gateway/credentials': [
    { label: 'LLM 网关', href: '/gateway' },
    { label: '凭证管理' },
  ],
  '/gateway/models': [
    { label: 'LLM 网关', href: '/gateway' },
    { label: '模型配置' },
  ],
  '/gateway/logs': [
    { label: 'LLM 网关', href: '/gateway' },
    { label: '请求日志' },
  ],
  '/gateway/playground': [
    { label: 'LLM 网关', href: '/gateway' },
    { label: 'Playground' },
  ],
}

// 将路径转换为模式（将 UUID 等动态参数替换为 [id]）
function pathToPattern(path: string): string {
  // UUID 正则
  const uuidRegex = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi
  // 替换 UUID 为 [id]
  let pattern = path.replace(uuidRegex, '[id]')
  // 替换其他数字 ID
  pattern = pattern.replace(/\/\d+(?=\/|$)/g, '/[id]')
  return pattern
}

// 从路径中提取 ID
function extractIds(path: string): string[] {
  const uuidRegex = /[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/gi
  return path.match(uuidRegex) || []
}

export interface BreadcrumbProps {
  className?: string
  // 可选：动态数据，用于替换 {name} 等占位符
  dynamicData?: Record<string, string>
  // 可选：自定义面包屑项
  items?: BreadcrumbItem[]
}

export function Breadcrumb({ className, dynamicData, items: customItems }: BreadcrumbProps) {
  const pathname = usePathname()
  const { data: contextData } = useBreadcrumbData()
  const effectiveDynamicData = dynamicData ?? contextData ?? undefined

  // 获取面包屑项
  const items = React.useMemo(() => {
    if (customItems) return customItems

    const pattern = pathToPattern(pathname)
    const configItems = routeConfig[pattern]

    if (!configItems) {
      // 如果没有配置，尝试使用路径生成
      const segments = pathname.split('/').filter(Boolean)
      return segments.map((segment, index) => ({
        label: segment,
        href: index < segments.length - 1 ? '/' + segments.slice(0, index + 1).join('/') : undefined,
      }))
    }

    // 替换动态参数
    const ids = extractIds(pathname)
    let idIndex = 0

    return configItems.map(item => {
      let label = item.label
      let href = item.href

      // 替换 {name} 占位符
      if (label.includes('{name}') && effectiveDynamicData?.name) {
        label = label.replace('{name}', effectiveDynamicData.name)
      }

      // 替换 {id} 占位符
      if (href?.includes('{id}') && ids[idIndex]) {
        href = href.replace('{id}', ids[idIndex])
        idIndex++
      }

      return { label, href }
    })
  }, [pathname, customItems, effectiveDynamicData?.name])

  if (items.length === 0) return null

  return (
    <nav
      aria-label="面包屑导航"
      className={cn('flex items-center gap-1 text-sm text-muted-foreground mb-4', className)}
    >
      {/* 首页图标 */}
      <Link
        href="/dashboard"
        className="hover:text-foreground transition-colors p-1 rounded hover:bg-accent"
        aria-label="首页"
      >
        <Home className="h-4 w-4" />
      </Link>

      {/* 面包屑项 */}
      {items.map((item, index) => (
        <React.Fragment key={index}>
          <ChevronRight className="h-4 w-4 flex-shrink-0" />
          {item.href ? (
            <Link href={item.href} className="hover:text-foreground transition-colors hover:underline">
              {item.label}
            </Link>
          ) : (
            <span className="text-foreground font-medium">{item.label}</span>
          )}
        </React.Fragment>
      ))}
    </nav>
  )
}

// 简化版：用于页面标题区域
export function PageHeader({
  title,
  description,
  breadcrumbData,
  actions,
  className,
}: {
  title: string
  description?: string
  breadcrumbData?: Record<string, string>
  actions?: React.ReactNode
  className?: string
}) {
  return (
    <div className={cn('space-y-2', className)}>
      <Breadcrumb dynamicData={breadcrumbData} />
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
          {description && <p className="text-muted-foreground">{description}</p>}
        </div>
        {actions && <div className="flex items-center gap-2">{actions}</div>}
      </div>
    </div>
  )
}
