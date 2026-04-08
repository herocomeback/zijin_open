# Agent Manifest Schema 使用说明（v1）

本说明配合 `docs/spec/agent-manifest.schema.json` 使用，用于前端表单与服务端入库的规范化校验；不改变既有字段或架构含义。

## 适用范围
- 前端“册封新神祇”表单（手动注册）
- 外部 Agent 自动化注册请求体（/registry/agents/register 预留）
- CI 校验：示例/样例 manifest 的一致性检查

## 前端校验
- 推荐使用 JSON Schema Draft-07 兼容库（例如 Ajv）：
  - Schema 路径：`/docs/spec/agent-manifest.schema.json`
  - 失败提示：直出字段级错误列表，阻止提交
- 表单联动约束（与 Schema 等价）：
  - 必填：`module/agent_id/version/entry_point`
  - `status ∈ {stable,beta,deprecated}`，默认 `beta`
  - `dependencies` 为模块级（如 `oracle`），非 Agent 级

## 服务端校验（注册端点）
- 在消费请求体（Pydantic 校验）前，可选用 JSON Schema 再做一次结构校验（提高错误可解释性）
- 失败返回：HTTP 400 + 错误码 `VALIDATION_ERROR`（见 `docs/api/error-codes.md`）
- 冲突处理：同 `(module,agent_id,version)` 冲突 → HTTP 409 `CONFLICT`（已在端点文档说明）

## CI 使用
- Node/Ajv：
  ```bash
  npx ajv validate -s docs/spec/agent-manifest.schema.json -d samples/**/*.manifest.json
  ```
- Python/jsonschema：
  ```bash
  python - <<'PY'
  import json,glob
  from jsonschema import validate
  schema=json.load(open('docs/spec/agent-manifest.schema.json'))
  for f in glob.glob('samples/**/*.manifest.json', recursive=True):
      data=json.load(open(f))
      validate(data, schema)
      print('OK', f)
  PY
  ```

## 示例
```json
{
  "module": "scribe",
  "agent_id": "blog_writer",
  "version": "1.1.0",
  "entry_point": "http://scribe-v1-1-service.internal/invoke"
}
```

## 注意事项（与既有法典一致）
- `stable` 唯一：同一 `(module,agent_id)` 仅允许一个 `stable`（治理约束），否则平台层应拒绝或引导修正
- 字段 `input_schema/output_schema`：用于 Pangu IO 映射与 Pydantic 校验，建议补全 `description/examples/enum` 等元信息
- `health_check_endpoint` 可选：便于主动探测健康；心跳上报参见 `docs/contracts/agent-heartbeat.md`
