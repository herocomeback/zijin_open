# 前端 Plan 编辑器集成校验（Ajv / Monaco）

本指南仅描述集成与交互细节（不新增需求）。目标：在 Plan 编辑页，对 YAML 实时校验并高亮错误，阻止无效保存/运行。

## 依赖
- 编辑器：`@monaco-editor/react`（或等价 Monaco 封装）
- 校验：`ajv`（JSON Schema Draft-07），`js-yaml`

```bash
npm i @monaco-editor/react monaco-editor ajv js-yaml
```

## 资源
- Schema：`docs/spec/plan-dsl.schema.json`
  - 前端可在构建时内联（import json），或运行时 fetch 静态资源（只读）。

## 参考实现（TypeScript）
```tsx
import { useMemo, useRef, useState } from 'react'
import Editor from '@monaco-editor/react'
import Ajv from 'ajv'
import yaml from 'js-yaml'
import planSchema from '../../public/spec/plan-dsl.schema.json' // 或构建时复制

const ajv = new Ajv({ allErrors: true, strict: false })
const validate = ajv.compile(planSchema as any)

export default function PlanEditor({ initial }: { initial: string }) {
  const [errors, setErrors] = useState<string[]>([])
  const [valid, setValid] = useState<boolean>(true)
  const monacoRef = useRef<any>(null)
  const editorRef = useRef<any>(null)

  const schedule = useMemo(() => {
    let t: any
    return (fn: () => void) => { clearTimeout(t); t = setTimeout(fn, 250) }
  }, [])

  const runValidate = (code: string) => {
    try {
      const data = yaml.load(code)
      const ok = validate(data)
      if (ok) {
        setErrors([]); setValid(true); setMarkers([])
      } else {
        const msgs = (validate.errors || []).map(e => `${e.instancePath || '/'} ${e.message}`)
        setErrors(msgs); setValid(false); setMarkers(mapToMarkers(validate.errors || []))
      }
    } catch (e: any) {
      setErrors([e.message]); setValid(false)
      setMarkers([{
        startLineNumber: e.mark?.line + 1 || 1,
        startColumn: e.mark?.column + 1 || 1,
        endLineNumber: e.mark?.line + 1 || 1,
        endColumn: e.mark?.column + 2 || 1,
        message: e.message,
        severity: monacoRef.current?.MarkerSeverity.Error || 8
      }])
    }
  }

  const setMarkers = (markers: any[]) => {
    const monaco = monacoRef.current
    const model = editorRef.current?.getModel?.()
    if (monaco && model) monaco.editor.setModelMarkers(model, 'plan-dsl', markers)
  }

  const mapToMarkers = (errs: any[]) => {
    const monaco = monacoRef.current
    return errs.map((e) => ({
      startLineNumber: 1, startColumn: 1, endLineNumber: 1, endColumn: 1,
      message: `${e.instancePath || '/'} ${e.message}`,
      severity: monaco?.MarkerSeverity.Error || 8
    }))
  }

  return (
    <div className="h-full flex flex-col">
      <div className="flex items-center gap-8 p-2 border-b">
        <button disabled={!valid}>保存</button>
        <button disabled={!valid}>运行</button>
        {!valid && <span style={{color:'#c00'}}>存在 {errors.length} 处错误，无法保存/运行</span>}
      </div>
      <Editor
        height="calc(100vh - 120px)"
        defaultLanguage="yaml"
        defaultValue={initial}
        onMount={(editor, monaco) => { monacoRef.current = monaco; editorRef.current = editor; schedule(() => runValidate(initial)) }}
        onChange={(val) => { schedule(() => runValidate(val || '')) }}
        options={{ wordWrap: 'on', minimap: { enabled: false } }}
      />
      {!valid && (
        <div className="p-2 text-sm text-red-600 border-t bg-red-50">
          {errors.map((e, i) => <div key={i}>{e}</div>)}
        </div>
      )}
    </div>
  )
}
```

要点：
- 实时校验：YAML → JSON → Ajv.validate；错误映射为 Monaco markers。
- 按钮保护：`valid=false` 时禁用“保存/运行”。
- YAML 语法错误：使用 js-yaml 行列信息绘制精准标记。

## 交互建议
- 防抖 200–300ms，避免大文本频繁校验。
- 错误友好化：`instancePath` 为空时提示根级（`/`）。
- 辅助提示：在空 steps 时展示 `<agent>[:x.y.z]` 的占位示例。
- JSONPath 仅做语法存在性检查（不执行表达式）。
- 大计划可选用 Web Worker 承载 Ajv 校验，避免阻塞 UI。

## 与后端
- 提交前做一次最终校验（Ajv 或 Pydantic）。
- 服务端使用相同 Schema 兜底，失败返回 `VALIDATION_ERROR` 统一结构（见 error-codes.md）。

> 注：本指南仅为“集成校验”的落地说明，不改变 DSL 字段与语义；以 `docs/spec/plan-dsl.schema.json` 为准。
