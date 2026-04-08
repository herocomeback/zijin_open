'use client';

import React, { useEffect, useState } from 'react';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/Button';
import { Label } from '@/components/ui/label';
import { Input } from '@/components/ui/input';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { Badge } from '@/components/ui/badge';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { Play, Loader2, RefreshCw, Settings, ChevronDown, AlertTriangle, CheckCircle2, XCircle } from 'lucide-react';
import { metaAgentApi } from '@/lib/api/meta-agent/client';
import type { 
  AgentTestRunRead, 
  AgentTestRunSummary, 
  AgentTestRunCreate,
  NodeLLMConfig 
} from '@/lib/api/meta-agent/types';
import type { AtomicAgent, AtomicAgentNode } from '@/lib/api/registry/types';
import { showErrorToast, showSuccessToast } from '@/lib/toast';
import { AgentTestResultCard } from './AgentTestResultCard';
import { AgentTestHistoryTable } from './AgentTestHistoryTable';
import { NodeConfigEditor } from './NodeConfigEditor';
import { getAtomicAgentNode } from '@/lib/api/registry/endpoints';
import { getCredentials } from '@/lib/api/gateway-admin/endpoints';
import type { CredentialMeta } from '@/lib/api/gateway-admin/types';

interface AgentTestPanelProps {
  agent: AtomicAgent;
  inputSchema?: any; // JSONSchema
}

const AGENT_TEST_CONFIG = {
  POLL_INTERVAL_MS: 2000,
  DEFAULT_TIMEOUT_SECONDS: 120,
  MAX_TIMEOUT_SECONDS: 600,
  HISTORY_PAGE_SIZE: 20,
};

