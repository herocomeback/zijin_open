'use client';

import * as React from 'react';
import { useRouter } from 'next/navigation';
import { cn } from '@/lib/utils';
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from '@/components/ui/Dialog';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/badge';
import {
  Bot,
  FileText,
  Globe,
  Play,
  CheckCircle2,
  ChevronRight,
  Sparkles,
  X,
} from 'lucide-react';

const ONBOARDING_KEY = 'zijin_onboarding_completed';

export interface OnboardingStep {
  id: string;
  title: string;
  description: string;
  icon: React.ReactNode;
  href: string;
  action: string;
  completed?: boolean;
}

const DEFAULT_STEPS: OnboardingStep[] = [
  {
    id: 'agent',
    title: '创建你的第一个 Agent',
    description: 'Agent 是平台的基础能力单元，负责执行具体的任务',
    icon: <Bot className="h-6 w-6" />,
    href: '/agents/editor/new',
    action: '创建 Agent',
  },
  {
    id: 'site',
    title: '配置一个 Site',
    description: 'Site 定义了内容发布的目标站点和配置',
    icon: <Globe className="h-6 w-6" />,
    href: '/sites',
    action: '配置 Site',
  },
  {
    id: 'plan',
    title: '编写一个 Plan',
    description: 'Plan 是 Agent 的编排方案，定义执行流程',
    icon: <FileText className="h-6 w-6" />,
    href: '/plans/editor/new',
    action: '创建 Plan',
  },
  {
    id: 'run',
    title: '执行并查看结果',
    description: '运行 Plan 并查看执行结果和产出',
    icon: <Play className="h-6 w-6" />,
    href: '/runs',
    action: '查看运行',
  },
];

// Onboarding 状态 Hook
export function useOnboarding() {
  const [showOnboarding, setShowOnboarding] = React.useState(false);
  const [completedSteps, setCompletedSteps] = React.useState<string[]>([]);

  React.useEffect(() => {
    // 检查是否已完成 onboarding
    const completed = localStorage.getItem(ONBOARDING_KEY);
    if (!completed) {
      // 延迟显示，避免闪烁
      setTimeout(() => setShowOnboarding(true), 500);
    }

    // 加载已完成的步骤
    const steps = localStorage.getItem('zijin_onboarding_steps');
    if (steps) {
      setCompletedSteps(JSON.parse(steps));
    }
  }, []);

  const completeStep = React.useCallback((stepId: string) => {
    setCompletedSteps((prev) => {
      const newSteps = prev.includes(stepId) ? prev : [...prev, stepId];
      localStorage.setItem('zijin_onboarding_steps', JSON.stringify(newSteps));
      return newSteps;
    });
  }, []);

  const completeOnboarding = React.useCallback(() => {
    localStorage.setItem(ONBOARDING_KEY, 'true');
    setShowOnboarding(false);
  }, []);

  const resetOnboarding = React.useCallback(() => {
    localStorage.removeItem(ONBOARDING_KEY);
    localStorage.removeItem('zijin_onboarding_steps');
    setCompletedSteps([]);
    setShowOnboarding(true);
  }, []);

  return {
    showOnboarding,
    setShowOnboarding,
    completedSteps,
    completeStep,
    completeOnboarding,
    resetOnboarding,
  };
}

