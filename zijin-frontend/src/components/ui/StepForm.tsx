'use client'

import * as React from 'react'
import { cn } from '@/lib/utils'
import { CheckCircle2, Circle, AlertCircle } from 'lucide-react'
import { Button } from './Button'

export interface StepConfig {
  id: string
  title: string
  description?: string
  fields: React.ReactNode
  validation?: () => boolean | Promise<boolean>
  optional?: boolean
}

export interface StepFormProps {
  steps: StepConfig[]
  onComplete: (data: Record<string, unknown>) => void | Promise<void>
  onCancel?: () => void
  initialStep?: number
  className?: string
  submitLabel?: string
  cancelLabel?: string
  nextLabel?: string
  prevLabel?: string
  showPreview?: boolean
  previewComponent?: React.ReactNode
}

type StepStatus = 'pending' | 'current' | 'completed' | 'error'

interface StepIndicatorProps {
  steps: StepConfig[]
  currentStep: number
  stepStatuses: StepStatus[]
  onStepClick: (index: number) => void
}

function StepIndicator({ steps, currentStep, stepStatuses, onStepClick }: StepIndicatorProps) {
  return (
    <div className="flex items-center justify-center mb-8">
      {steps.map((step, index) => {
        const status = stepStatuses[index]
        const isClickable = status === 'completed' || index === currentStep

        return (
          <React.Fragment key={step.id}>
            <button
              type="button"
              onClick={() => isClickable && onStepClick(index)}
              disabled={!isClickable}
              className={cn(
                'flex items-center gap-2 px-4 py-2 rounded-lg transition-all',
                'focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2',
                status === 'current' && 'bg-primary text-primary-foreground',
                status === 'completed' && 'bg-primary/10 text-primary cursor-pointer hover:bg-primary/20',
                status === 'pending' && 'bg-muted text-muted-foreground cursor-not-allowed',
                status === 'error' && 'bg-destructive/10 text-destructive'
              )}
            >
              <span className="flex-shrink-0">
                {status === 'completed' && <CheckCircle2 className="h-5 w-5" />}
                {status === 'current' && <Circle className="h-5 w-5 fill-current" />}
                {status === 'pending' && <Circle className="h-5 w-5" />}
                {status === 'error' && <AlertCircle className="h-5 w-5" />}
              </span>
              <span className="text-sm font-medium whitespace-nowrap">
                {index + 1}. {step.title}
              </span>
            </button>
            {index < steps.length - 1 && (
              <div
                className={cn(
                  'w-8 h-0.5 mx-1',
                  stepStatuses[index] === 'completed' ? 'bg-primary' : 'bg-muted'
                )}
              />
            )}
          </React.Fragment>
        )
      })}
    </div>
  )
}

