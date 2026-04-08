'use client'

import * as React from 'react'
import { cn } from '@/lib/utils'
import {
  ChevronDown,
  ChevronRight,
  Code,
  FileJson,
  Hash,
  List,
  ToggleLeft,
  Type,
  Circle,
  CheckCircle2,
} from 'lucide-react'
import { Button } from './Button'
import { Badge } from './badge'

// JSON Schema 字段类型
interface SchemaField {
  name: string
  type: string
  description?: string
  required: boolean
  enum?: string[]
  items?: { type: string }
  properties?: Record<string, unknown>
  example?: unknown
  default?: unknown
  format?: string
  minimum?: number
  maximum?: number
  minLength?: number
  maxLength?: number
}

// 从 JSON Schema 解析字段
function parseSchemaToFields(schema: Record<string, unknown> | null | undefined): SchemaField[] {
  if (!schema || typeof schema !== 'object') return []

  const properties = schema.properties as Record<string, Record<string, unknown>> | undefined
  const required = (schema.required as string[]) || []

  if (!properties) return []

  return Object.entries(properties).map(([name, prop]) => {
    const field: SchemaField = {
      name,
      type: (prop.type as string) || 'unknown',
      description: prop.description as string | undefined,
      required: required.includes(name),
      enum: prop.enum as string[] | undefined,
      items: prop.items as { type: string } | undefined,
      example: prop.example,
      default: prop.default,
      format: prop.format as string | undefined,
      minimum: prop.minimum as number | undefined,
      maximum: prop.maximum as number | undefined,
      minLength: prop.minLength as number | undefined,
      maxLength: prop.maxLength as number | undefined,
    }

    // 处理嵌套对象
    if (prop.properties) {
      field.properties = prop.properties as Record<string, unknown>
    }

    return field
  })
}

// 获取类型图标
function getTypeIcon(type: string) {
  switch (type) {
    case 'string':
      return <Type className="h-3.5 w-3.5" />
    case 'number':
    case 'integer':
      return <Hash className="h-3.5 w-3.5" />
    case 'boolean':
      return <ToggleLeft className="h-3.5 w-3.5" />
    case 'array':
      return <List className="h-3.5 w-3.5" />
    case 'object':
      return <FileJson className="h-3.5 w-3.5" />
    default:
      return <Code className="h-3.5 w-3.5" />
  }
}

// 格式化类型显示
function formatType(field: SchemaField): string {
  let typeStr = field.type
  if (field.type === 'array' && field.items?.type) {
    typeStr = `array<${field.items.type}>`
  }
  if (field.format) {
    typeStr += ` (${field.format})`
  }
  return typeStr
}

// 单个字段卡片
function SchemaFieldCard({ field }: { field: SchemaField }) {
  const [expanded, setExpanded] = React.useState(false)
  const hasNestedProperties = field.properties && Object.keys(field.properties).length > 0

  return (
    <div className="border rounded-lg bg-card overflow-hidden">
      <button
        type="button"
        onClick={() => hasNestedProperties && setExpanded(!expanded)}
        className={cn(
          'w-full p-3 text-left',
          hasNestedProperties && 'cursor-pointer hover:bg-accent/50'
        )}
      >
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2">
            {hasNestedProperties && (
              <span className="text-muted-foreground">
                {expanded ? (
                  <ChevronDown className="h-4 w-4" />
                ) : (
                  <ChevronRight className="h-4 w-4" />
                )}
              </span>
            )}
            <span className="text-muted-foreground">{getTypeIcon(field.type)}</span>
            <span className="font-mono text-sm font-medium">{field.name}</span>
          </div>
          <Badge variant={field.required ? 'default' : 'outline'} className="text-xs">
            {field.required ? '必填' : '可选'}
          </Badge>
        </div>

        <div className="mt-2 space-y-1 text-sm">
          <div className="flex items-center gap-2 text-muted-foreground">
            <span>类型:</span>
            <code className="px-1.5 py-0.5 bg-muted rounded text-xs">{formatType(field)}</code>
          </div>

          {field.description && (
            <p className="text-muted-foreground">{field.description}</p>
          )}

          {field.enum && (
            <div className="flex items-center gap-1 flex-wrap">
              <span className="text-muted-foreground">可选值:</span>
              {field.enum.map(val => (
                <code key={val} className="px-1.5 py-0.5 bg-muted rounded text-xs">
                  {val}
                </code>
              ))}
            </div>
          )}

          {field.example !== undefined && (
            <div className="flex items-center gap-2 text-muted-foreground">
              <span>示例:</span>
              <code className="px-1.5 py-0.5 bg-muted rounded text-xs">
                {JSON.stringify(field.example)}
              </code>
            </div>
          )}

          {field.default !== undefined && (
            <div className="flex items-center gap-2 text-muted-foreground">
              <span>默认值:</span>
              <code className="px-1.5 py-0.5 bg-muted rounded text-xs">
                {JSON.stringify(field.default)}
              </code>
            </div>
          )}

          {(field.minimum !== undefined || field.maximum !== undefined) && (
            <div className="flex items-center gap-2 text-muted-foreground">
              <span>范围:</span>
              <code className="px-1.5 py-0.5 bg-muted rounded text-xs">
                {field.minimum ?? '∞'} ~ {field.maximum ?? '∞'}
              </code>
            </div>
          )}
        </div>
      </button>

      {expanded && hasNestedProperties && (
        <div className="border-t p-3 bg-muted/30">
          <p className="text-xs text-muted-foreground mb-2">嵌套属性:</p>
          <div className="space-y-2 pl-2">
            {parseSchemaToFields({ properties: field.properties, required: [] }).map(
              nestedField => (
                <div key={nestedField.name} className="text-sm">
                  <span className="font-mono text-xs">{nestedField.name}</span>
                  <span className="text-muted-foreground ml-2 text-xs">({nestedField.type})</span>
                </div>
              )
            )}
          </div>
        </div>
      )}
    </div>
  )
}

