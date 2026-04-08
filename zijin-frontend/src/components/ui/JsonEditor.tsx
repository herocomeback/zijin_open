'use client'

import * as React from 'react'
import CodeMirror from '@uiw/react-codemirror'
import { json, jsonParseLinter } from '@codemirror/lang-json'
import { linter, lintGutter } from '@codemirror/lint'
import { cn } from '@/lib/utils'
import { Button } from './Button'
import { CheckCircle2, AlertCircle, Copy, FileJson } from 'lucide-react'

export interface JsonEditorProps {
  value: string
  onChange: (value: string) => void
  height?: string
  readOnly?: boolean
  placeholder?: string
  className?: string
  label?: string
  error?: string
  showFormatButton?: boolean
  showCopyButton?: boolean
  showLineNumbers?: boolean
}

export function JsonEditor({
  value,
  onChange,
  height = '200px',
  readOnly = false,
  placeholder,
  className,
  label,
  error: externalError,
  showFormatButton = true,
  showCopyButton = true,
  showLineNumbers = true,
}: JsonEditorProps) {
  const [internalError, setInternalError] = React.useState<string | null>(null)
  const [copied, setCopied] = React.useState(false)

  const error = externalError || internalError

  // 验证 JSON
  const validateJson = React.useCallback((val: string) => {
    if (!val || val.trim() === '') {
      setInternalError(null)
      return true
    }
    try {
      JSON.parse(val)
      setInternalError(null)
      return true
    } catch (e) {
      const errorMessage = e instanceof Error ? e.message : 'JSON 格式错误'
      setInternalError(errorMessage)
      return false
    }
  }, [])

  const handleChange = React.useCallback(
    (val: string) => {
      validateJson(val)
      onChange(val)
    },
    [onChange, validateJson]
  )

  // 格式化 JSON
  const handleFormat = React.useCallback(() => {
    if (!value || value.trim() === '') return
    try {
      const parsed = JSON.parse(value)
      const formatted = JSON.stringify(parsed, null, 2)
      onChange(formatted)
      setInternalError(null)
    } catch {
      // 格式化失败时不做处理，保持错误状态
    }
  }, [value, onChange])

  // 复制到剪贴板
  const handleCopy = React.useCallback(async () => {
    if (!value) return
    try {
      await navigator.clipboard.writeText(value)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      // 复制失败
    }
  }, [value])

  // CodeMirror 扩展
  const extensions = React.useMemo(() => {
    const exts = [json(), linter(jsonParseLinter()), lintGutter()]
    return exts
  }, [])

  return (
    <div className={cn('space-y-2', className)}>
      {/* 标题栏 */}
      {(label || showFormatButton || showCopyButton) && (
        <div className="flex items-center justify-between">
          {label && <span className="text-sm font-medium">{label}</span>}
          <div className="flex items-center gap-1">
            {showFormatButton && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={handleFormat}
                disabled={readOnly || !value}
                className="h-7 px-2 text-xs"
              >
                <FileJson className="h-3 w-3 mr-1" />
                格式化
              </Button>
            )}
            {showCopyButton && (
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={handleCopy}
                disabled={!value}
                className="h-7 px-2 text-xs"
              >
                <Copy className="h-3 w-3 mr-1" />
                {copied ? '已复制' : '复制'}
              </Button>
            )}
          </div>
        </div>
      )}

      {/* 编辑器 */}
      <div
        className={cn(
          'border rounded-md overflow-hidden',
          error ? 'border-destructive' : 'border-input',
          'focus-within:ring-1',
          error ? 'focus-within:ring-destructive' : 'focus-within:ring-ring'
        )}
      >
        <CodeMirror
          value={value}
          height={height}
          extensions={extensions}
          onChange={handleChange}
          readOnly={readOnly}
          placeholder={placeholder}
          basicSetup={{
            lineNumbers: showLineNumbers,
            highlightActiveLineGutter: true,
            highlightSpecialChars: true,
            foldGutter: true,
            dropCursor: true,
            allowMultipleSelections: true,
            indentOnInput: true,
            bracketMatching: true,
            closeBrackets: true,
            autocompletion: true,
            rectangularSelection: true,
            crosshairCursor: true,
            highlightActiveLine: true,
            highlightSelectionMatches: true,
            closeBracketsKeymap: true,
            searchKeymap: true,
            foldKeymap: true,
            completionKeymap: true,
            lintKeymap: true,
          }}
          theme="dark"
          className="text-sm"
        />
      </div>

      {/* 状态栏 */}
      <div className="flex items-center justify-between text-xs">
        {error ? (
          <div className="flex items-center gap-1 text-destructive">
            <AlertCircle className="h-3 w-3" />
            <span>{error}</span>
          </div>
        ) : value && value.trim() !== '' ? (
          <div className="flex items-center gap-1 text-green-600">
            <CheckCircle2 className="h-3 w-3" />
            <span>JSON 格式正确</span>
          </div>
        ) : (
          <span className="text-muted-foreground">输入 JSON 内容</span>
        )}
      </div>
    </div>
  )
}

// 只读 JSON 查看器
export function JsonDisplay({
  value,
  height = '200px',
  className,
  label,
}: {
  value: string | object
  height?: string
  className?: string
  label?: string
}) {
  const jsonString = typeof value === 'string' ? value : JSON.stringify(value, null, 2)

  return (
    <JsonEditor
      value={jsonString}
      onChange={() => {}}
      height={height}
      readOnly
      className={className}
      label={label}
      showFormatButton={false}
    />
  )
}
