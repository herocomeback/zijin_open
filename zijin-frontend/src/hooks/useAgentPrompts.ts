'use client';

import useSWR from 'swr';

import { getAgentPrompts } from '@/lib/api/registry/endpoints';
import type { AgentPromptListResponse } from '@/lib/api/registry/types';

export function useAgentPrompts(agentId?: string, version?: string) {
  return useSWR<AgentPromptListResponse>(
    agentId && version ? ['agent-prompts', agentId, version] : null,
    () => getAgentPrompts(agentId!, version),
  );
}
