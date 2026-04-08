# Plan/Manifest Schema 加载与分发（前端构建链路）

本说明用于“完善文档”，不改动架构。目标：确保前端在编辑/提交时使用同一份只读 Schema，避免版本漂移。

## 设计原则
- 单一真源：以仓库 `docs/spec/*.schema.json` 为唯一源文件
- 只读分发：前端运行时以静态文件方式读取（或内联），不可被用户修改
- 版本可感知：带版本/哈希，前端能提示不一致

## 方案 A：构建期内联（推荐）
- 方式：在前端代码中直接 `import plan-dsl.schema.json`
- 优点：无需额外请求；与前端版本严格绑定
- 建议：
  - 构建脚本将 `docs/spec/plan-dsl.schema.json` 复制到 `frontend/src/schemas/plan-dsl.schema.json`（或允许从 monorepo 路径直接 import）
  - 在构建日志中打印 Schema 的 git commit 短哈希，便于排查

## 方案 B：运行时静态拉取
- 方式：将 Schema 复制到 `public/spec/plan-dsl.schema.json`，前端运行时 fetch
- 优点：便于动态替换；无打包体积增加
- 注意：
  - 开发环境：`Cache-Control: no-cache`；生产：可长缓存但带版本号，例如 `/spec/plan-dsl.schema.json?v=<commit>`
  - 异常处理：fetch 失败时，降级使用内联的“兜底 Schema”（较老版本），并在 UI 提示“Schema 已过期/加载失败”

## 一致性校验
- 前端在加载 Schema 成功后，可读取文件头的 `$id` 或注入 `x-rev`（如 git commit 短哈希）
- 与后端/文档版本不一致时给出非阻塞提示（提示刷新/更新）

## Manifest Schema 分发
- 与 Plan 同理：`docs/spec/agent-manifest.schema.json`
- 前端表单（注册 Agent）使用相同 Schema 校验；服务端入库前再次校验

## 安全与权限
- Schema 仅用于校验，不包含任何密钥；静态只读分发即可
- 禁止从外部不受信任地址加载 Schema；优先从本仓库分发路径读取

## 目录建议（Next.js）
- `src/schemas/`：内联（方案 A）
- `public/spec/`：静态拉取（方案 B）

> 注：本指南仅描述构建与加载建议，不引入新接口或字段。
