# 节点详情面板改进实现文档

> 版本: v1.0
> 日期: 2025-12-09
> 优先级: P0
> 关联需求: atomic-agents-meta-agent-improvements.md

---

## 1. 目标

改进节点拓扑图的节点详情面板，使其显示完整的输入输出参数信息，包括：
1. 显示所有参数（不再限制只显示前3个）
2. 显示参数详细信息（类型、必填、默认值、描述、示例）
3. 开始/结束节点显示全局输入/输出 Schema
4. 添加「查看 Prompt」功能

---

## 2. 当前实现分析

### 2.1 当前代码位置

**文件**: `zijin-frontend/src/components/features/AtomicAgentTopologyViewer.tsx`

### 2.2 当前数据结构

```typescript
// 第 40-52 行
interface AtomicAgentTopologyViewerProps {
  nodes?: Array<{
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
      // 缺少 examples 字段
    }>;
    outputs?: Array<{...}>;
    configuration?: {...};
  }>;
}
```

### 2.3 当前节点详情面板

```typescript
// 第 166-279 行
function NodeDetailPanel({ node, onConfigure }) {
  // 只显示基本信息
  // 输入输出只显示 name 和 type
  // 缺少：default_value, description, examples
}
```

### 2.4 问题

| 问题 | 说明 |
|------|------|
| 参数信息不完整 | 只显示 name 和 type，缺少 default_value, description, examples |
| 节点卡片只显示前3个参数 | 第 118-130 行限制了显示数量 |
| 开始/结束节点无详情 | 点击后只显示基本信息 |
| 无 Prompt 查看功能 | LLM 节点无法查看 Prompt 配置 |

---

## 3. 改进方案

### 3.1 扩展数据结构

```typescript
// 扩展 inputs/outputs 的类型定义
interface NodeIOField {
  field_name: string;
  field_type: string;
  is_required?: boolean;
  default_value?: any;
  description?: string | null;
  examples?: any[];  // 新增
}

// 扩展 TopologyNodeData
interface TopologyNodeData {
  label: string;
  nodeKey: string;
  nodeId?: string;
  nodeType: string;
  inputs: Array<{
    name: string;
    type: string;
    required: boolean;
    defaultValue?: any;      // 新增
    description?: string;    // 新增
    examples?: any[];        // 新增
  }>;
  outputs: Array<{
    name: string;
    type: string;
    required: boolean;
    description?: string;    // 新增
    examples?: any[];        // 新增
  }>;
  description?: string;
  isSpecial?: boolean;
  configuration?: {...};
  prompts?: {               // 新增：Prompt 配置
    system?: string;
    user?: string;
  };
  globalInputSchema?: object;   // 新增：全局输入 Schema（开始节点）
  globalOutputSchema?: object;  // 新增：全局输出 Schema（结束节点）
}
```

### 3.2 改进后的节点详情面板

#### 3.2.1 普通节点详情面板

