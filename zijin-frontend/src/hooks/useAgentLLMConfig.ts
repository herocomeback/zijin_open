'use client';

import useSWR from 'swr';

import {
  getAgentLLMSlots,
  updateAgentLLMConfig,
} from '@/lib/api/registry/endpoints';
import type {
  AgentLLMSlotsResponse,
  UpdateSlotConfigRequest,
  UpdateSlotConfigResponse,
} from '@/lib/api/registry/types';

export function useAgentLLMSlots(agentId?: string) {
  return useSWR<AgentLLMSlotsResponse>(
    agentId ? ['agent-llm-slots', agentId] : null,
    () => getAgentLLMSlots(agentId!),
  );
}

export async function saveAgentLLMConfig(
  agentId: string,
  payload: UpdateSlotConfigRequest,
): Promise<UpdateSlotConfigResponse> {
  return updateAgentLLMConfig(agentId, payload);
}
