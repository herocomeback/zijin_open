'use client'

import * as React from 'react'
import { cn } from '@/lib/utils'
import {
  Activity,
  AlertCircle,
  CheckCircle2,
  Clock,
  ExternalLink,
  RefreshCw,
  Server,
  TrendingUp,
  Wifi,
  WifiOff,
  XCircle,
} from 'lucide-react'
import { Card, CardContent, CardHeader, CardTitle } from './card'
import { Badge } from './badge'
import { Button } from './Button'

export type AgentHealthStatus = 'healthy' | 'degraded' | 'unhealthy' | 'unknown'

export interface AgentHealthData {
  status: AgentHealthStatus
  lastHeartbeat?: string
  heartbeatIntervalSeconds?: number
  timeoutThresholdSeconds?: number
  consecutiveSuccesses?: number
  consecutiveFailures?: number
  registeredAt?: string
  entryPoint?: string
  isExternal?: boolean
}

export interface AgentCallStats {
  totalCalls: number
  successCount: number
  failureCount: number
  successRate: number
  avgLatencyMs: number
  hourlyDistribution?: number[]
  recentErrors?: Array<{
    timestamp: string
    message: string
    count: number
  }>
}

// 获取状态颜色和图标
function getStatusConfig(status: AgentHealthStatus) {
  switch (status) {
    case 'healthy':
      return {
        color: 'text-green-600 dark:text-green-400',
        bgColor: 'bg-green-50 dark:bg-green-950/30',
        borderColor: 'border-green-200 dark:border-green-800',
        icon: <CheckCircle2 className="h-5 w-5" />,
        label: '健康',
        emoji: '💚',
      }
    case 'degraded':
      return {
        color: 'text-yellow-600 dark:text-yellow-400',
        bgColor: 'bg-yellow-50 dark:bg-yellow-950/30',
        borderColor: 'border-yellow-200 dark:border-yellow-800',
        icon: <AlertCircle className="h-5 w-5" />,
        label: '性能下降',
        emoji: '💛',
      }
    case 'unhealthy':
      return {
        color: 'text-red-600 dark:text-red-400',
        bgColor: 'bg-red-50 dark:bg-red-950/30',
        borderColor: 'border-red-200 dark:border-red-800',
        icon: <XCircle className="h-5 w-5" />,
        label: '不健康',
        emoji: '❤️‍🩹',
      }
    default:
      return {
        color: 'text-gray-500 dark:text-gray-400',
        bgColor: 'bg-gray-50 dark:bg-gray-950/30',
        borderColor: 'border-gray-200 dark:border-gray-800',
        icon: <Wifi className="h-5 w-5" />,
        label: '未知',
        emoji: '❔',
      }
  }
}

// 格式化相对时间
function formatRelativeTime(timestamp: string | undefined): string {
  if (!timestamp) return '未知'
  const now = new Date()
  const time = new Date(timestamp)
  const diffMs = now.getTime() - time.getTime()
  const diffSec = Math.floor(diffMs / 1000)

  if (diffSec < 60) return `${diffSec} 秒前`
  const diffMin = Math.floor(diffSec / 60)
  if (diffMin < 60) return `${diffMin} 分钟前`
  const diffHour = Math.floor(diffMin / 60)
  if (diffHour < 24) return `${diffHour} 小时前`
  const diffDay = Math.floor(diffHour / 24)
  return `${diffDay} 天前`
}

// 健康状态徽章
export function AgentHealthBadge({
  status,
  showLabel = true,
  size = 'default',
}: {
  status: AgentHealthStatus
  showLabel?: boolean
  size?: 'sm' | 'default'
}) {
  const config = getStatusConfig(status)

  return (
    <Badge
      variant="outline"
      className={cn(
        config.bgColor,
        config.borderColor,
        config.color,
        size === 'sm' && 'text-xs px-1.5 py-0'
      )}
    >
      <span className="mr-1">{config.emoji}</span>
      {showLabel && config.label}
    </Badge>
  )
}

// 简化的调用统计图表（使用 ASCII 字符）
function MiniChart({ data, height = 20 }: { data: number[]; height?: number }) {
  if (!data || data.length === 0) return null

  const max = Math.max(...data, 1)
  const barChars = ['▁', '▂', '▃', '▄', '▅', '▆', '▇', '█']

  return (
    <div className="font-mono text-sm text-primary">
      {data.map((value, index) => {
        const normalizedIndex = Math.min(
          Math.floor((value / max) * (barChars.length - 1)),
          barChars.length - 1
        )
        return <span key={index}>{barChars[normalizedIndex]}</span>
      })}
    </div>
  )
}