```tsx
function NodeDetailPanel({
  node,
  onConfigure,
  onViewPrompt,  // 新增：查看 Prompt 回调
}: {
  node: TopologyNodeData | null;
  onConfigure?: (node: TopologyNodeData) => void;
  onViewPrompt?: (node: TopologyNodeData) => void;
}) {
  const [expandedInputs, setExpandedInputs] = useState(true);
  const [expandedOutputs, setExpandedOutputs] = useState(true);

  if (!node) {
    return (
      <Card>
        <CardContent className="py-8 text-center text-muted-foreground text-sm">
          点击节点查看详细信息
        </CardContent>
      </Card>
    );
  }

  const isLLMNode = node.nodeType.toUpperCase() === 'LLM';
  const isStartNode = node.nodeKey === '__start__' || node.nodeKey === 'START';
  const isEndNode = node.nodeKey === '__end__' || node.nodeKey === 'END';

  // 开始节点显示全局输入
  if (isStartNode) {
    return <StartNodeDetailPanel node={node} />;
  }

  // 结束节点显示全局输出
  if (isEndNode) {
    return <EndNodeDetailPanel node={node} />;
  }

  return (
    <Card className="max-h-[600px] overflow-y-auto">
      <CardHeader className="pb-2">
        <div className="flex items-center justify-between">
          <CardTitle className="text-lg">{node.label}</CardTitle>
          <Badge variant="secondary">{node.nodeType}</Badge>
        </div>
        {node.description && (
          <p className="text-sm text-muted-foreground mt-1">{node.description}</p>
        )}
      </CardHeader>

      <CardContent className="space-y-4">
        {/* LLM 配置 */}
        {isLLMNode && node.configuration && (
          <LLMConfigSection
            configuration={node.configuration}
            onConfigure={() => onConfigure?.(node)}
            onViewPrompt={() => onViewPrompt?.(node)}
          />
        )}

        {/* 输入参数 */}
        <Collapsible open={expandedInputs} onOpenChange={setExpandedInputs}>
          <CollapsibleTrigger className="flex items-center justify-between w-full">
            <div className="text-sm font-semibold text-blue-600 dark:text-blue-400">
              输入参数 ({node.inputs.length})
            </div>
            <ChevronDown className={`h-4 w-4 transition-transform ${expandedInputs ? 'rotate-180' : ''}`} />
          </CollapsibleTrigger>
          <CollapsibleContent>
            <div className="mt-2 space-y-2">
              {node.inputs.map((input, idx) => (
                <IOFieldCard key={idx} field={input} direction="input" />
              ))}
              {node.inputs.length === 0 && (
                <div className="text-sm text-muted-foreground">无输入参数</div>
              )}
            </div>
          </CollapsibleContent>
        </Collapsible>

        {/* 输出参数 */}
        <Collapsible open={expandedOutputs} onOpenChange={setExpandedOutputs}>
          <CollapsibleTrigger className="flex items-center justify-between w-full">
            <div className="text-sm font-semibold text-green-600 dark:text-green-400">
              输出参数 ({node.outputs.length})
            </div>
            <ChevronDown className={`h-4 w-4 transition-transform ${expandedOutputs ? 'rotate-180' : ''}`} />
          </CollapsibleTrigger>
          <CollapsibleContent>
            <div className="mt-2 space-y-2">
              {node.outputs.map((output, idx) => (
                <IOFieldCard key={idx} field={output} direction="output" />
              ))}
              {node.outputs.length === 0 && (
                <div className="text-sm text-muted-foreground">无输出参数</div>
              )}
            </div>
          </CollapsibleContent>
        </Collapsible>
      </CardContent>
    </Card>
  );
}
```

#### 3.2.2 参数卡片组件

```tsx
interface IOField {
  name: string;
  type: string;
  required: boolean;
  defaultValue?: any;
  description?: string;
  examples?: any[];
}

function IOFieldCard({
  field,
  direction,
}: {
  field: IOField;
  direction: 'input' | 'output';
}) {
  const bgColor = direction === 'input'
    ? 'bg-blue-50 dark:bg-blue-950 border-blue-200 dark:border-blue-800'
    : 'bg-green-50 dark:bg-green-950 border-green-200 dark:border-green-800';

  return (
    <div className={`border rounded-lg p-3 ${bgColor}`}>
      {/* 字段名和类型 */}
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <span className="font-mono font-medium text-sm">{field.name}</span>
          <Badge variant="outline" className="text-xs">
            {field.type}
          </Badge>
        </div>
        {field.required && (
          <Badge variant="destructive" className="text-xs">必填</Badge>
        )}
        {!field.required && direction === 'input' && (
          <Badge variant="secondary" className="text-xs">可选</Badge>
        )}
      </div>

      {/* 描述 */}
      {field.description && (
        <p className="text-xs text-muted-foreground mt-1">{field.description}</p>
      )}

      {/* 默认值 */}
      {field.defaultValue !== undefined && field.defaultValue !== null && (
        <div className="mt-2 text-xs">
          <span className="text-muted-foreground">默认值: </span>
          <code className="bg-muted px-1 py-0.5 rounded">
            {typeof field.defaultValue === 'object'
              ? JSON.stringify(field.defaultValue)
              : String(field.defaultValue)}
          </code>
        </div>
      )}

      {/* 示例 */}
      {field.examples && field.examples.length > 0 && (
        <div className="mt-2 text-xs">
          <span className="text-muted-foreground">示例: </span>
          <div className="flex flex-wrap gap-1 mt-1">
            {field.examples.slice(0, 3).map((example, idx) => (
              <code key={idx} className="bg-muted px-1 py-0.5 rounded text-xs">
                {typeof example === 'object' ? JSON.stringify(example) : String(example)}
              </code>
            ))}
            {field.examples.length > 3 && (
              <span className="text-muted-foreground">+{field.examples.length - 3} more</span>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
```

#### 3.2.3 LLM 配置区域组件