export function StepForm({
  steps,
  onComplete,
  onCancel,
  initialStep = 0,
  className,
  submitLabel = '完成',
  cancelLabel = '取消',
  nextLabel = '下一步',
  prevLabel = '上一步',
  showPreview = true,
  previewComponent,
}: StepFormProps) {
  const [currentStep, setCurrentStep] = React.useState(initialStep)
  const [stepStatuses, setStepStatuses] = React.useState<StepStatus[]>(
    steps.map((_, i) => (i === 0 ? 'current' : 'pending'))
  )
  const [isValidating, setIsValidating] = React.useState(false)
  const [isSubmitting, setIsSubmitting] = React.useState(false)

  const currentStepConfig = steps[currentStep]
  const isFirstStep = currentStep === 0
  const isLastStep = currentStep === steps.length - 1
  const isPreviewStep = showPreview && currentStep === steps.length

  const updateStepStatus = (index: number, status: StepStatus) => {
    setStepStatuses(prev => {
      const newStatuses = [...prev]
      newStatuses[index] = status
      return newStatuses
    })
  }

  const handleNext = async () => {
    if (!currentStepConfig) return

    // 验证当前步骤
    if (currentStepConfig.validation) {
      setIsValidating(true)
      try {
        const isValid = await currentStepConfig.validation()
        if (!isValid) {
          updateStepStatus(currentStep, 'error')
          setIsValidating(false)
          return
        }
      } catch {
        updateStepStatus(currentStep, 'error')
        setIsValidating(false)
        return
      }
      setIsValidating(false)
    }

    // 标记当前步骤完成
    updateStepStatus(currentStep, 'completed')

    // 进入下一步
    if (currentStep < steps.length - 1) {
      setCurrentStep(currentStep + 1)
      updateStepStatus(currentStep + 1, 'current')
    } else if (showPreview) {
      // 进入预览步骤
      setCurrentStep(steps.length)
    } else {
      // 直接提交
      await handleSubmit()
    }
  }

  const handlePrev = () => {
    if (currentStep > 0) {
      updateStepStatus(currentStep, 'pending')
      setCurrentStep(currentStep - 1)
      updateStepStatus(currentStep - 1, 'current')
    }
  }

  const handleStepClick = (index: number) => {
    if (stepStatuses[index] === 'completed' || index === currentStep) {
      // 重置后续步骤状态
      setStepStatuses(prev =>
        prev.map((status, i) => {
          if (i === index) return 'current'
          if (i < index) return status
          return 'pending'
        })
      )
      setCurrentStep(index)
    }
  }

  const handleSubmit = async () => {
    setIsSubmitting(true)
    try {
      await onComplete({})
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <div className={cn('w-full', className)}>
      {/* 步骤指示器 */}
      <StepIndicator
        steps={steps}
        currentStep={currentStep}
        stepStatuses={stepStatuses}
        onStepClick={handleStepClick}
      />

      {/* 步骤内容 */}
      <div className="bg-card border rounded-lg p-6">
        {isPreviewStep ? (
          <div>
            <h3 className="text-lg font-medium mb-4">预览确认</h3>
            {previewComponent || (
              <p className="text-muted-foreground">请确认以上所有信息无误后提交。</p>
            )}
          </div>
        ) : currentStepConfig ? (
          <div>
            <div className="mb-6">
              <h3 className="text-lg font-medium">{currentStepConfig.title}</h3>
              {currentStepConfig.description && (
                <p className="text-sm text-muted-foreground mt-1">
                  {currentStepConfig.description}
                </p>
              )}
            </div>
            <div className="space-y-4">{currentStepConfig.fields}</div>
          </div>
        ) : null}
      </div>

      {/* 操作按钮 */}
      <div className="flex justify-between mt-6">
        <div>
          {onCancel && (
            <Button variant="ghost" onClick={onCancel} disabled={isSubmitting}>
              {cancelLabel}
            </Button>
          )}
        </div>
        <div className="flex gap-2">
          {!isFirstStep && !isPreviewStep && (
            <Button variant="outline" onClick={handlePrev} disabled={isValidating || isSubmitting}>
              {prevLabel}
            </Button>
          )}
          {isPreviewStep && (
            <Button variant="outline" onClick={handlePrev} disabled={isSubmitting}>
              返回修改
            </Button>
          )}
          {isPreviewStep ? (
            <Button onClick={handleSubmit} disabled={isSubmitting}>
              {isSubmitting ? '提交中...' : submitLabel}
            </Button>
          ) : (
            <Button onClick={handleNext} disabled={isValidating || isSubmitting}>
              {isValidating ? '验证中...' : isLastStep && !showPreview ? submitLabel : nextLabel}
            </Button>
          )}
        </div>
      </div>
    </div>
  )
}

// 辅助组件：步骤内的字段组
export function StepFieldGroup({
  children,
  className,
}: {
  children: React.ReactNode
  className?: string
}) {
  return <div className={cn('space-y-4', className)}>{children}</div>
}

// 辅助组件：步骤内的字段
export function StepField({
  label,
  required,
  error,
  description,
  children,
  className,
}: {
  label: string
  required?: boolean
  error?: string
  description?: string
  children: React.ReactNode
  className?: string
}) {
  return (
    <div className={cn('space-y-2', className)}>
      <label className="text-sm font-medium leading-none">
        {label}
        {required && <span className="text-destructive ml-1">*</span>}
      </label>
      {description && <p className="text-xs text-muted-foreground">{description}</p>}
      {children}
      {error && (
        <p className="text-sm text-destructive flex items-center gap-1">
          <AlertCircle className="h-3 w-3" />
          {error}
        </p>
      )}
    </div>
  )
}
