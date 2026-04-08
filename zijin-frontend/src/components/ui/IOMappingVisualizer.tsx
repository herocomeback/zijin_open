'use client'

import * as React from 'react'
import { cn } from '@/lib/utils'
import {
  ArrowRight,
  Bot,
  Edit,
  GitBranch,
  Layers,
  Sparkles,
  Users,
  Zap,
} from 'lucide-react'
import { Badge } from './badge'
import { Button } from './Button'
import { Card, CardContent, CardHeader, CardTitle } from './card'

// IO 映射条目
export interface IOMapping {
  field: string
  source: string
  sourceLabel?: string
  auto: boolean
  editable?: boolean
}

// 生成分析结果
export interface GenerateAnalysis {
  detectedCapabilities: string[]
  selectedAgents: Array<{
    agent: string
    name?: string
    reason?: string
  }>
  parallelizationOpportunities: string[]
  ioMappings: Record<string, IOMapping[]>
}

// IO 映射可视化器
export function IOMappingVisualizer({
  mappings,
  stepId,
  onEdit,
  className,
}: {
  mappings: IOMapping[]
  stepId: string
  onEdit?: (field: string) => void
  className?: string
}) {
  if (!mappings || mappings.length === 0) {
    return (
      <div className={cn('text-sm text-muted-foreground p-3 text-center', className)}>
        暂无 IO 映射
      </div>
    )
  }

  return (
    <div className={cn('space-y-2', className)}>
      {mappings.map(mapping => (
        <div
          key={mapping.field}
          className="flex items-center gap-2 p-2 bg-muted/30 rounded-lg text-sm"
        >
          <span className="font-mono font-medium min-w-[100px]">{mapping.field}</span>
          <ArrowRight className="h-4 w-4 text-muted-foreground flex-shrink-0" />
          <code className="flex-1 text-xs bg-muted px-2 py-1 rounded truncate">
            {mapping.source}
          </code>
          <Badge
            variant={mapping.auto ? 'secondary' : 'outline'}
            className="text-xs flex-shrink-0"
          >
            {mapping.auto ? '🤖 自动推导' : '✏️ 手动配置'}
          </Badge>
          {mapping.editable && onEdit && (
            <Button
              variant="ghost"
              size="sm"
              className="h-6 w-6 p-0"
              onClick={() => onEdit(mapping.field)}
            >
              <Edit className="h-3 w-3" />
            </Button>
          )}
        </div>
      ))}
    </div>
  )
}