```tsx
function LLMConfigSection({
  configuration,
  onConfigure,
  onViewPrompt,
}: {
  configuration: {
    model_alias?: string | null;
    temperature?: number | null;
    max_tokens?: number | null;
    top_p?: number | null;
    enabled?: boolean;
  };
  onConfigure?: () => void;
  onViewPrompt?: () => void;
}) {
  return (
    <div className="border rounded-lg p-3 bg-purple-50 dark:bg-purple-950 border-purple-200 dark:border-purple-800">
      <div className="flex items-center justify-between mb-2">
        <div className="text-sm font-semibold text-purple-600 dark:text-purple-400">
          LLM 配置
        </div>
        {configuration.enabled === false && (
          <Badge variant="destructive" className="text-xs">已禁用</Badge>
        )}
      </div>

      <div className="space-y-1 text-sm">
        {configuration.model_alias && (
          <div className="flex items-center gap-2">
            <span className="text-muted-foreground">模型:</span>
            <code className="bg-muted px-1 py-0.5 rounded text-xs">
              {configuration.model_alias}
            </code>
          </div>
        )}
        {configuration.temperature !== null && configuration.temperature !== undefined && (
          <div className="flex items-center gap-2">
            <span className="text-muted-foreground">Temperature:</span>
            <span className="font-mono">{configuration.temperature}</span>
          </div>
        )}
        {configuration.max_tokens && (
          <div className="flex items-center gap-2">
            <span className="text-muted-foreground">Max Tokens:</span>
            <span className="font-mono">{configuration.max_tokens}</span>
          </div>
        )}
        {configuration.top_p !== null && configuration.top_p !== undefined && (
          <div className="flex items-center gap-2">
            <span className="text-muted-foreground">Top P:</span>
            <span className="font-mono">{configuration.top_p}</span>
          </div>
        )}
      </div>

      <div className="flex gap-2 mt-3">
        <Button variant="outline" size="sm" onClick={onConfigure}>
          配置 LLM
        </Button>
        <Button variant="outline" size="sm" onClick={onViewPrompt}>
          查看 Prompt
        </Button>
      </div>
    </div>
  );
}
```

#### 3.2.4 开始节点详情面板

```tsx
function StartNodeDetailPanel({ node }: { node: TopologyNodeData }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg flex items-center gap-2">
          <PlayCircle className="h-5 w-5 text-green-500" />
          开始节点
        </CardTitle>
        <p className="text-sm text-muted-foreground">
          Agent 的入口点，定义全局输入参数
        </p>
      </CardHeader>

      <CardContent className="space-y-4">
        {/* 全局输入参数 */}
        <div>
          <div className="text-sm font-semibold text-blue-600 dark:text-blue-400 mb-2">
            全局输入参数
          </div>
          {node.inputs.length > 0 ? (
            <div className="space-y-2">
              {node.inputs.map((input, idx) => (
                <IOFieldCard key={idx} field={input} direction="input" />
              ))}
            </div>
          ) : (
            <div className="text-sm text-muted-foreground">
              无输入参数定义
            </div>
          )}
        </div>

        {/* JSON Schema */}
        {node.globalInputSchema && (
          <div>
            <div className="text-sm font-semibold mb-2">输入 Schema (JSON)</div>
            <div className="border rounded-lg p-3 bg-muted">
              <pre className="text-xs overflow-x-auto">
                {JSON.stringify(node.globalInputSchema, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
```

#### 3.2.5 结束节点详情面板

```tsx
function EndNodeDetailPanel({ node }: { node: TopologyNodeData }) {
  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-lg flex items-center gap-2">
          <StopCircle className="h-5 w-5 text-red-500" />
          结束节点
        </CardTitle>
        <p className="text-sm text-muted-foreground">
          Agent 的出口点，定义全局输出参数
        </p>
      </CardHeader>

      <CardContent className="space-y-4">
        {/* 全局输出参数 */}
        <div>
          <div className="text-sm font-semibold text-green-600 dark:text-green-400 mb-2">
            全局输出参数
          </div>
          {node.outputs.length > 0 ? (
            <div className="space-y-2">
              {node.outputs.map((output, idx) => (
                <IOFieldCard key={idx} field={output} direction="output" />
              ))}
            </div>
          ) : (
            <div className="text-sm text-muted-foreground">
              无输出参数定义
            </div>
          )}
        </div>

        {/* JSON Schema */}
        {node.globalOutputSchema && (
          <div>
            <div className="text-sm font-semibold mb-2">输出 Schema (JSON)</div>
            <div className="border rounded-lg p-3 bg-muted">
              <pre className="text-xs overflow-x-auto">
                {JSON.stringify(node.globalOutputSchema, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </CardContent>
    </Card>
  );
}
```

