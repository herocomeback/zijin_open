/**
 * Atomic Agent 拓扑可视化组件
 * 展示节点的 I/O 关系和拓扑结构
 * 支持从 langgraph 的 topologyJson 中读取完整的图结构，包括 __start__ 和 __end__ 节点
 */
'use client';

import React, { useMemo, useState, useCallback } from 'react';
import ReactFlow, {
  Background,
  Controls,
  Node,
  Edge,
  NodeTypes,
  MarkerType,
  Position,
  Handle,
  type NodeProps,
  useReactFlow,
} from 'reactflow';
import 'reactflow/dist/style.css';
import { Badge } from '@/components/ui/badge';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Button } from '@/components/ui/Button';
import { Dialog, DialogContent, DialogHeader, DialogTitle, DialogFooter } from '@/components/ui/Dialog';
import { Input } from '@/components/ui/input';
import { Label } from '@/components/ui/label';
import { Switch } from '@/components/ui/switch';
import { JsonViewer } from '@/components/ui/JsonViewer';
import { getNodeConfiguration, updateNodeConfiguration } from '@/lib/api/registry/endpoints';
import { showSuccessToast, showErrorToast } from '@/lib/toast';

interface AtomicAgentTopologyViewerProps {
  topologyJson?: any;
  globalInputSchema?: any;
  globalOutputSchema?: any;
  nodes?: Array<{
    id?: string; // UUID
    node_key: string;
    node_type?: string;
    name?: string | null;
    description?: string | null;
    inputs?: Array<{
      field_name: string;
      field_type: string;
      is_required?: boolean;
      default_value?: any;
      description?: string | null;
      examples?: any[] | Record<string, any> | null;
    }>;
    outputs?: Array<{
      field_name: string;
      field_type: string;
      is_required?: boolean;
      description?: string | null;
      examples?: any[] | Record<string, any> | null;
    }>;
    prompts?: Array<{
      prompt_type: string;
      content: string;
      variables?: string[] | null;
    }>;
    configuration?: {
      id?: string;
      model_alias?: string | null;
      temperature?: number | null;
      max_tokens?: number | null;
      top_p?: number | null;
      extra_params?: Record<string, any> | null;
      enabled?: boolean;
    } | null;
  }>;
  edges?: Array<{
    source_node: string;
    target_node: string;
    edge_type?: string;
    condition_expr?: string | null;
  }>;
  className?: string;
  height?: string;
}

interface TopologyNodeData {
  label: string;
  nodeKey: string;
  nodeId?: string; // UUID from database
  nodeType: string;
  inputs: Array<{
    name: string;
    type: string;
    required: boolean;
    defaultValue?: any;
    description?: string;
    examples?: any[];
  }>;
  outputs: Array<{
    name: string;
    type: string;
    required: boolean;
    description?: string;
    examples?: any[];
  }>;
  description?: string;
  isSpecial?: boolean; // 标记为 __start__ 或 __end__ 节点
  prompts?: {
    system?: string;
    user?: string;
    assistant?: string;
    variables?: string[];
  };
  configuration?: {
    id?: string;
    model_alias?: string | null;
    temperature?: number | null;
    max_tokens?: number | null;
    top_p?: number | null;
    extra_params?: Record<string, any> | null;
    enabled?: boolean;
  } | null;
}