// 生成结果展示面板
export function GenerateResultPanel({
  analysis,
  planName,
  stepsCount,
  onRegenerate,
  onEdit,
  onConfirm,
  isLoading,
  className,
}: {
  analysis: GenerateAnalysis
  planName?: string
  stepsCount: number
  onRegenerate?: () => void
  onEdit?: () => void
  onConfirm?: () => void
  isLoading?: boolean
  className?: string
}) {
  return (
    <Card className={cn('', className)}>
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Sparkles className="h-5 w-5 text-primary" />
          盘古已为您生成计划
        </CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {/* 分析摘要 */}
        <div className="space-y-3">
          <h4 className="text-sm font-medium flex items-center gap-2">
            <GitBranch className="h-4 w-4" />
            分析结果
          </h4>

          {/* 识别的能力 */}
          {analysis.detectedCapabilities.length > 0 && (
            <div className="flex items-start gap-2">
              <span className="text-sm text-muted-foreground whitespace-nowrap">识别到的能力需求:</span>
              <div className="flex flex-wrap gap-1">
                {analysis.detectedCapabilities.map(cap => (
                  <Badge key={cap} variant="outline" className="text-xs">
                    {cap}
                  </Badge>
                ))}
              </div>
            </div>
          )}

          {/* 选中的 Agent */}
          {analysis.selectedAgents.length > 0 && (
            <div className="flex items-start gap-2">
              <span className="text-sm text-muted-foreground whitespace-nowrap">选中的 Agent:</span>
              <div className="flex flex-wrap gap-1">
                {analysis.selectedAgents.map(agent => (
                  <Badge key={agent.agent} className="text-xs bg-primary/10 text-primary">
                    <Bot className="h-3 w-3 mr-1" />
                    {agent.name || agent.agent}
                  </Badge>
                ))}
              </div>
            </div>
          )}

          {/* 并行优化 */}
          {analysis.parallelizationOpportunities.length > 0 && (
            <div className="flex items-start gap-2">
              <span className="text-sm text-muted-foreground whitespace-nowrap">并行优化:</span>
              <div className="text-sm text-green-600">
                <Zap className="h-4 w-4 inline mr-1" />
                {analysis.parallelizationOpportunities.join('; ')}
              </div>
            </div>
          )}
        </div>

        {/* IO 映射预览 */}
        {Object.keys(analysis.ioMappings).length > 0 && (
          <div className="space-y-3">
            <h4 className="text-sm font-medium flex items-center gap-2">
              <Layers className="h-4 w-4" />
              IO 数据流（点击查看详情）
            </h4>
            <div className="border rounded-lg divide-y">
              {Object.entries(analysis.ioMappings).slice(0, 3).map(([stepId, mappings]) => (
                <div key={stepId} className="p-3">
                  <p className="text-sm font-medium mb-2">{stepId}</p>
                  <IOMappingVisualizer mappings={mappings} stepId={stepId} />
                </div>
              ))}
              {Object.keys(analysis.ioMappings).length > 3 && (
                <div className="p-2 text-center text-sm text-muted-foreground">
                  还有 {Object.keys(analysis.ioMappings).length - 3} 个步骤...
                </div>
              )}
            </div>
          </div>
        )}

        {/* 统计信息 */}
        <div className="bg-muted/30 p-3 rounded-lg text-sm text-muted-foreground">
          <p>
            📊 已生成包含 <strong className="text-foreground">{stepsCount}</strong> 个步骤的计划
            {planName && <span>：{planName}</span>}
          </p>
        </div>

        {/* 操作按钮 */}
        <div className="flex items-center gap-2 pt-2">
          {onRegenerate && (
            <Button variant="outline" onClick={onRegenerate} disabled={isLoading}>
              重新生成
            </Button>
          )}
          {onEdit && (
            <Button variant="outline" onClick={onEdit} disabled={isLoading}>
              编辑调整
            </Button>
          )}
          {onConfirm && (
            <Button onClick={onConfirm} disabled={isLoading}>
              确认使用
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  )
}

// AI 生成引导面板（首次进入 Plan 编辑器时显示）
export function AIGenerateGuide({
  onSkip,
  onGenerate,
  className,
}: {
  onSkip: () => void
  onGenerate: (prompt: string, mode: 'template' | 'intelligent') => void
  className?: string
}) {
  const [prompt, setPrompt] = React.useState('')
  const [mode, setMode] = React.useState<'template' | 'intelligent'>('intelligent')

  const handleGenerate = () => {
    if (prompt.trim()) {
      onGenerate(prompt.trim(), mode)
    }
  }

  return (
    <div className={cn('flex flex-col items-center justify-center min-h-[400px] p-8', className)}>
      <Card className="w-full max-w-2xl">
        <CardHeader className="text-center">
          <CardTitle className="flex items-center justify-center gap-2 text-xl">
            <Sparkles className="h-6 w-6 text-primary" />
            用 AI 快速开始
          </CardTitle>
          <p className="text-sm text-muted-foreground mt-2">
            描述你想要的内容流程，盘古会自动为你编排
          </p>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* 提示词输入 */}
          <textarea
            value={prompt}
            onChange={e => setPrompt(e.target.value)}
            placeholder="为医药站点生成一篇高血压科普文章，需要中英双语版本和配图"
            className="w-full min-h-[100px] p-3 border border-input bg-background text-foreground rounded-lg text-sm resize-none placeholder:text-muted-foreground focus:outline-none focus:ring-2 focus:ring-ring"
          />

          {/* 模式选择 */}
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setMode('template')}
              className={cn(
                'flex-1 p-3 rounded-lg border border-border bg-card text-foreground text-sm text-left transition-colors',
                mode === 'template'
                  ? 'border-primary bg-primary/5'
                  : 'hover:bg-accent/50'
              )}
            >
              <div className="font-medium">📋 模板模式</div>
              <div className="text-xs text-muted-foreground mt-1">快速但固定</div>
            </button>
            <button
              type="button"
              onClick={() => setMode('intelligent')}
              className={cn(
                'flex-1 p-3 rounded-lg border border-border bg-card text-foreground text-sm text-left transition-colors',
                mode === 'intelligent'
                  ? 'border-primary bg-primary/5'
                  : 'hover:bg-accent/50'
              )}
            >
              <div className="font-medium">✨ 智能编排</div>
              <div className="text-xs text-muted-foreground mt-1">AI 自动规划</div>
            </button>
          </div>

          {/* 智能编排说明 */}
          {mode === 'intelligent' && (
            <div className="bg-muted/50 p-3 rounded-lg text-sm text-muted-foreground">
              <p className="font-medium text-foreground mb-1">智能编排将自动：</p>
              <ul className="list-disc list-inside space-y-0.5 text-xs">
                <li>根据需求描述匹配最适合的 Agent</li>
                <li>判断哪些 Agent 可以并行执行</li>
                <li>自动生成 inputs/outputs IO 映射</li>
              </ul>
            </div>
          )}

          {/* 操作按钮 */}
          <div className="flex items-center justify-between pt-2">
            <Button variant="ghost" onClick={onSkip}>
              跳过，从空白开始
            </Button>
            <Button onClick={handleGenerate} disabled={!prompt.trim()}>
              生成计划
            </Button>
          </div>
        </CardContent>
      </Card>
    </div>
  )
}