// Onboarding 向导对话框
export function OnboardingWizard({
  open,
  onOpenChange,
  completedSteps = [],
  onCompleteStep,
  onComplete,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  completedSteps?: string[];
  onCompleteStep?: (stepId: string) => void;
  onComplete?: () => void;
}) {
  const router = useRouter();
  const [currentStepIndex, setCurrentStepIndex] = React.useState(0);

  const steps = DEFAULT_STEPS.map((step) => ({
    ...step,
    completed: completedSteps.includes(step.id),
  }));

  const currentStep = steps[currentStepIndex];
  const allCompleted = steps.every((s) => s.completed);
  const completedCount = steps.filter((s) => s.completed).length;

  const handleStepAction = () => {
    if (currentStep) {
      onCompleteStep?.(currentStep.id);
      router.push(currentStep.href);
      onOpenChange(false);
    }
  };

  const handleSkip = () => {
    onComplete?.();
    onOpenChange(false);
  };

  const handleComplete = () => {
    onComplete?.();
    onOpenChange(false);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="sm:max-w-[540px]">
        <DialogHeader>
          <div className="flex items-center justify-between">
            <DialogTitle className="flex items-center gap-2 text-xl">
              <Sparkles className="h-5 w-5 text-primary" />
              欢迎使用紫金平台
            </DialogTitle>
            <Button variant="ghost" size="sm" onClick={() => onOpenChange(false)}>
              <X className="h-4 w-4" />
            </Button>
          </div>
          <DialogDescription>
            让我们用 5 分钟完成一次完整体验
          </DialogDescription>
        </DialogHeader>

        <div className="py-4">
          {/* 进度指示 */}
          <div className="flex items-center justify-between mb-6">
            <div className="flex items-center gap-2">
              <Badge variant="outline">{completedCount}/{steps.length} 已完成</Badge>
            </div>
            <div className="flex gap-1">
              {steps.map((step, index) => (
                <div
                  key={step.id}
                  className={cn(
                    'w-2 h-2 rounded-full transition-colors',
                    step.completed
                      ? 'bg-green-500'
                      : index === currentStepIndex
                        ? 'bg-primary'
                        : 'bg-muted'
                  )}
                />
              ))}
            </div>
          </div>

          {/* 步骤列表 */}
          <div className="space-y-3">
            {steps.map((step, index) => (
              <button
                key={step.id}
                type="button"
                onClick={() => setCurrentStepIndex(index)}
                className={cn(
                  'w-full flex items-center gap-4 p-4 rounded-lg border text-left transition-all',
                  index === currentStepIndex
                    ? 'border-primary bg-primary/5'
                    : 'border-border hover:bg-accent/50',
                  step.completed && 'opacity-60'
                )}
              >
                <div
                  className={cn(
                    'flex-shrink-0 w-10 h-10 rounded-full flex items-center justify-center',
                    step.completed
                      ? 'bg-green-100 text-green-600'
                      : index === currentStepIndex
                        ? 'bg-primary/10 text-primary'
                        : 'bg-muted text-muted-foreground'
                  )}
                >
                  {step.completed ? (
                    <CheckCircle2 className="h-5 w-5" />
                  ) : (
                    step.icon
                  )}
                </div>
                <div className="flex-1 min-w-0">
                  <p className="font-medium flex items-center gap-2">
                    {index + 1}. {step.title}
                    {step.completed && (
                      <Badge variant="secondary" className="text-xs">
                        已完成
                      </Badge>
                    )}
                  </p>
                  <p className="text-sm text-muted-foreground truncate">
                    {step.description}
                  </p>
                </div>
                <ChevronRight className="h-4 w-4 text-muted-foreground" />
              </button>
            ))}
          </div>
        </div>

        <DialogFooter className="flex-col sm:flex-row gap-2">
          <Button variant="ghost" onClick={handleSkip}>
            跳过引导
          </Button>
          {allCompleted ? (
            <Button onClick={handleComplete}>
              完成引导
            </Button>
          ) : (
            <Button onClick={handleStepAction}>
              {currentStep?.action}
              <ChevronRight className="ml-1 h-4 w-4" />
            </Button>
          )}
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// 欢迎横幅（用于仪表盘）
export function WelcomeBanner({
  completedSteps = [],
  onStartOnboarding,
  onDismiss,
}: {
  completedSteps?: string[];
  onStartOnboarding?: () => void;
  onDismiss?: () => void;
}) {
  const completedCount = completedSteps.length;
  const totalSteps = DEFAULT_STEPS.length;
  const allCompleted = completedCount >= totalSteps;

  if (allCompleted) return null;

  return (
    <div className="bg-gradient-to-r from-primary/10 via-primary/5 to-transparent border border-primary/20 rounded-lg p-6 mb-6">
      <div className="flex items-start justify-between">
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 rounded-full bg-primary/10 flex items-center justify-center">
            <Sparkles className="h-6 w-6 text-primary" />
          </div>
          <div>
            <h3 className="font-semibold text-lg">欢迎使用紫金平台</h3>
            <p className="text-sm text-muted-foreground mt-1">
              完成以下 {totalSteps} 个步骤，快速上手平台功能
            </p>
            <div className="flex items-center gap-4 mt-3">
              <div className="flex items-center gap-2">
                <div className="w-32 h-2 bg-muted rounded-full overflow-hidden">
                  <div
                    className="h-full bg-primary transition-all"
                    style={{ width: `${(completedCount / totalSteps) * 100}%` }}
                  />
                </div>
                <span className="text-sm text-muted-foreground">
                  {completedCount}/{totalSteps}
                </span>
              </div>
              <Button size="sm" onClick={onStartOnboarding}>
                继续引导
              </Button>
            </div>
          </div>
        </div>
        {onDismiss && (
          <Button variant="ghost" size="sm" onClick={onDismiss}>
            <X className="h-4 w-4" />
          </Button>
        )}
      </div>
    </div>
  );
}