// 自定义节点组件 - 显示 I/O
function TopologyNode({ data }: NodeProps<TopologyNodeData>) {
  return (
    <div className={`px-4 py-3 bg-card border-2 rounded-lg shadow-lg min-w-[240px] max-w-[320px] ${
      data.isSpecial ? 'border-green-500 bg-green-50 dark:bg-green-950' : 'border-primary'
    }`}>
      <Handle type="target" position={Position.Top} className="!w-3 !h-3 !bg-primary" />
      
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <div className="font-semibold text-sm">{data.label}</div>
          <Badge variant="outline" className="text-xs">
            {data.nodeType}
          </Badge>
        </div>
        
        {data.description && (
          <div className="text-xs text-muted-foreground line-clamp-2">{data.description}</div>
        )}

        {/* Inputs */}
        {data.inputs.length > 0 && (
          <div className="space-y-1">
            <div className="text-xs font-semibold text-blue-600 dark:text-blue-400">Inputs</div>
            <div className="space-y-0.5">
              {data.inputs.slice(0, 3).map((input, idx) => (
                <div key={idx} className="flex items-center gap-1 text-xs">
                  <span className="font-mono text-foreground">{input.name}</span>
                  <span className="text-muted-foreground">:</span>
                  <span className="text-blue-600 dark:text-blue-400">{input.type}</span>
                  {input.required && <span className="text-red-500">*</span>}
                </div>
              ))}
              {data.inputs.length > 3 && (
                <div className="text-xs text-muted-foreground">
                  +{data.inputs.length - 3} more...
                </div>
              )}
            </div>
          </div>
        )}

        {/* Outputs */}
        {data.outputs.length > 0 && (
          <div className="space-y-1">
            <div className="text-xs font-semibold text-green-600 dark:text-green-400">Outputs</div>
            <div className="space-y-0.5">
              {data.outputs.slice(0, 3).map((output, idx) => (
                <div key={idx} className="flex items-center gap-1 text-xs">
                  <span className="font-mono text-foreground">{output.name}</span>
                  <span className="text-muted-foreground">:</span>
                  <span className="text-green-600 dark:text-green-400">{output.type}</span>
                </div>
              ))}
              {data.outputs.length > 3 && (
                <div className="text-xs text-muted-foreground">
                  +{data.outputs.length - 3} more...
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      <Handle type="source" position={Position.Bottom} className="!w-3 !h-3 !bg-primary" />
    </div>
  );
}

const nodeTypes: NodeTypes = {
  topology: TopologyNode,
};

// 格式化显示值（用于默认值和简单示例）
function formatValue(value: any, maxLength: number = 100): React.ReactNode {
  if (value === null || value === undefined) {
    return <span className="text-muted-foreground italic">null</span>;
  }
  
  if (typeof value === 'object') {
    // 对于对象，显示结构预览
    if (Array.isArray(value)) {
      return (
        <span className="text-muted-foreground">
          <span className="font-mono">array</span>
          <span className="text-xs">({value.length} items)</span>
        </span>
      );
    }
    // 对象类型，显示键的数量和主要键
    const keys = Object.keys(value);
    const preview = keys.slice(0, 3).join(', ');
    return (
      <span className="text-muted-foreground">
        <span className="font-mono">object</span>
        <span className="text-xs ml-1">
          ({keys.length} {keys.length === 1 ? 'key' : 'keys'}: {preview}
          {keys.length > 3 ? '...' : ''})
        </span>
      </span>
    );
  }
  
  const str = String(value);
  if (str.length > maxLength) {
    return (
      <span className="font-mono">
        {str.substring(0, maxLength)}...
      </span>
    );
  }
  return <span className="font-mono">{str}</span>;
}

// 节点详情面板
function IOFieldCard({ field, direction }: { field: any; direction: 'input' | 'output' }) {
  const [showExampleViewer, setShowExampleViewer] = useState(false);
  const [showDefaultViewer, setShowDefaultViewer] = useState(false);
  
  // 检查是否有复杂的 object 类型示例
  const hasComplexExamples = field.examples && field.examples.some((ex: any) => 
    typeof ex === 'object' && ex !== null && !Array.isArray(ex) && Object.keys(ex).length > 0
  );
  
  // 检查默认值是否是复杂对象
  const isComplexDefault = field.defaultValue !== undefined && 
    typeof field.defaultValue === 'object' && 
    field.defaultValue !== null && 
    !Array.isArray(field.defaultValue) && 
    Object.keys(field.defaultValue).length > 0;
  
  // 检查是否是 object 类型
  const isObjectType = field.type === 'object' || field.type?.startsWith('object') || 
    (typeof field.type === 'string' && field.type.toLowerCase().includes('object'));

  return (
    <div className="border rounded-lg p-2 bg-muted/40">
      <div className="flex items-center justify-between text-sm">
        <div className="font-mono">{field.name}</div>
        <Badge variant={direction === 'input' ? 'outline' : 'secondary'} className="text-2xs">
          {field.type}
        </Badge>
      </div>
      <div className="text-xs text-muted-foreground mt-1">
        {field.description || '无描述'}
      </div>
      <div className="flex items-center gap-2 mt-1 text-xs flex-wrap">
        <span className="text-muted-foreground">必填:</span>
        {field.required ? <Badge variant="destructive">是</Badge> : <Badge variant="outline">否</Badge>}
        {field.defaultValue !== undefined && (
          <div className="flex items-center gap-1">
            <span className="text-muted-foreground">默认:</span>
            {isComplexDefault ? (
              <div className="flex items-center gap-1">
                {formatValue(field.defaultValue)}
                <Button
                  variant="ghost"
                  size="sm"
                  className="h-5 px-1 text-xs"
                  onClick={() => setShowDefaultViewer(true)}
                >
                  查看
                </Button>
              </div>
            ) : (
              formatValue(field.defaultValue, 50)
            )}
          </div>
        )}
      </div>
      {field.examples && field.examples.length > 0 && (
        <div className="text-xs text-muted-foreground mt-2">
          <div className="font-semibold mb-1">示例:</div>
          {hasComplexExamples ? (
            <div className="space-y-1">
              {field.examples.map((ex: any, idx: number) => (
                <div key={idx} className="flex items-start gap-1">
                  {typeof ex === 'object' && ex !== null && !Array.isArray(ex) ? (
                    <>
                      {formatValue(ex)}
                      <Button
                        variant="ghost"
                        size="sm"
                        className="h-5 px-1 text-xs"
                        onClick={() => setShowExampleViewer(true)}
                      >
                        查看
                      </Button>
                    </>
                  ) : (
                    <span className="font-mono">
                      {typeof ex === 'object' ? JSON.stringify(ex) : String(ex)}
                    </span>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <div className="space-y-0.5">
              {field.examples.map((ex: any, idx: number) => (
                <div key={idx} className="font-mono">
                  {idx > 0 && ', '}
                  {typeof ex === 'object' ? JSON.stringify(ex) : String(ex)}
                </div>
              ))}
            </div>
          )}
        </div>
      )}
      
      {/* 对象类型结构提示 */}
      {isObjectType && !field.examples && (
        <div className="text-xs text-muted-foreground mt-2 italic">
          对象类型，结构请查看 Schema
        </div>
      )}
      
      {/* 示例查看器对话框 */}
      {hasComplexExamples && (
        <Dialog open={showExampleViewer} onOpenChange={setShowExampleViewer}>
          <DialogContent className="max-w-2xl max-h-[80vh] overflow-y-auto">
            <DialogHeader>
              <DialogTitle>字段示例: {field.name}</DialogTitle>
            </DialogHeader>
            <div className="space-y-4">
              {field.examples.map((ex: any, idx: number) => (
                <div key={idx}>
                  <div className="text-sm font-semibold mb-2">示例 {idx + 1}</div>
                  {typeof ex === 'object' && ex !== null ? (
                    <div className="border rounded-lg p-2 bg-muted/20">
                      <JsonViewer data={ex} />
                    </div>
                  ) : (
                    <div className="font-mono text-sm">{String(ex)}</div>
                  )}
                </div>
              ))}
            </div>
          </DialogContent>
        </Dialog>
      )}
      
      {/* 默认值查看器对话框 */}
      {isComplexDefault && (
        <Dialog open={showDefaultViewer} onOpenChange={setShowDefaultViewer}>
          <DialogContent className="max-w-2xl max-h-[80vh] overflow-y-auto">
            <DialogHeader>
              <DialogTitle>默认值: {field.name}</DialogTitle>
            </DialogHeader>
            <div className="border rounded-lg p-2 bg-muted/20">
              <JsonViewer data={field.defaultValue} />
            </div>
          </DialogContent>
        </Dialog>
      )}
    </div>
  );
}

function SchemaCard({ title, schema }: { title: string; schema: any }) {
  if (!schema || !schema.properties) return null;
  return (
    <div className="space-y-2">
      <div className="text-sm font-semibold">{title}</div>
      <pre className="text-xs bg-muted/60 border rounded-lg p-3 overflow-auto max-h-64 whitespace-pre-wrap">
        {JSON.stringify(schema, null, 2)}
      </pre>
    </div>
  );
}

// 解析 JSON Schema 为字段数组
function parseSchemaToFields(schema: any): Array<{
  name: string;
  type: string;
  required: boolean;
  defaultValue?: any;
  description?: string;
  examples?: any[];
}> {
  if (!schema || !schema.properties || typeof schema.properties !== 'object') {
    return [];
  }

  const requiredFields = Array.isArray(schema.required) ? new Set(schema.required) : new Set();
  const fields: Array<{
    name: string;
    type: string;
    required: boolean;
    defaultValue?: any;
    description?: string;
    examples?: any[];
  }> = [];

  Object.entries(schema.properties).forEach(([fieldName, fieldDef]: [string, any]) => {
    if (!fieldDef || typeof fieldDef !== 'object') return;

    // 提取类型
    let fieldType = 'unknown';
    if (fieldDef.type) {
      fieldType = fieldDef.type;
      // 处理数组类型
      if (fieldType === 'array' && fieldDef.items) {
        const itemsType = typeof fieldDef.items === 'object' && fieldDef.items.type
          ? fieldDef.items.type
          : 'any';
        fieldType = `array<${itemsType}>`;
      }
    } else if (fieldDef.anyOf || fieldDef.oneOf) {
      // 处理联合类型
      const types = (fieldDef.anyOf || fieldDef.oneOf || [])
        .map((t: any) => t?.type)
        .filter(Boolean);
      fieldType = types.length > 0 ? types.join(' | ') : 'any';
    }

    // 提取示例
    let examples: any[] | undefined;
    if (fieldDef.examples && Array.isArray(fieldDef.examples)) {
      examples = fieldDef.examples;
    } else if (fieldDef.example !== undefined) {
      examples = [fieldDef.example];
    } else if (fieldDef.enum && Array.isArray(fieldDef.enum)) {
      examples = fieldDef.enum;
    }

    fields.push({
      name: fieldName,
      type: fieldType,
      required: requiredFields.has(fieldName),
      defaultValue: fieldDef.default,
      description: fieldDef.description,
      examples,
    });
  });

  return fields;
}

function NodeDetailPanel({
  node,
  onConfigure,
  onViewPrompt,
  globalInputSchema,
  globalOutputSchema,
}: {
  node: TopologyNodeData | null;
  onConfigure?: (node: TopologyNodeData) => void;
  onViewPrompt?: (node: TopologyNodeData) => void;
  globalInputSchema?: any;
  globalOutputSchema?: any;
}) {
  if (!node) {
    return (
      <Card>
        <CardContent className="py-8 text-center text-muted-foreground text-sm">
          点击节点查看详细信息
        </CardContent>
      </Card>
    );
  }

  const isLLMNode = node.nodeType.toUpperCase() === 'LLM' || node.nodeType === 'llm_call' || node.nodeType === 'llm_node';
  const isStartNode = node.nodeKey === '__start__' || node.nodeKey === 'START';
  const isEndNode = node.nodeKey === '__end__' || node.nodeKey === 'END';
  const hasConfig = node.configuration && node.nodeId;

  // 开始节点：展示全局输入 schema
  if (isStartNode) {
    const inputFields = parseSchemaToFields(globalInputSchema);
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">开始节点</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <SchemaCard title="全局输入 Schema" schema={globalInputSchema} />
          {inputFields.length > 0 && (
            <div>
              <div className="text-sm font-semibold mb-2 text-blue-600 dark:text-blue-400">
                输入字段 ({inputFields.length})
              </div>
              <div className="space-y-2">
                {inputFields.map((field, idx) => (
                  <IOFieldCard key={idx} field={field} direction="input" />
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    );
  }

  // 结束节点：展示全局输出 schema
  if (isEndNode) {
    const outputFields = parseSchemaToFields(globalOutputSchema);
    return (
      <Card>
        <CardHeader>
          <CardTitle className="text-lg">结束节点</CardTitle>
        </CardHeader>
        <CardContent className="space-y-4">
          <SchemaCard title="全局输出 Schema" schema={globalOutputSchema} />
          {outputFields.length > 0 && (
            <div>
              <div className="text-sm font-semibold mb-2 text-green-600 dark:text-green-400">
                输出字段 ({outputFields.length})
              </div>
              <div className="space-y-2">
                {outputFields.map((field, idx) => (
                  <IOFieldCard key={idx} field={field} direction="output" />
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>
    );
  }

  return (
    <Card>
      <CardHeader>
        <div className="flex items-center justify-between">
          <CardTitle className="text-lg">节点详情: {node.label}</CardTitle>
          <div className="flex items-center gap-2">
            {isLLMNode && node.prompts && (
              <Button variant="secondary" size="sm" onClick={() => onViewPrompt?.(node)}>
                查看 Prompt
              </Button>
            )}
            {isLLMNode && node.nodeId && (
              <Button variant="outline" size="sm" onClick={() => onConfigure?.(node)}>
                配置 LLM
              </Button>
            )}
          </div>
        </div>
      </CardHeader>
      <CardContent className="space-y-4">
        <div>
          <div className="text-sm font-semibold mb-2">节点类型</div>
          <Badge variant="secondary">{node.nodeType}</Badge>
        </div>
        
        {node.description && (
          <div>
            <div className="text-sm font-semibold mb-2">描述</div>
            <div className="text-sm text-muted-foreground">{node.description}</div>
          </div>
        )}

        {/* LLM 配置显示 */}
        {isLLMNode && hasConfig && (
          <div>
            <div className="text-sm font-semibold mb-2">LLM 配置</div>
            <div className="space-y-1 border rounded-lg p-3 bg-purple-50 dark:bg-purple-950">
              {node.configuration?.model_alias && (
                <div className="text-sm">
                  <span className="text-muted-foreground">模型:</span>{' '}
                  <span className="font-mono">{node.configuration.model_alias}</span>
                </div>
              )}
              {node.configuration?.temperature !== null && node.configuration?.temperature !== undefined && (
                <div className="text-sm">
                  <span className="text-muted-foreground">Temperature:</span>{' '}
                  <span className="font-mono">{node.configuration.temperature}</span>
                </div>
              )}
              {node.configuration?.max_tokens && (
                <div className="text-sm">
                  <span className="text-muted-foreground">Max Tokens:</span>{' '}
                  <span className="font-mono">{node.configuration.max_tokens}</span>
                </div>
              )}
              {node.configuration?.enabled === false && (
                <Badge variant="destructive" className="text-xs">已禁用</Badge>
              )}
            </div>
          </div>
        )}

        {node.inputs.length > 0 && (
          <div>
            <div className="text-sm font-semibold mb-2 text-blue-600 dark:text-blue-400">
              输入 ({node.inputs.length})
            </div>
            <div className="space-y-2">
              {node.inputs.map((input, idx) => (
                <IOFieldCard key={idx} field={input} direction="input" />
              ))}
              {node.inputs.length === 0 && (
                <div className="text-sm text-muted-foreground">无输入参数</div>
              )}
            </div>
          </div>
        )}

        {node.outputs.length > 0 && (
          <div>
            <div className="text-sm font-semibold mb-2 text-green-600 dark:text-green-400">
              输出 ({node.outputs.length})
            </div>
            <div className="space-y-2">
              {node.outputs.map((output, idx) => (
                <IOFieldCard key={idx} field={output} direction="output" />
              ))}
              {node.outputs.length === 0 && (
                <div className="text-sm text-muted-foreground">无输出参数</div>
              )}
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}

function PromptDialog({ node, open, onOpenChange }: { node: TopologyNodeData | null; open: boolean; onOpenChange: (v: boolean) => void }) {
  const renderWithHighlight = (text?: string) => {
    if (!text) return '未提供';
    const parts = text.split(/(\{\{[^}]+\}\})/g);
    return parts.map((part, idx) =>
      part.startsWith('{{') && part.endsWith('}}') ? (
        <Badge key={idx} variant="outline" className="mx-0.5">
          {part}
        </Badge>
      ) : (
        <span key={idx}>{part}</span>
      )
    );
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl">
        <DialogHeader>
          <DialogTitle>节点 Prompt: {node?.label}</DialogTitle>
        </DialogHeader>
        {node?.prompts ? (
          <div className="max-h-[70vh] overflow-y-auto">
            <div className="space-y-4">
              <div>
                <div className="text-sm font-semibold mb-1">System</div>
                <pre className="text-xs bg-muted/50 p-3 rounded border whitespace-pre-wrap">
                  {renderWithHighlight(node.prompts.system)}
                </pre>
              </div>
              <div>
                <div className="text-sm font-semibold mb-1">User</div>
                <pre className="text-xs bg-muted/50 p-3 rounded border whitespace-pre-wrap">
                  {renderWithHighlight(node.prompts.user)}
                </pre>
              </div>
              {node.prompts.assistant && (
                <div>
                  <div className="text-sm font-semibold mb-1">Assistant</div>
                  <pre className="text-xs bg-muted/50 p-3 rounded border whitespace-pre-wrap">
                    {renderWithHighlight(node.prompts.assistant)}
                  </pre>
                </div>
              )}
              {node.prompts.variables && node.prompts.variables.length > 0 && (
                <div>
                  <div className="text-sm font-semibold mb-1">变量</div>
                  <div className="flex flex-wrap gap-2">
                    {node.prompts.variables.map((v, idx) => (
                      <Badge key={idx} variant="outline">{v}</Badge>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        ) : (
          <div className="text-sm text-muted-foreground">未找到 Prompt 配置</div>
        )}
      </DialogContent>
    </Dialog>
  );
}

export function AtomicAgentTopologyViewer({
  topologyJson,
  nodes = [],
  edges = [],
  className = '',
  height = '600px',
  globalInputSchema,
  globalOutputSchema,
}: AtomicAgentTopologyViewerProps) {
  const [selectedNodeKey, setSelectedNodeKey] = useState<string | null>(null);
  const [configDialogOpen, setConfigDialogOpen] = useState(false);
  const [configuringNode, setConfiguringNode] = useState<TopologyNodeData | null>(null);
  const [configForm, setConfigForm] = useState<{
    model_alias?: string;
    temperature?: number;
    max_tokens?: number;
    top_p?: number;
    enabled?: boolean;
  }>({});
  const [loading, setLoading] = useState(false);
  const [promptDialogOpen, setPromptDialogOpen] = useState(false);
  const [promptNode, setPromptNode] = useState<TopologyNodeData | null>(null);

  const { flowNodes, flowEdges, nodeMap } = useMemo(() => {
    const flowNodes: Node<TopologyNodeData>[] = [];
    const flowEdges: Edge[] = [];
    const nodeMap = new Map<string, TopologyNodeData>();

    // 从 nodes 数组构建节点映射
    const dbNodeMap = new Map<string, any>();
    nodes.forEach((node) => {
      dbNodeMap.set(node.node_key, node);
    });

    // 优先从 topologyJson 读取 nodes，如果没有则使用传入的 nodes
    let topologyNodes = nodes;
    
    if (topologyJson && topologyJson.nodes && Array.isArray(topologyJson.nodes)) {
      topologyNodes = topologyJson.nodes.map((n: any) => {
        const nodeKey = n.id || n.node_key || n.name;
        const existing = dbNodeMap.get(nodeKey);
        return existing || {
          node_key: nodeKey,
          node_type: n.type || 'LLM',
          name: n.label || n.name || nodeKey,
          inputs: [],
          outputs: [],
        };
      });
    }
    
    // 合并 edges：优先使用传入的 edges（来自数据库），如果没有则使用 topologyJson.edges
    let topologyEdges: Array<{source_node: string; target_node: string; edge_type?: string; condition_expr?: string | null}> = [];
    
    // 首先尝试使用传入的 edges（来自数据库，最准确）
    if (edges && edges.length > 0) {
      topologyEdges = edges.map((e) => ({
        source_node: e.source_node,
        target_node: e.target_node,
        edge_type: e.edge_type,
        condition_expr: e.condition_expr,
      }));
    }
    
    // 如果传入的 edges 为空，尝试从 topologyJson 获取
    if (topologyEdges.length === 0) {
      if (topologyJson && topologyJson.edges && Array.isArray(topologyJson.edges)) {
        topologyEdges = topologyJson.edges.map((e: any) => ({
          source_node: e.from || e.source || e.source_node,
          target_node: e.to || e.target || e.target_node,
          edge_type: e.type || e.edge_type,
          condition_expr: e.condition || e.condition_expr,
        }));
      }
    }
    
    // 如果 topologyJson.edges 只有 START->END，但 nodes 中有多个节点，说明边数据不完整
    // 此时需要从节点推断边（线性连接）
    const nodeKeys = topologyNodes.map((n) => n.node_key);
    const hasOnlyStartEndEdge = topologyEdges.length === 1 && 
      (topologyEdges[0].source_node === 'START' || topologyEdges[0].source_node === '__start__') &&
      (topologyEdges[0].target_node === 'END' || topologyEdges[0].target_node === '__end__');
    
    if (hasOnlyStartEndEdge && nodeKeys.length > 0) {
      // 重新构建边：START -> node1 -> node2 -> ... -> END
      topologyEdges = [];
      // START -> 第一个节点
      topologyEdges.push({
        source_node: 'START',
        target_node: nodeKeys[0],
        edge_type: 'default',
      });
      // 中间节点之间的连接
      for (let i = 0; i < nodeKeys.length - 1; i++) {
        topologyEdges.push({
          source_node: nodeKeys[i],
          target_node: nodeKeys[i + 1],
          edge_type: 'default',
        });
      }
      // 最后一个节点 -> END
      topologyEdges.push({
        source_node: nodeKeys[nodeKeys.length - 1],
        target_node: 'END',
        edge_type: 'default',
      });
    } else if (topologyEdges.length === 0 && nodeKeys.length > 1) {
      // 如果完全没有边，但有多个节点，创建线性连接
      topologyEdges = [];
      // START -> 第一个节点
      topologyEdges.push({
        source_node: 'START',
        target_node: nodeKeys[0],
        edge_type: 'default',
      });
      // 中间节点之间的连接
      for (let i = 0; i < nodeKeys.length - 1; i++) {
        topologyEdges.push({
          source_node: nodeKeys[i],
          target_node: nodeKeys[i + 1],
          edge_type: 'default',
        });
      }
      // 最后一个节点 -> END
      topologyEdges.push({
        source_node: nodeKeys[nodeKeys.length - 1],
        target_node: 'END',
        edge_type: 'default',
      });
    }

    // 收集所有节点键（包括 __start__ 和 __end__）
    const allNodeKeys = new Set<string>();
    topologyNodes.forEach((n) => allNodeKeys.add(n.node_key));
    topologyEdges.forEach((e) => {
      allNodeKeys.add(e.source_node);
      allNodeKeys.add(e.target_node);
    });

    // 为 __start__ 和 __end__ 创建特殊节点
    if (allNodeKeys.has('__start__') || allNodeKeys.has('START')) {
      const startKey = allNodeKeys.has('__start__') ? '__start__' : 'START';
      if (!topologyNodes.find((n) => n.node_key === startKey)) {
        topologyNodes.unshift({
          node_key: startKey,
          node_type: 'START',
          name: '开始',
          description: '流程开始节点',
          inputs: [],
          outputs: [],
        });
      }
    }
    
    if (allNodeKeys.has('__end__') || allNodeKeys.has('END')) {
      const endKey = allNodeKeys.has('__end__') ? '__end__' : 'END';
      if (!topologyNodes.find((n) => n.node_key === endKey)) {
        topologyNodes.push({
          node_key: endKey,
          node_type: 'END',
          name: '结束',
          description: '流程结束节点',
          inputs: [],
          outputs: [],
        });
      }
    }

    // 使用层次布局算法（从左到右）
    const nodePositions = new Map<string, { x: number; y: number }>();
    const nodeLevels = new Map<string, number>();
    const visited = new Set<string>();

    // BFS 计算节点层级
    const calculateLevels = () => {
      const queue: Array<{ key: string; level: number }> = [];
      
      // 找到所有起始节点（没有入边的节点）
      const hasIncoming = new Set<string>();
      topologyEdges.forEach((e) => hasIncoming.add(e.target_node));
      
      allNodeKeys.forEach((key) => {
        if (!hasIncoming.has(key) || key === '__start__' || key === 'START') {
          queue.push({ key, level: 0 });
          nodeLevels.set(key, 0);
          visited.add(key);
        }
      });

      while (queue.length > 0) {
        const { key, level } = queue.shift()!;
        
        topologyEdges
          .filter((e) => e.source_node === key)
          .forEach((e) => {
            if (!visited.has(e.target_node)) {
              const nextLevel = level + 1;
              nodeLevels.set(e.target_node, nextLevel);
              visited.add(e.target_node);
              queue.push({ key: e.target_node, level: nextLevel });
            } else {
              // 如果已访问，取较大层级（处理循环）
              const currentLevel = nodeLevels.get(e.target_node) || 0;
              nodeLevels.set(e.target_node, Math.max(currentLevel, level + 1));
            }
          });
      }
    };

    calculateLevels();

    // 按层级分组节点
    const nodesByLevel = new Map<number, string[]>();
    allNodeKeys.forEach((key) => {
      const level = nodeLevels.get(key) || 0;
      if (!nodesByLevel.has(level)) {
        nodesByLevel.set(level, []);
      }
      nodesByLevel.get(level)!.push(key);
    });

    // 计算位置
    const maxLevel = Math.max(...Array.from(nodesByLevel.keys()));
    const horizontalSpacing = 300;
    const verticalSpacing = 150;

    nodesByLevel.forEach((nodeKeys, level) => {
      nodeKeys.forEach((key, idx) => {
        const x = 100 + level * horizontalSpacing;
        const y = 100 + idx * verticalSpacing;
        nodePositions.set(key, { x, y });
      });
    });

    // 构建 React Flow 节点
    topologyNodes.forEach((node) => {
      const pos = nodePositions.get(node.node_key) || { x: 100, y: 100 };
      const isSpecial = node.node_key === '__start__' || node.node_key === '__end__' || 
                       node.node_key === 'START' || node.node_key === 'END';
      
      // 构建节点数据，包含 nodeId 和 configuration
      const promptsObj: any = node.prompts && node.prompts.length > 0 ? {
        system: node.prompts.find((p: any) => p.prompt_type === 'system')?.content,
        user: node.prompts.find((p: any) => p.prompt_type === 'user')?.content,
        assistant: node.prompts.find((p: any) => p.prompt_type === 'assistant')?.content,
        variables: node.prompts.find((p: any) => p.variables)?.variables || [],
      } : undefined;

      const nodeData: TopologyNodeData = {
        label: node.name || node.node_key,
        nodeKey: node.node_key,
        nodeId: node.id, // UUID from database
        nodeType: node.node_type || 'LLM',
        inputs: (node.inputs || []).map((io: any) => ({
          name: io.field_name,
          type: io.field_type || 'string',
          required: io.is_required || false,
          defaultValue: io.default_value,
          description: io.description || undefined,
          examples: Array.isArray(io.examples) 
            ? io.examples 
            : (io.examples && typeof io.examples === 'object' ? Object.values(io.examples) : []),
        })),
        outputs: (node.outputs || []).map((io: any) => ({
          name: io.field_name,
          type: io.field_type || 'string',
          required: io.is_required || false,
          description: io.description || undefined,
          examples: Array.isArray(io.examples) 
            ? io.examples 
            : (io.examples && typeof io.examples === 'object' ? Object.values(io.examples) : []),
        })),
        description: node.description || undefined,
        isSpecial,
        configuration: node.configuration || null,
        prompts: promptsObj,
      };
      
      nodeMap.set(node.node_key, nodeData);

      flowNodes.push({
        id: node.node_key,
        type: 'topology',
        position: pos,
        data: nodeData,
      });
    });

    // 构建 React Flow 边
    topologyEdges.forEach((edge) => {
      const sourcePos = nodePositions.get(edge.source_node);
      const targetPos = nodePositions.get(edge.target_node);
      
      if (sourcePos && targetPos) {
        flowEdges.push({
          id: `edge-${edge.source_node}-${edge.target_node}`,
          source: edge.source_node,
          target: edge.target_node,
          type: 'smoothstep',
          markerEnd: {
            type: MarkerType.ArrowClosed,
            color: '#3b82f6',
          },
          style: { stroke: '#3b82f6', strokeWidth: 2 },
          label: edge.condition_expr || edge.edge_type || '',
          labelStyle: { fill: '#3b82f6', fontWeight: 600, fontSize: 10 },
        });
      }
    });

    return { flowNodes, flowEdges, nodeMap };
  }, [topologyJson, nodes, edges]);

  const selectedNode = selectedNodeKey ? nodeMap.get(selectedNodeKey) || null : null;

  const onNodeClick = useCallback((_event: React.MouseEvent, node: Node<TopologyNodeData>) => {
    setSelectedNodeKey(node.id);
  }, []);

  const onPaneClick = useCallback(() => {
    setSelectedNodeKey(null);
  }, []);

  const handleViewPrompt = useCallback((node: TopologyNodeData) => {
    setPromptNode(node);
    setPromptDialogOpen(true);
  }, []);

  const handleConfigure = useCallback(async (node: TopologyNodeData) => {
    if (!node.nodeId) {
      showErrorToast(new Error('节点 ID 不存在，无法配置'), '配置失败');
      return;
    }

    setConfiguringNode(node);
    setConfigDialogOpen(true);
    setLoading(true);

    try {
      // 获取现有配置
      const existingConfig = await getNodeConfiguration(node.nodeId);
      setConfigForm({
        model_alias: existingConfig.model_alias || '',
        temperature: existingConfig.temperature ?? 0.7,
        max_tokens: existingConfig.max_tokens ?? 2000,
        top_p: existingConfig.top_p ?? 1.0,
        enabled: existingConfig.enabled ?? true,
      });
    } catch (err: any) {
      // 如果配置不存在，使用默认值
      setConfigForm({
        model_alias: node.configuration?.model_alias || '',
        temperature: node.configuration?.temperature ?? 0.7,
        max_tokens: node.configuration?.max_tokens ?? 2000,
        top_p: node.configuration?.top_p ?? 1.0,
        enabled: node.configuration?.enabled ?? true,
      });
    } finally {
      setLoading(false);
    }
  }, []);

  const handleSaveConfig = useCallback(async () => {
    if (!configuringNode?.nodeId) {
      showErrorToast(new Error('节点 ID 不存在'), '保存失败');
      return;
    }

    setLoading(true);
    try {
      await updateNodeConfiguration(configuringNode.nodeId, configForm);
      showSuccessToast('配置已保存');
      setConfigDialogOpen(false);
      // 刷新页面数据（由父组件处理）
      window.location.reload();
    } catch (err: any) {
      showErrorToast(err, '保存配置失败');
    } finally {
      setLoading(false);
    }
  }, [configuringNode, configForm]);

  if (flowNodes.length === 0) {
    return (
      <div className={`flex items-center justify-center border rounded-lg ${className}`} style={{ height }}>
        <div className="text-muted-foreground text-sm">暂无拓扑数据</div>
      </div>
    );
  }

  return (
    <div className={`grid grid-cols-1 xl:grid-cols-3 gap-4 ${className}`}>
      {/* 拓扑图 */}
      <div className="xl:col-span-2">
        <div className="border rounded-lg bg-background" style={{ height }}>
          <ReactFlow
            nodes={flowNodes}
            edges={flowEdges}
            nodeTypes={nodeTypes}
            onNodeClick={onNodeClick}
            onPaneClick={onPaneClick}
            fitView
            fitViewOptions={{ padding: 0.2, duration: 300 }}
            minZoom={0.1}
            maxZoom={2}
            defaultEdgeOptions={{
              type: 'smoothstep',
              animated: true,
            }}
          >
            <Background gap={16} size={1} className="opacity-20" />
            <Controls className="dark:[&_button]:bg-card dark:[&_button]:text-foreground dark:[&_button]:border-border" />
          </ReactFlow>
        </div>
      </div>

      {/* 节点详情面板 */}
      <div className="xl:col-span-1">
        <NodeDetailPanel
          node={selectedNode}
          onConfigure={handleConfigure}
          onViewPrompt={handleViewPrompt}
          globalInputSchema={globalInputSchema}
          globalOutputSchema={globalOutputSchema}
        />
      </div>

      {/* LLM 配置对话框 */}
      <Dialog open={configDialogOpen} onOpenChange={setConfigDialogOpen}>
        <DialogContent className="max-w-md">
          <DialogHeader>
            <DialogTitle>配置 LLM 节点: {configuringNode?.label}</DialogTitle>
          </DialogHeader>
          {loading ? (
            <div className="py-8 text-center text-muted-foreground text-sm">加载中...</div>
          ) : (
            <div className="space-y-4 py-4">
              <div>
                <Label htmlFor="model_alias">模型别名</Label>
                <Input
                  id="model_alias"
                  value={configForm.model_alias || ''}
                  onChange={(e) => setConfigForm({ ...configForm, model_alias: e.target.value })}
                  placeholder="如: gpt-4o-mini, balanced, creative"
                />
              </div>
              <div>
                <Label htmlFor="temperature">Temperature</Label>
                <Input
                  id="temperature"
                  type="number"
                  step="0.1"
                  min="0"
                  max="2"
                  value={configForm.temperature ?? 0.7}
                  onChange={(e) =>
                    setConfigForm({ ...configForm, temperature: parseFloat(e.target.value) || 0.7 })
                  }
                />
              </div>
              <div>
                <Label htmlFor="max_tokens">Max Tokens</Label>
                <Input
                  id="max_tokens"
                  type="number"
                  min="1"
                  value={configForm.max_tokens ?? 2000}
                  onChange={(e) =>
                    setConfigForm({ ...configForm, max_tokens: parseInt(e.target.value) || 2000 })
                  }
                />
              </div>
              <div>
                <Label htmlFor="top_p">Top P</Label>
                <Input
                  id="top_p"
                  type="number"
                  step="0.1"
                  min="0"
                  max="1"
                  value={configForm.top_p ?? 1.0}
                  onChange={(e) =>
                    setConfigForm({ ...configForm, top_p: parseFloat(e.target.value) || 1.0 })
                  }
                />
              </div>
              <div className="flex items-center justify-between">
                <Label htmlFor="enabled">启用</Label>
                <Switch
                  id="enabled"
                  checked={configForm.enabled ?? true}
                  onCheckedChange={(checked) => setConfigForm({ ...configForm, enabled: checked })}
                />
              </div>
            </div>
          )}
          <DialogFooter>
            <Button variant="outline" onClick={() => setConfigDialogOpen(false)} disabled={loading}>
              取消
            </Button>
            <Button onClick={handleSaveConfig} disabled={loading}>
              {loading ? '保存中...' : '保存'}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>

      {/* Prompt 查看对话框 */}
      <PromptDialog
        node={promptNode}
        open={promptDialogOpen}
        onOpenChange={setPromptDialogOpen}
      />
    </div>
  );
}