// 数据流简图（用于概览）
export function DataFlowOverview({
  steps,
  className,
}: {
  steps: Array<{
    id: string
    name?: string
    agent?: string
    type?: 'agent' | 'approval' | 'parallel'
    inputs?: Record<string, string>
    outputs?: Record<string, string>
  }>
  className?: string
}) {
  if (steps.length === 0) return null

  return (
    <div className={cn('flex items-center gap-1 overflow-x-auto p-2', className)}>
      {/* 输入 */}
      <div className="flex flex-col items-center p-2 bg-blue-50 border border-blue-200 rounded-lg min-w-[80px]">
        <span className="text-xs text-blue-600 font-medium">用户输入</span>
      </div>

      {steps.map((step, index) => (
        <React.Fragment key={step.id}>
          <ArrowRight className="h-4 w-4 text-muted-foreground flex-shrink-0" />
          <div
            className={cn(
              'flex flex-col items-center p-2 border rounded-lg min-w-[100px]',
              step.type === 'approval'
                ? 'bg-yellow-50 border-yellow-200'
                : step.type === 'parallel'
                ? 'bg-purple-50 border-purple-200'
                : 'bg-card'
            )}
          >
            <span className="text-xs font-medium truncate max-w-[90px]">
              {step.name || step.id}
            </span>
            {step.agent && (
              <span className="text-[10px] text-muted-foreground truncate max-w-[90px]">
                {step.agent.split(':')[0]}
              </span>
            )}
          </div>
        </React.Fragment>
      ))}

      {/* 输出 */}
      <ArrowRight className="h-4 w-4 text-muted-foreground flex-shrink-0" />
      <div className="flex flex-col items-center p-2 bg-green-50 border border-green-200 rounded-lg min-w-[80px]">
        <span className="text-xs text-green-600 font-medium">最终输出</span>
      </div>
    </div>
  )
}
