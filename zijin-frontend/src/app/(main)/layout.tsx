/**
 * 主布局页面 - 登录后的布局
 */
'use client';

import React from 'react';
import { Sidebar } from '@/components/layout/Sidebar';
import { Header } from '@/components/layout/Header';
import { Breadcrumb } from '@/components/ui/Breadcrumb';
import { BreadcrumbDataProvider } from '@/components/ui/BreadcrumbContext';
import { CommandPalette, useCommandPalette } from '@/components/features/CommandPalette';
import { OnboardingWizard, useOnboarding } from '@/components/features/OnboardingWizard';

export default function MainLayout({ children }: { children: React.ReactNode }) {
  const commandPalette = useCommandPalette();
  const onboarding = useOnboarding();

  return (
    <BreadcrumbDataProvider>
      <div className="flex h-screen bg-background text-foreground transition-colors">
        <Sidebar />
        <div className="flex-1 flex flex-col">
          <Header />
          <div className="px-6 py-2 border-b bg-muted/30">
            <Breadcrumb />
          </div>
          <main className="flex-1 overflow-auto bg-background text-foreground transition-colors">{children}</main>
        </div>

        {/* 全局命令面板 */}
        <CommandPalette
          open={commandPalette.open}
          onOpenChange={commandPalette.setOpen}
        />

        {/* 新用户引导 */}
        <OnboardingWizard
          open={onboarding.showOnboarding}
          onOpenChange={onboarding.setShowOnboarding}
          completedSteps={onboarding.completedSteps}
          onCompleteStep={onboarding.completeStep}
          onComplete={onboarding.completeOnboarding}
        />
      </div>
    </BreadcrumbDataProvider>
  );
}