// Schema 可视化组件
export interface SchemaVisualizerProps {
  schema: Record<string, unknown> | null | undefined
  title?: string
  className?: string
  defaultView?: 'card' | 'json'
}

export function SchemaVisualizer({
  schema,
  title,
  className,
  defaultView = 'card',
}: SchemaVisualizerProps) {
  const [viewMode, setViewMode] = React.useState<'card' | 'json'>(defaultView)
  const fields = React.useMemo(() => parseSchemaToFields(schema), [schema])

  if (!schema) {
    return (
      <div className={cn('text-sm text-muted-foreground p-4 text-center', className)}>
        暂无 Schema 定义
      </div>
    )
  }

  return (
    <div className={cn('space-y-3', className)}>
      {/* 标题栏 */}
      <div className="flex items-center justify-between">
        {title && <h3 className="text-sm font-medium">{title}</h3>}
        <Button
          variant="ghost"
          size="sm"
          onClick={() => setViewMode(viewMode === 'card' ? 'json' : 'card')}
          className="h-7 text-xs"
        >
          {viewMode === 'card' ? '切换到 JSON 视图' : '切换到卡片视图'}
        </Button>
      </div>

      {/* 内容 */}
      {viewMode === 'card' ? (
        <div className="space-y-2">
          {fields.length === 0 ? (
            <p className="text-sm text-muted-foreground">无字段定义</p>
          ) : (
            fields.map(field => <SchemaFieldCard key={field.name} field={field} />)
          )}
        </div>
      ) : (
        <pre className="p-3 bg-muted rounded-lg overflow-auto text-xs font-mono">
          {JSON.stringify(schema, null, 2)}
        </pre>
      )}
    </div>
  )
}

// IO Schema 并排展示
export function IOSchemaDisplay({
  inputSchema,
  outputSchema,
  className,
}: {
  inputSchema: Record<string, unknown> | null | undefined
  outputSchema: Record<string, unknown> | null | undefined
  className?: string
}) {
  return (
    <div className={cn('grid grid-cols-1 md:grid-cols-2 gap-4', className)}>
      <div className="space-y-2">
        <h4 className="text-sm font-medium flex items-center gap-2">
          <Circle className="h-3 w-3 text-blue-500" />
          输入参数
        </h4>
        <SchemaVisualizer schema={inputSchema} />
      </div>
      <div className="space-y-2">
        <h4 className="text-sm font-medium flex items-center gap-2">
          <CheckCircle2 className="h-3 w-3 text-green-500" />
          输出结果
        </h4>
        <SchemaVisualizer schema={outputSchema} />
      </div>
    </div>
  )
}

// Agent 预览卡片（用于列表页悬停）
export function AgentPreviewCard({
  agent,
  className,
}: {
  agent: {
    name: string
    description?: string
    input_schema?: Record<string, unknown>
    output_schema?: Record<string, unknown>
    capabilities?: string[]
    cost_tier?: string
  }
  className?: string
}) {
  const inputFields = parseSchemaToFields(agent.input_schema)
  const outputFields = parseSchemaToFields(agent.output_schema)

  const formatFieldList = (fields: SchemaField[]) => {
    return fields.map(f => `${f.name}${f.required ? '*' : ''}`).join(', ')
  }

  return (
    <div className={cn('w-80 p-4 space-y-3 text-sm', className)}>
      <div>
        <h4 className="font-medium">{agent.name}</h4>
        {agent.description && (
          <p className="text-xs text-muted-foreground mt-1 line-clamp-2">{agent.description}</p>
        )}
      </div>

      <div className="space-y-2">
        {inputFields.length > 0 && (
          <div>
            <span className="text-muted-foreground">📥 输入: </span>
            <span className="font-mono text-xs">{formatFieldList(inputFields)}</span>
          </div>
        )}
        {outputFields.length > 0 && (
          <div>
            <span className="text-muted-foreground">📤 输出: </span>
            <span className="font-mono text-xs">{formatFieldList(outputFields)}</span>
          </div>
        )}
        {agent.capabilities && agent.capabilities.length > 0 && (
          <div>
            <span className="text-muted-foreground">🏷️ 能力: </span>
            <span className="text-xs">{agent.capabilities.join(', ')}</span>
          </div>
        )}
        {agent.cost_tier && (
          <div>
            <span className="text-muted-foreground">💰 成本: </span>
            <span className="text-xs">{agent.cost_tier}</span>
          </div>
        )}
      </div>
    </div>
  )
}

export { parseSchemaToFields }
export type { SchemaField }