### 3.3 Prompt 查看对话框

```tsx
function PromptViewDialog({
  open,
  onOpenChange,
  node,
}: {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  node: TopologyNodeData | null;
}) {
  if (!node || !node.prompts) {
    return null;
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-w-2xl max-h-[80vh] overflow-y-auto">
        <DialogHeader>
          <DialogTitle>Prompt 配置: {node.label}</DialogTitle>
        </DialogHeader>

        <div className="space-y-4">
          {/* System Prompt */}
          {node.prompts.system && (
            <div>
              <div className="text-sm font-semibold mb-2 text-purple-600">
                System Prompt
              </div>
              <div className="border rounded-lg p-3 bg-purple-50 dark:bg-purple-950">
                <pre className="text-sm whitespace-pre-wrap">
                  {node.prompts.system}
                </pre>
              </div>
            </div>
          )}

          {/* User Prompt */}
          {node.prompts.user && (
            <div>
              <div className="text-sm font-semibold mb-2 text-blue-600">
                User Prompt
              </div>
              <div className="border rounded-lg p-3 bg-blue-50 dark:bg-blue-950">
                <pre className="text-sm whitespace-pre-wrap">
                  {node.prompts.user}
                </pre>
              </div>
              {/* 高亮变量 */}
              <div className="mt-2 text-xs text-muted-foreground">
                变量: {extractVariables(node.prompts.user).join(', ') || '无'}
              </div>
            </div>
          )}
        </div>

        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            关闭
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

// 提取 Prompt 中的变量
function extractVariables(template: string): string[] {
  const regex = /\{\{(\w+)\}\}/g;
  const variables: string[] = [];
  let match;
  while ((match = regex.exec(template)) !== null) {
    if (!variables.includes(match[1])) {
      variables.push(match[1]);
    }
  }
  return variables;
}
```

---

## 4. 数据获取改进

### 4.1 扩展 API 响应

**文件**: `zijin-backend/app/api/v1/endpoints/atomic_agents.py`

确保 `GET /atomic-agents/{key}` 返回完整的节点信息：

```python
# 返回的节点数据应包含
{
    "nodes": [
        {
            "id": "uuid",
            "node_key": "writer_node",
            "node_type": "LLM",
            "name": "文章生成器",
            "description": "根据大纲生成文章",
            "inputs": [
                {
                    "field_name": "outline",
                    "field_type": "string",
                    "is_required": True,
                    "default_value": None,
                    "description": "文章大纲",
                    "examples": ["1. 引言\n2. 主体\n3. 结论"]
                }
            ],
            "outputs": [...],
            "configuration": {
                "model_alias": "gpt-4o",
                "temperature": 0.7,
                "max_tokens": 2000
            },
            "prompts": {
                "system": "你是一个专业的写手...",
                "user": "请根据大纲生成文章：{{outline}}"
            }
        }
    ],
    "global_input_schema": {...},
    "global_output_schema": {...}
}
```

### 4.2 新增 Prompt 获取 API

**端点**: `GET /api/v1/atomic-agents/{key}/nodes/{node_key}/prompts`

```python
@router.get("/{key}/nodes/{node_key}/prompts")
async def get_node_prompts(
    key: str,
    node_key: str,
    db: Session = Depends(get_db)
):
    """获取节点的 Prompt 配置"""
    # 从 Gitea 获取 prompts.yaml
    # 解析并返回指定节点的 Prompt
    pass
```

---

## 5. 修改节点数据构建逻辑

### 5.1 修改 useMemo 中的节点数据构建

**位置**: 第 512-546 行

