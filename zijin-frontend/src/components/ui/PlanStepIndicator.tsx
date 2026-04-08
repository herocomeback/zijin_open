'use client'

import * as React from 'react'
import { cn } from '@/lib/utils'
import {
  Circle,
  CheckCircle2,
  AlertCircle,
  Edit,
  ArrowRight,
  Users,
  Bot,
  Layers,
} from 'lucide-react'

export type PlanStepStatus = 'pending' | 'editing' | 'configured' | 'error'

export interface PlanStep {
  id: string
  name?: string
  agent?: string
  type?: 'agent' | 'approval' | 'parallel'
  status: PlanStepStatus
  errorMessage?: string
}

interface PlanStepIndicatorProps {
  steps: PlanStep[]
  currentStepId: string | null
  onSelectStep: (stepId: string) => void
  className?: string
  compact?: boolean
}

function getStepIcon(step: PlanStep, isCurrent: boolean) {
  // 根据状态和类型选择图标
  if (step.status === 'error') {
    return <AlertCircle className="h-4 w-4" />
  }
  if (step.status === 'configured' && !isCurrent) {
    return <CheckCircle2 className="h-4 w-4" />
  }
  if (isCurrent) {
    return <Edit className="h-4 w-4" />
  }

  // 根据类型选择图标
  if (step.type === 'approval') {
    return <Users className="h-4 w-4" />
  }
  if (step.type === 'parallel') {
    return <Layers className="h-4 w-4" />
  }
  return <Bot className="h-4 w-4" />
}

function getStepLabel(step: PlanStep, index: number): string {
  if (step.name) return step.name
  if (step.type === 'approval') return '人工审核'
  if (step.type === 'parallel') return '并行执行'
  if (step.agent) {
    // 从 agent 引用中提取简短名称
    const parts = step.agent.split('_')
    return parts.length > 1 ? parts.slice(1).join('_').split(':')[0] : step.agent.split(':')[0]
  }
  return `步骤 ${index + 1}`
}

export function PlanStepIndicator({
  steps,
  currentStepId,
  onSelectStep,
  className,
  compact = false,
}: PlanStepIndicatorProps) {
  if (steps.length === 0) {
    return (
      <div className={cn('flex items-center justify-center p-4 text-muted-foreground', className)}>
        <p className="text-sm">暂无步骤，从左侧面板拖拽 Agent 开始编排</p>
      </div>
    )
  }

  return (
    <div
      className={cn(
        'flex items-center gap-1 p-3 bg-muted/30 rounded-lg overflow-x-auto',
        className
      )}
    >
      {steps.map((step, index) => {
        const isCurrent = step.id === currentStepId
        const icon = getStepIcon(step, isCurrent)
        const label = getStepLabel(step, index)

        return (
          <React.Fragment key={step.id}>
            <button
              type="button"
              onClick={() => onSelectStep(step.id)}
              className={cn(
                'flex items-center gap-2 px-3 py-2 rounded-lg transition-all',
                'focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-1',
                'hover:bg-accent/50',
                isCurrent && 'bg-primary text-primary-foreground hover:bg-primary/90',
                step.status === 'configured' && !isCurrent && 'bg-primary/10 text-primary',
                step.status === 'pending' && !isCurrent && 'bg-background text-muted-foreground',
                step.status === 'error' && !isCurrent && 'bg-destructive/10 text-destructive'
              )}
              title={step.errorMessage || undefined}
            >
              <span className="flex-shrink-0">{icon}</span>
              {!compact && (
                <span className="text-sm font-medium whitespace-nowrap max-w-[120px] truncate">
                  {index + 1}. {label}
                </span>
              )}
            </button>
            {index < steps.length - 1 && (
              <ArrowRight className="h-4 w-4 text-muted-foreground flex-shrink-0" />
            )}
          </React.Fragment>
        )
      })}
    </div>
  )
}

// 步骤状态面板（显示在编辑器底部或侧边）
export function PlanStepStatusPanel({
  steps,
  currentStepId,
  onSelectStep,
  className,
}: {
  steps: PlanStep[]
  currentStepId: string | null
  onSelectStep: (stepId: string) => void
  className?: string
}) {
  const configuredCount = steps.filter(s => s.status === 'configured').length
  const errorCount = steps.filter(s => s.status === 'error').length
  const pendingCount = steps.filter(s => s.status === 'pending').length

  return (
    <div className={cn('bg-card border rounded-lg p-4 space-y-4', className)}>
      {/* 统计信息 */}
      <div className="flex items-center justify-between text-sm">
        <span className="font-medium">步骤状态</span>
        <div className="flex items-center gap-3 text-xs">
          <span className="flex items-center gap-1 text-green-600">
            <CheckCircle2 className="h-3 w-3" />
            {configuredCount} 已配置
          </span>
          {errorCount > 0 && (
            <span className="flex items-center gap-1 text-destructive">
              <AlertCircle className="h-3 w-3" />
              {errorCount} 有错误
            </span>
          )}
          <span className="flex items-center gap-1 text-muted-foreground">
            <Circle className="h-3 w-3" />
            {pendingCount} 待配置
          </span>
        </div>
      </div>

      {/* 步骤列表 */}
      <div className="space-y-1">
        {steps.map((step, index) => {
          const isCurrent = step.id === currentStepId
          const icon = getStepIcon(step, isCurrent)
          const label = getStepLabel(step, index)

          return (
            <button
              key={step.id}
              type="button"
              onClick={() => onSelectStep(step.id)}
              className={cn(
                'w-full flex items-center gap-3 px-3 py-2 rounded-md transition-colors text-left',
                'hover:bg-accent/50',
                isCurrent && 'bg-primary/10 border border-primary/20'
              )}
            >
              <span
                className={cn(
                  'flex-shrink-0',
                  step.status === 'configured' && 'text-green-600',
                  step.status === 'error' && 'text-destructive',
                  step.status === 'pending' && 'text-muted-foreground',
                  isCurrent && 'text-primary'
                )}
              >
                {icon}
              </span>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium truncate">
                  {index + 1}. {label}
                </p>
                {step.agent && (
                  <p className="text-xs text-muted-foreground truncate font-mono">{step.agent}</p>
                )}
              </div>
              {step.errorMessage && (
                <span className="text-xs text-destructive truncate max-w-[150px]">
                  {step.errorMessage}
                </span>
              )}
            </button>
          )
        })}
      </div>
    </div>
  )
}

// 辅助函数：从 Plan 数据构建步骤列表
export function buildPlanStepsFromDefinition(
  steps: Array<{
    id?: string
    agent?: string
    type?: string
    parallel?: unknown[]
  }>,
  selectedStepId: string | null,
  nodeErrors: Record<string, string[]>
): PlanStep[] {
  return steps.map((step, index) => {
    const id = step.id || `step_${index + 1}`
    const hasError = nodeErrors[id] && nodeErrors[id].length > 0
    const isParallel = 'parallel' in step

    let status: PlanStepStatus = 'pending'
    if (hasError) {
      status = 'error'
    } else if (id === selectedStepId) {
      status = 'editing'
    } else if (step.agent || isParallel || step.type === 'approval') {
      status = 'configured'
    }

    return {
      id,
      name: undefined,
      agent: step.agent,
      type: isParallel ? 'parallel' : step.type === 'approval' ? 'approval' : 'agent',
      status,
      errorMessage: hasError ? nodeErrors[id].join('; ') : undefined,
    }
  })
}