export function AgentTestPanel({ agent, inputSchema }: AgentTestPanelProps) {
  // 状态管理
  const [testInput, setTestInput] = useState<Record<string, any>>({});
  const [credentialId, setCredentialId] = useState<string | null>(null);
  const [nodeConfigOverrides, setNodeConfigOverrides] = useState<Record<string, NodeLLMConfig>>({});
  const [showNodeConfig, setShowNodeConfig] = useState(false);
  const [timeoutSeconds, setTimeoutSeconds] = useState(AGENT_TEST_CONFIG.DEFAULT_TIMEOUT_SECONDS);
  const [branch, setBranch] = useState('main');
  const [commitSha, setCommitSha] = useState<string | null>(null);

  const [isRunning, setIsRunning] = useState(false);
  const [currentRunId, setCurrentRunId] = useState<string | null>(null);
  const [testResult, setTestResult] = useState<AgentTestRunRead | null>(null);
  const [history, setHistory] = useState<AgentTestRunSummary[]>([]);
  const [credentials, setCredentials] = useState<CredentialMeta[]>([]);
  const [agentNodes, setAgentNodes] = useState<AtomicAgentNode[]>([]);
  const [loadingCredentials, setLoadingCredentials] = useState(false);
  const [loadingNodes, setLoadingNodes] = useState(false);

  // 加载凭证列表
  const loadCredentials = async () => {
    setLoadingCredentials(true);
    try {
      const response = await getCredentials({ 
        status: 'active',  // 只加载激活状态的凭证
        limit: 100  // 加载前100个凭证
      });
      setCredentials(response.items || []);
    } catch (err) {
      console.error('Failed to load credentials:', err);
      showErrorToast(err, '加载凭证失败');
      setCredentials([]);
    } finally {
      setLoadingCredentials(false);
    }
  };

  // 加载节点信息
  const loadAgentNodes = async () => {
    if (!agent.key) return;
    
    setLoadingNodes(true);
    try {
      const resolveNodeKey = (node: any): string | null => {
        if (!node || typeof node !== 'object') return null;
        return node.node_key || node.id || node.key || null;
      };

      // 从 agent 的最新版本中提取节点信息
      // 首先找到最新版本
      const latestVersion = agent.versions?.find(v => v.is_latest);
      if (!latestVersion) {
        setAgentNodes([]);
        return;
      }
      
      // 从版本中获取 topology_json 或节点列表
      const nodes: AtomicAgentNode[] = [];
      if (latestVersion.topology_json) {
        // 解析拓扑图中的节点
        let topology: any;
        try {
          topology =
            typeof latestVersion.topology_json === 'string'
              ? JSON.parse(latestVersion.topology_json)
              : latestVersion.topology_json;
        } catch (parseErr) {
          console.warn('Failed to parse topology_json:', parseErr);
          setAgentNodes([]);
          return;
        }
        
        if (topology.nodes && Array.isArray(topology.nodes)) {
          const nodeKeys = topology.nodes
            .map(resolveNodeKey)
            .filter((k: string | null): k is string => Boolean(k));

          const uniqueNodeKeys: string[] = Array.from(new Set(nodeKeys));
          const results = await Promise.allSettled(
            uniqueNodeKeys.map((nodeKey: string) => getAtomicAgentNode(agent.key, nodeKey))
          );

          for (let i = 0; i < results.length; i++) {
            const result = results[i];
            const nodeKey = uniqueNodeKeys[i];
            if (result.status === 'fulfilled') {
              nodes.push(result.value);
            } else {
              console.warn(`Failed to load node ${nodeKey}:`, result.reason);
            }
          }
        }
      } else if (latestVersion.nodes && Array.isArray(latestVersion.nodes)) {
        // 如果版本直接包含节点列表，使用节点列表
        const nodeKeys = latestVersion.nodes
          .map((node) => node.node_key)
          .filter((k): k is string => Boolean(k));

        const uniqueNodeKeys: string[] = Array.from(new Set(nodeKeys));
        const results = await Promise.allSettled(
          uniqueNodeKeys.map((nodeKey: string) => getAtomicAgentNode(agent.key, nodeKey))
        );

        for (let i = 0; i < results.length; i++) {
          const result = results[i];
          const nodeKey = uniqueNodeKeys[i];
          if (result.status === 'fulfilled') {
            nodes.push(result.value);
          } else {
            console.warn(`Failed to load node ${nodeKey}:`, result.reason);
          }
        }
      }
      
      setAgentNodes(nodes);
    } catch (err) {
      console.error('Failed to load agent nodes:', err);
    } finally {
      setLoadingNodes(false);
    }
  };

  // 加载历史记录
  const loadHistory = async () => {
    try {
      const response = await metaAgentApi.getTestRunHistory(agent.id, {
        limit: AGENT_TEST_CONFIG.HISTORY_PAGE_SIZE,
        offset: 0,
      });
      setHistory(response.items);
    } catch (err) {
      console.error('Failed to load test history:', err);
      showErrorToast(err, '加载测试历史失败');
    }
  };

  // 加载测试运行详情
  const loadRunDetail = async (runId: string) => {
    try {
      const result = await metaAgentApi.getTestRun(agent.id, runId);
      setTestResult(result);
      setCurrentRunId(runId);
    } catch (err) {
      console.error('Failed to load test run detail:', err);
      showErrorToast(err, '加载测试详情失败');
    }
  };

  // 初始化加载
  useEffect(() => {
    loadCredentials();
    loadHistory();
    loadAgentNodes();
  }, [agent.id]);

  // 轮询当前运行状态
  useEffect(() => {
    if (!currentRunId || !isRunning) return;

    const interval = setInterval(async () => {
      try {
        const result = await metaAgentApi.getTestRun(agent.id, currentRunId);
        setTestResult(result);

        if (!['pending', 'running'].includes(result.status)) {
          setIsRunning(false);
          clearInterval(interval);
          loadHistory();
        }
      } catch (err) {
        console.error('Failed to poll test run status:', err);
        clearInterval(interval);
        setIsRunning(false);
      }
    }, AGENT_TEST_CONFIG.POLL_INTERVAL_MS);

    return () => clearInterval(interval);
  }, [currentRunId, isRunning, agent.id]);

  const handleRunTest = async () => {
    if (!credentialId) {
      showErrorToast(null, '请选择 LLM 凭证');
      return;
    }

    setIsRunning(true);
    setTestResult(null);

    try {
      const payload: AgentTestRunCreate = {
        input: testInput,
        credential_id: credentialId,
        node_config_overrides: Object.keys(nodeConfigOverrides).length > 0 ? nodeConfigOverrides : undefined,
        timeout_seconds: timeoutSeconds,
        branch,
        commit_sha: commitSha || undefined,
      };

      const response = await metaAgentApi.createTestRun(agent.id, payload);
      setCurrentRunId(response.id);
      showSuccessToast('测试已启动');
    } catch (err) {
      setIsRunning(false);
      showErrorToast(err, '启动测试失败');
    }
  };

  const handleCancelTest = async (runId: string) => {
    try {
      await metaAgentApi.cancelTestRun(agent.id, runId);
      setIsRunning(false);
      setCurrentRunId(null);
      showSuccessToast('测试已取消');
      loadHistory();
    } catch (err) {
      showErrorToast(err, '取消测试失败');
    }
  };

  return (
    <div className="space-y-6">
      {/* 配置区域 */}
      <Card>
        <CardHeader>
          <CardTitle>测试配置</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          {/* 输入编辑器 */}
          <div>
            <Label>输入参数</Label>
            <p className="text-xs text-muted-foreground mb-2">
              根据 Agent 的 input_schema 填写测试输入
            </p>
            <div className="border rounded-md p-4">
              <textarea
                className="w-full min-h-[200px] font-mono text-sm p-2 border rounded"
                value={JSON.stringify(testInput, null, 2)}
                onChange={(e) => {
                  try {
                    const parsed = JSON.parse(e.target.value);
                    setTestInput(parsed);
                  } catch (err) {
                    // 无效 JSON，暂时不更新
                  }
                }}
                placeholder='{"key": "value"}'
              />
              <p className="text-xs text-muted-foreground mt-2">
                输入有效的 JSON 格式
              </p>
            </div>
          </div>

          {/* 凭证和超时 */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label>LLM 凭证 *</Label>
              <Select 
                value={credentialId || ''} 
                onValueChange={(value) => setCredentialId(value || null)}
                disabled={loadingCredentials}
              >
                <SelectTrigger>
                  <SelectValue placeholder="选择凭证" />
                </SelectTrigger>
                <SelectContent>
                  {credentials.length === 0 && !loadingCredentials && (
                    <SelectItem value="" disabled>
                      暂无可用凭证
                    </SelectItem>
                  )}
                  {credentials.map(cred => (
                    <SelectItem key={cred.id} value={cred.id}>
                      {cred.label} ({cred.provider})
                    </SelectItem>
                  ))}
                </SelectContent>
              </Select>
              {loadingCredentials && (
                <p className="text-xs text-muted-foreground mt-1">加载中...</p>
              )}
            </div>

            <div>
              <Label>超时时间 (秒)</Label>
              <Input
                type="number"
                value={timeoutSeconds}
                onChange={(e) => setTimeoutSeconds(parseInt(e.target.value) || AGENT_TEST_CONFIG.DEFAULT_TIMEOUT_SECONDS)}
                min={10}
                max={AGENT_TEST_CONFIG.MAX_TIMEOUT_SECONDS}
              />
            </div>
          </div>

          {/* 节点级 LLM 配置覆盖（可折叠） */}
          {agentNodes.length > 0 && (
            <div className="border rounded-lg">
              <button
                type="button"
                className="w-full flex items-center justify-between p-4 text-left hover:bg-muted/50 transition-colors"
                onClick={() => setShowNodeConfig(!showNodeConfig)}
              >
                <div className="flex items-center gap-2">
                  <Settings className="w-4 h-4" />
                  <span className="font-medium">节点 LLM 配置覆盖</span>
                  {Object.keys(nodeConfigOverrides).length > 0 && (
                    <Badge variant="secondary">
                      {Object.keys(nodeConfigOverrides).length} 个节点
                    </Badge>
                  )}
                </div>
                <ChevronDown className={`w-4 h-4 transition-transform ${showNodeConfig ? 'rotate-180' : ''}`} />
              </button>

              {showNodeConfig && (
                <div className="p-4 pt-0 space-y-4 border-t">
                  <p className="text-xs text-muted-foreground">
                    可选：为每个节点单独配置 LLM 参数，覆盖 Agent 默认配置
                  </p>

                  {agentNodes.map(node => (
                    <NodeConfigEditor
                      key={node.node_key}
                      node={node}
                      config={nodeConfigOverrides[node.node_key]}
                      credentials={credentials}
                      onChange={(config) => {
                        if (config) {
                          setNodeConfigOverrides(prev => ({
                            ...prev,
                            [node.node_key]: config
                          }));
                        } else {
                          setNodeConfigOverrides(prev => {
                            const next = {...prev};
                            delete next[node.node_key];
                            return next;
                          });
                        }
                      }}
                    />
                  ))}
                </div>
              )}
            </div>
          )}

          {/* 版本选择 */}
          <div className="grid grid-cols-2 gap-4">
            <div>
              <Label>分支</Label>
              <Input 
                value={branch} 
                onChange={(e) => setBranch(e.target.value)} 
                placeholder="main"
              />
            </div>
            <div>
              <Label>Commit SHA (可选)</Label>
              <Input
                value={commitSha || ''}
                onChange={(e) => setCommitSha(e.target.value || null)}
                placeholder="留空使用分支最新提交"
              />
            </div>
          </div>

          {/* 运行按钮 */}
          <div className="flex justify-end gap-2">
            {isRunning && currentRunId && (
              <Button
                variant="outline"
                onClick={() => handleCancelTest(currentRunId)}
              >
                取消
              </Button>
            )}
            <Button 
              onClick={handleRunTest} 
              disabled={isRunning || !credentialId}
            >
              {isRunning ? (
                <>
                  <Loader2 className="w-4 h-4 mr-2 animate-spin" />
                  运行中...
                </>
              ) : (
                <>
                  <Play className="w-4 h-4 mr-2" />
                  运行测试
                </>
              )}
            </Button>
          </div>
        </CardContent>
      </Card>

      {/* 结果区域 */}
      {testResult && (
        <AgentTestResultCard result={testResult} />
      )}

      {/* 历史记录 */}
      <Card>
        <CardHeader>
          <div className="flex items-center justify-between">
            <CardTitle>测试历史</CardTitle>
            <Button variant="ghost" size="sm" onClick={loadHistory}>
              <RefreshCw className="w-4 h-4" />
            </Button>
          </div>
        </CardHeader>
        <CardContent>
          <AgentTestHistoryTable
            history={history}
            onSelectRun={(runId) => loadRunDetail(runId)}
          />
        </CardContent>
      </Card>
    </div>
  );
}
