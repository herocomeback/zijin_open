'use client';

/**
 * 神祇面板组件 - 计划编辑器左侧
 */
import React, { useMemo, useState } from 'react';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/Button';

export interface AgentPaletteItem {
  id: string;
  name: string;
  type: string;
  description?: string;
  kind?: 'agent' | 'approval';
}

interface AgentPaletteProps {
  agents: AgentPaletteItem[];
  loading?: boolean;
  onAdd?: (agent: AgentPaletteItem) => void;
  onDragStart?: (agent: AgentPaletteItem) => void;
  onDragEnd?: () => void;
}

export const AgentPalette: React.FC<AgentPaletteProps> = ({
  agents,
  loading,
  onAdd,
  onDragStart,
  onDragEnd,
}) => {
  const [query, setQuery] = useState('');
  const filteredAgents = useMemo(() => {
    if (!query.trim()) return agents;
    const lower = query.toLowerCase();
    return agents.filter(
      (agent) =>
        agent.name.toLowerCase().includes(lower) ||
        agent.type.toLowerCase().includes(lower) ||
        agent.description?.toLowerCase().includes(lower),
    );
  }, [agents, query]);

  return (
    <div className="w-72 bg-slate-50 dark:bg-background border-r border-slate-200 dark:border-border p-4 flex flex-col" data-testid="agent-palette">
      <div className="flex items-center justify-between mb-4">
        <h3 className="text-lg font-semibold text-foreground">神祇面板</h3>
        <span className="text-xs text-muted-foreground">{agents.length} 个</span>
      </div>
      <Input
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="按名称/模块过滤"
        className="mb-3"
      />
      <div className="space-y-3 overflow-y-auto flex-1 pr-1">
        {loading && <div className="text-xs text-muted-foreground">加载神祇列表...</div>}
        {!loading && filteredAgents.length === 0 && (
          <div className="text-xs text-muted-foreground">未找到匹配的神祇</div>
        )}
        {filteredAgents.map((agent) => (
          <div
            key={agent.id}
            draggable
            onDragStart={(event) => {
              const kind = agent.kind ?? 'agent';
              try {
                event.dataTransfer?.setData(
                  'application/plan-agent',
                  JSON.stringify({ id: agent.id, name: agent.name, type: agent.type, kind }),
                );
                event.dataTransfer?.setData('text/plain', agent.id);
                event.dataTransfer.effectAllowed = 'copy';
              } catch {
                // ignore JSON stringify errors
              }
              onDragStart?.(agent);
            }}
            onDragEnd={() => onDragEnd?.()}
            className="p-3 bg-card dark:bg-card border border-border rounded-lg shadow-sm hover:shadow-md transition-shadow cursor-move"
          >
            <p className="font-semibold text-sm text-foreground">{agent.name}</p>
            <p className="text-xs text-muted-foreground">{agent.type}</p>
            {agent.description && (
              <p className="text-xs text-gray-400 dark:text-muted-foreground mt-1 overflow-hidden text-ellipsis whitespace-nowrap">
                {agent.description}
              </p>
            )}
            {onAdd && (
              <Button
                size="sm"
                className="w-full mt-3"
                variant="secondary"
                onClick={() => onAdd(agent)}
              >
                添加到流程
              </Button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
