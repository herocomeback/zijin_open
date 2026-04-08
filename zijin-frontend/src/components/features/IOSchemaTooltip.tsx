/**
 * IO Schema 悬浮预览组件
 * 用于在 Agent 列表中显示输入/输出 Schema 的简要信息
 */
'use client';

import React from 'react';
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from '@/components/ui/tooltip';
import { AgentPreviewCard } from '@/components/ui/SchemaVisualizer';

interface IOSchemaTooltipProps {
  inputSchema?: Record<string, any> | null;
  outputSchema?: Record<string, any> | null;
  agentName?: string;
  description?: string;
  capabilities?: string[];
  costTier?: string;
  children: React.ReactNode;
}

/**
 * IO Schema 悬浮预览组件 - 使用 AgentPreviewCard
 */
export function IOSchemaTooltip({
  inputSchema,
  outputSchema,
  agentName,
  description,
  capabilities,
  costTier,
  children
}: IOSchemaTooltipProps) {
  const hasSchema = inputSchema || outputSchema;

  if (!hasSchema) {
    return <>{children}</>;
  }

  return (
    <TooltipProvider>
      <Tooltip delayDuration={300}>
        <TooltipTrigger asChild>
          {children}
        </TooltipTrigger>
        <TooltipContent
          side="right"
          className="p-0 bg-card border shadow-lg"
          sideOffset={8}
        >
          <AgentPreviewCard
            agent={{
              name: agentName || 'Agent',
              description: description,
              input_schema: inputSchema as Record<string, unknown> | undefined,
              output_schema: outputSchema as Record<string, unknown> | undefined,
              capabilities: capabilities,
              cost_tier: costTier,
            }}
          />
        </TooltipContent>
      </Tooltip>
    </TooltipProvider>
  );
}