```typescript
// 当前实现
const nodeData: TopologyNodeData = {
  label: node.name || node.node_key,
  nodeKey: node.node_key,
  nodeId: node.id,
  nodeType: node.node_type || 'LLM',
  inputs: (node.inputs || []).map((io: any) => ({
    name: io.field_name,
    type: io.field_type || 'string',
    required: io.is_required || false,
  })),
  outputs: (node.outputs || []).map((io: any) => ({
    name: io.field_name,
    type: io.field_type || 'string',
    required: io.is_required || false,
  })),
  description: node.description || undefined,
  isSpecial,
  configuration: node.configuration || null,
};

// 改进后
const nodeData: TopologyNodeData = {
  label: node.name || node.node_key,
  nodeKey: node.node_key,
  nodeId: node.id,
  nodeType: node.node_type || 'LLM',
  inputs: (node.inputs || []).map((io: any) => ({
    name: io.field_name,
    type: io.field_type || 'string',
    required: io.is_required || false,
    defaultValue: io.default_value,        // 新增
    description: io.description || '',      // 新增
    examples: io.examples || [],            // 新增
  })),
  outputs: (node.outputs || []).map((io: any) => ({
    name: io.field_name,
    type: io.field_type || 'string',
    required: io.is_required || false,
    description: io.description || '',      // 新增
    examples: io.examples || [],            // 新增
  })),
  description: node.description || undefined,
  isSpecial,
  configuration: node.configuration || null,
  prompts: node.prompts || null,            // 新增
};

// 为开始节点添加全局输入 Schema
if (isStartNode && globalInputSchema) {
  nodeData.globalInputSchema = globalInputSchema;
  // 从 Schema 中提取输入参数
  if (globalInputSchema.properties) {
    nodeData.inputs = Object.entries(globalInputSchema.properties).map(([key, value]: [string, any]) => ({
      name: key,
      type: value.type || 'string',
      required: (globalInputSchema.required || []).includes(key),
      defaultValue: value.default,
      description: value.description || '',
      examples: value.examples || [],
    }));
  }
}

// 为结束节点添加全局输出 Schema
if (isEndNode && globalOutputSchema) {
  nodeData.globalOutputSchema = globalOutputSchema;
  // 从 Schema 中提取输出参数
  if (globalOutputSchema.properties) {
    nodeData.outputs = Object.entries(globalOutputSchema.properties).map(([key, value]: [string, any]) => ({
      name: key,
      type: value.type || 'string',
      required: false,
      description: value.description || '',
      examples: value.examples || [],
    }));
  }
}
```

---

## 6. 组件 Props 扩展

### 6.1 扩展 AtomicAgentTopologyViewerProps

```typescript
interface AtomicAgentTopologyViewerProps {
  topologyJson?: any;
  nodes?: Array<{
    id?: string;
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
      examples?: any[];           // 新增
    }>;
    outputs?: Array<{
      field_name: string;
      field_type: string;
      is_required?: boolean;
      description?: string | null;
      examples?: any[];           // 新增
    }>;
    configuration?: {...};
    prompts?: {                   // 新增
      system?: string;
      user?: string;
    };
  }>;
  edges?: Array<{...}>;
  className?: string;
  height?: string;
  globalInputSchema?: object;     // 新增
  globalOutputSchema?: object;    // 新增
}
```

---

## 7. 需要导入的组件

```typescript
import {
  Collapsible,
  CollapsibleContent,
  CollapsibleTrigger,
} from '@/components/ui/collapsible';
import { ChevronDown, PlayCircle, StopCircle } from 'lucide-react';
```

---

## 8. 验收标准

### 8.1 普通节点

| 检查项 | 预期 |
|--------|------|
| 点击节点 | 右侧显示详情面板 |
| 输入参数 | 显示所有参数（不限制数量） |
| 参数信息 | 显示 name, type, required, defaultValue, description, examples |
| 可折叠 | 输入/输出区域可折叠 |
| LLM 节点 | 显示 LLM 配置和「查看 Prompt」按钮 |

### 8.2 开始节点

| 检查项 | 预期 |
|--------|------|
| 点击开始节点 | 显示「开始节点」详情面板 |
| 全局输入参数 | 显示所有输入参数 |
| JSON Schema | 显示完整的输入 Schema |

### 8.3 结束节点

| 检查项 | 预期 |
|--------|------|
| 点击结束节点 | 显示「结束节点」详情面板 |
| 全局输出参数 | 显示所有输出参数 |
| JSON Schema | 显示完整的输出 Schema |

### 8.4 Prompt 查看

| 检查项 | 预期 |
|--------|------|
| 点击「查看 Prompt」 | 弹出 Prompt 查看对话框 |
| System Prompt | 显示完整内容 |
| User Prompt | 显示完整内容，高亮变量 |

---

## 9. 相关文件

| 文件 | 修改内容 |
|------|----------|
| `zijin-frontend/src/components/features/AtomicAgentTopologyViewer.tsx` | 主要修改文件 |
| `zijin-frontend/src/app/(main)/atomic-agents/[key]/page.tsx` | 传递 globalInputSchema/globalOutputSchema |
| `zijin-backend/app/api/v1/endpoints/atomic_agents.py` | 确保返回完整数据 |
| `zijin-frontend/src/components/ui/collapsible.tsx` | 可能需要新增（如果不存在） |
