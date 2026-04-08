# Plan 编辑页错误提示规范（UI 文案与字段映射）

本指南仅用于“完善文档”，不改变 DSL/架构。目标：在前端 Plan 编辑器中，对校验错误进行一致、可读的提示，并与编辑器定位联动。

## 错误来源
- JSON Schema（Ajv）错误：`keyword/instancePath/message/params`
- YAML 语法错误：`js-yaml` 抛出的 `mark.line/column`

## 级别与展现
- 严重（Error）：阻止保存/运行（required/type/enum/pattern/invalid step agent 等）
- 一般（Warning）：允许保存但给出提示（additionalProperties、未使用字段等，按需启用）
- 列表区域：顶部固定错误条（红色），展开显示所有错误项
- 编辑器联动：为每条错误设置 Monaco Marker；若仅有路径无行列，则默认高亮文档开头或尝试定位匹配字段的键名行

## 文案规范（示例映射）
| keyword                | 示例 message（Ajv）              | 推荐 UI 文案（中文）                     |
|------------------------|----------------------------------|------------------------------------------|
| required               | must have required property 'x'  | 缺少必填字段：x                           |
| type                   | must be string                   | 字段类型不正确：期望 string               |
| enum                   | must be equal to one of the allowed values | 字段值不在允许范围内               |
| pattern                | must match pattern "…"          | 字段格式不符合要求（请检查命名/版本号）    |
| minItems               | must NOT have fewer than N items | 至少需要 N 个步骤                         |
| additionalProperties   | must NOT have additional properties | 存在未支持的字段，请移除或检查拼写   |
| anyOf / oneOf          | must match …                     | 该字段不满足任一合法结构（请检查子结构）  |
| minimum / maximum      | must be >= / <= …                | 取值范围不合法（请检查上下限）            |

> 注：`instancePath` 为空时（`/`），提示“根级字段有误”；若 path 指向 `steps/0/agent`，可文案“第 1 个步骤的 agent 无效”。

## 字段映射策略
- Ajv 的 `instancePath` → YAML 行定位：
  1) 直接设置 Monaco Marker（无行列时默认 1:1）
  2) 可选：扫描 YAML 文本，寻找对应键名（如 `steps:` 或 `agent:`）进行粗定位
- YAML 语法错误：使用 e.mark 的 `line/column` 定位精确高亮

## 去重与合并
- 相同 `instancePath + keyword` 的重复错误仅展示一次
- 将同一字段的多条错误合并为一条摘要 + 可展开子项

## 交互建议
- 防抖 200–300ms，避免大文本频繁运行校验。
- 错误优先级：根级 → steps → finalize → policies；按出现顺序排序
- 快捷修复建议：
  - steps 为空：提示“添加至少 1 个步骤，如 scribe_blog_writer:1.1.0”
  - agent 字段：展示 Agent 输入格式 `<module>_<role>[:x.y.z]`
  - on_error：展示可选值枚举 `fail/skip/continue`

## 多语言
- UI 文案建议集中在 i18n 词典：
  - `errors.required`, `errors.type`, `errors.enum` …
  - 便于中英文切换与一致维护

## 无障碍与可读性
- 错误提示颜色对比度≥4.5:1
- 错误列表支持键盘导航与聚焦同步至编辑器位置