// Agent 健康面板
export function AgentHealthPanel({
  agentId,
  agentName,
  health,
  stats,
  onRefresh,
  isRefreshing,
  className,
}: {
  agentId: string
  agentName?: string
  health: AgentHealthData
  stats?: AgentCallStats
  onRefresh?: () => void
  isRefreshing?: boolean
  className?: string
}) {
  const statusConfig = getStatusConfig(health.status)

  return (
    <Card className={cn('', className)}>
      <CardHeader className="flex flex-row items-center justify-between space-y-0 pb-2">
        <CardTitle className="text-base font-medium">
          {health.isExternal ? '外置 Agent 状态监控' : 'Agent 状态'}
        </CardTitle>
        {onRefresh && (
          <Button variant="ghost" size="sm" onClick={onRefresh} disabled={isRefreshing}>
            <RefreshCw className={cn('h-4 w-4', isRefreshing && 'animate-spin')} />
          </Button>
        )}
      </CardHeader>
      <CardContent className="space-y-4">
        {/* 基本信息 */}
        <div className="space-y-2 text-sm">
          <div className="flex items-center gap-2">
            <Server className="h-4 w-4 text-muted-foreground" />
            <span className="text-muted-foreground">来源:</span>
            <Badge variant="outline">{health.isExternal ? '外置注册' : '内置'}</Badge>
          </div>
          {health.entryPoint && (
            <div className="flex items-center gap-2">
              <ExternalLink className="h-4 w-4 text-muted-foreground" />
              <span className="text-muted-foreground">入口点:</span>
              <code className="text-xs bg-muted px-1.5 py-0.5 rounded truncate max-w-[200px]">
                {health.entryPoint}
              </code>
            </div>
          )}
          {health.registeredAt && (
            <div className="flex items-center gap-2">
              <Clock className="h-4 w-4 text-muted-foreground" />
              <span className="text-muted-foreground">注册时间:</span>
              <span>{new Date(health.registeredAt).toLocaleString('zh-CN')}</span>
            </div>
          )}
        </div>

        {/* 健康状态 */}
        <div
          className={cn(
            'p-3 rounded-lg border',
            statusConfig.bgColor,
            statusConfig.borderColor
          )}
        >
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span className={statusConfig.color}>{statusConfig.icon}</span>
              <span className="font-medium">状态: {statusConfig.emoji} {statusConfig.label}</span>
            </div>
            {health.lastHeartbeat && (
              <span className="text-sm text-muted-foreground">
                最近心跳: {formatRelativeTime(health.lastHeartbeat)}
              </span>
            )}
          </div>
          {health.heartbeatIntervalSeconds && (
            <div className="mt-2 text-sm text-muted-foreground flex items-center gap-4">
              <span>心跳间隔: {health.heartbeatIntervalSeconds}s</span>
              {health.timeoutThresholdSeconds && (
                <span>超时阈值: {health.timeoutThresholdSeconds}s</span>
              )}
              {health.consecutiveSuccesses !== undefined && (
                <span>连续成功: {health.consecutiveSuccesses} 次</span>
              )}
            </div>
          )}
        </div>

        {/* 调用统计 */}
        {stats && (
          <div className="space-y-3">
            <h4 className="text-sm font-medium flex items-center gap-2">
              <TrendingUp className="h-4 w-4" />
              调用统计（最近 24 小时）
            </h4>

            <div className="grid grid-cols-2 gap-3">
              <div className="bg-muted/50 p-3 rounded-lg">
                <p className="text-xs text-muted-foreground">总调用</p>
                <p className="text-2xl font-semibold">{stats.totalCalls.toLocaleString()}</p>
              </div>
              <div className="bg-muted/50 p-3 rounded-lg">
                <p className="text-xs text-muted-foreground">成功率</p>
                <p className="text-2xl font-semibold text-green-600">
                  {(stats.successRate * 100).toFixed(1)}%
                </p>
              </div>
              <div className="bg-muted/50 p-3 rounded-lg">
                <p className="text-xs text-muted-foreground">平均延迟</p>
                <p className="text-2xl font-semibold">{stats.avgLatencyMs.toFixed(0)}ms</p>
              </div>
              <div className="bg-muted/50 p-3 rounded-lg">
                <p className="text-xs text-muted-foreground">失败次数</p>
                <p className={cn(
                  'text-2xl font-semibold',
                  stats.failureCount > 0 ? 'text-red-600 dark:text-red-400' : 'text-muted-foreground'
                )}>
                  {stats.failureCount}
                </p>
              </div>
            </div>

            {/* 调用趋势图 */}
            {stats.hourlyDistribution && stats.hourlyDistribution.length > 0 && (
              <div className="space-y-1">
                <p className="text-xs text-muted-foreground">调用趋势:</p>
                <MiniChart data={stats.hourlyDistribution} />
                <div className="flex justify-between text-xs text-muted-foreground">
                  <span>00:00</span>
                  <span>12:00</span>
                  <span>24:00</span>
                </div>
              </div>
            )}

            {/* 最近错误 */}
            {stats.recentErrors && stats.recentErrors.length > 0 && (
              <div className="space-y-2">
                <p className="text-xs text-muted-foreground font-medium">最近错误:</p>
                <div className="space-y-1">
                  {stats.recentErrors.slice(0, 3).map((error, index) => (
                    <div
                      key={index}
                      className="flex items-center justify-between text-sm bg-red-50 dark:bg-red-950/30 border border-red-100 dark:border-red-800 rounded px-2 py-1"
                    >
                      <span className="text-xs text-muted-foreground">
                        {new Date(error.timestamp).toLocaleString('zh-CN')}
                      </span>
                      <span className="text-xs text-red-600 dark:text-red-400 truncate max-w-[200px]">
                        {error.message}
                      </span>
                      <Badge variant="outline" className="text-xs text-red-600 dark:text-red-400">
                        {error.count}次
                      </Badge>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

// 简化版健康指示器（用于列表）
export function AgentHealthIndicator({
  status,
  lastHeartbeat,
}: {
  status: AgentHealthStatus
  lastHeartbeat?: string
}) {
  const config = getStatusConfig(status)

  return (
    <div className="flex items-center gap-2">
      <span className={config.color}>{config.emoji}</span>
      <span className="text-xs text-muted-foreground">
        {lastHeartbeat ? formatRelativeTime(lastHeartbeat) : config.label}
      </span>
    </div>
  )
}
