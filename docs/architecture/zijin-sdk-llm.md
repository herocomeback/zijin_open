# Zijin SDK 的 LLM 调用标准方案（用于 Meta-Agent 生成的 Agent）

## 目标
- 让 Agent 代码只绑定 **slot 名**，不写死 provider/model/key，支持按站点/Plan 实例化时切换。
- 统一 LLM 调用入口，复用 LLM Gateway 的鉴权/路由/审计，减少散落实现。
- 清晰责任边界：Plan 执行器注入上下文与覆盖，Agent 侧 SDK 解析并调用 Gateway。

## 核心设计
### 1) 调用接口（SDK）
- `call_llm(slot: str, messages: list[dict], *, ctx: LLMContext | None = None, slot_defaults: dict | None = None, overrides: dict | None = None, **opts) -> LLMResult`
- 解析顺序：
  1. `overrides`（本次调用显式传入）
  2. `ctx.llm_slot_overrides`（Plan/站点绑定下发）
  3. Agent 默认 `LLM_SLOTS`（生成时写入）
  4. 找不到则抛错：`MissingLLMSlot(...)`
- 解析结果字段：`model_alias`（必需）、`credential_id`（可选）、`temperature/max_tokens/top_p/extra_params`。
- 审计元数据：`agent_key/version/site_id/plan_id/run_id/slot`。
- 统一调用 LLM Gateway：`LLM_GATEWAY_URL` 从环境变量读取；鉴权凭证由 `credential_id` 或默认凭证决定。

### 2) 上下文模型
```python
class LLMContext(TypedDict, total=False):
    site_id: str
    plan_id: str
    agent_key: str
    agent_version: str
    run_id: str
    llm_slot_overrides: dict[str, dict]  # slot -> {model_alias, credential_id, temperature...}
```
- 必填：`agent_key`；推荐：`site_id/plan_id/run_id/agent_version`。
- `llm_slot_overrides` 用于 Plan/站点维度的绑定覆盖。

### 3) 生成代码（Meta-Agent）要求
- LLM 节点调用改为：`response = call_llm("slot_name", messages, ctx=ctx)`
- `invoke(payload)` 顶层接收并向下传递 `ctx`，例如：
  - HTTP Agent：从请求体/headers 解析 `ctx`
  - 内部调用：Plan 引擎直接传入 `ctx`
- 仍在代码内生成 `LLM_SLOTS` 作为默认值（release 作用域），但不写死 provider；支持覆盖。

### 4) Plan/站点绑定与注入
- Plan 编排时，执行器负责在调用 Agent 时注入 `ctx`：
  - `site_id/plan_id/agent_key/agent_version/run_id`
  - 若存在 Plan/站点级的 slot→provider 映射，写入 `ctx.llm_slot_overrides`
- 覆盖优先级：`per-call overrides > ctx overrides > Agent 默认`。
- 可选：覆盖数据也可提前缓存/下发到执行容器，但仍需要 `ctx` 指明使用哪个作用域。

### 5) 网关与安全
- SDK 不存储密钥，`credential_id` 由平台分配；Gateway 按 credential 校验权限（site/plan 维度）。
- 禁止直连模型厂商；所有调用经 Gateway，具备审计/限流/路由。
- 超时、重试（幂等保障）、错误码透传在 SDK 内统一处理。

### 6) 观测与治理
- SDK 记录：`model_alias`、tokens、latency、cost（从 Gateway usage），并返回给调用方；可选上报埋点。
- 日志中包含上下文与 slot，便于问题定位和成本归因。

## 最小接口草图（示意）
```python
# zijin_sdk.py
class LLMResult(TypedDict, total=False):
    content: str
    usage: dict
    model: str
    provider: str

def call_llm(slot: str, messages: list[dict], *, ctx: dict, overrides: dict | None = None, **opts) -> LLMResult:
    cfg = _resolve_slot(slot, ctx, overrides)  # 按优先级取 model/cred/params
    payload = {
        "model": cfg["model_alias"],
        "messages": messages,
        "temperature": cfg.get("temperature"),
        "max_tokens": cfg.get("max_tokens"),
        "top_p": cfg.get("top_p"),
        "extra_params": cfg.get("extra_params"),
        "audit": {
            "agent_key": ctx.get("agent_key"),
            "agent_version": ctx.get("agent_version"),
            "site_id": ctx.get("site_id"),
            "plan_id": ctx.get("plan_id"),
            "run_id": ctx.get("run_id"),
            "slot": slot,
        },
    }
    return _llm_gateway_chat(
        url=os.getenv("LLM_GATEWAY_URL"),
        credential_id=cfg.get("credential_id"),
        payload=payload,
        timeout_ms=opts.get("timeout_ms"),
    )
```

## 与 Meta-Agent 的对齐点
- 模板/生成器：必须输出 slot 名并调用 `call_llm`，且顶层接受 `ctx`；不要写死 provider/model。
- 默认配置：继续生成 `LLM_SLOTS` 作为 release 级默认值，可被 ctx 覆盖。
- 审计与错误：缺失 slot 配置时报明确错，避免悄然使用默认模型。

## 推进路径
1. 扩展 `zijin_sdk.py`：实现 `call_llm`、上下文解析、Gateway 调用、错误与审计。
2. 修改代码生成模板：LLM 节点改用 SDK 调用，`invoke` 透传 `ctx`。
3. Plan 执行器：在调用 Agent 时注入 `ctx` 与 slot 覆盖。
4. 配置存储：在站点/Plan 绑定时写入 slot→provider 映射，运行时加载/下发。

## 本地/单测注入 ctx 说明
- 同步调用示例（假设生成的 `invoke(payload, ctx=None)`）：
  ```python
  from main import invoke
  ctx = {
      "agent_key": "demo",
      "agent_version": "v1.0.0",
      "site_id": "site-123",
      "plan_id": "plan-abc",
      "run_id": "test-run",
      "llm_slot_overrides": {
          "draft": {
              "model_alias": "gpt-4o-mini",
              "credential_id": "cred-xyz",
              "temperature": 0.3,
              "max_tokens": 1024,
          }
      },
  }
  result = invoke({...}, ctx=ctx)  # payload 直接按 input_schema 传入
  print(result)
  ```
- HTTP Agent 测试：请求体携带 `ctx`：
  ```json
  {
    "input": {...},
    "ctx": {
      "agent_key": "demo",
      "agent_version": "v1.0.0",
      "site_id": "site-123",
      "plan_id": "plan-abc",
      "run_id": "test-run",
      "llm_slot_overrides": {
        "draft": { "model_alias": "gpt-4o-mini", "credential_id": "cred-xyz" }
      }
    }
  }
  ```
- 环境准备：设置 `LLM_GATEWAY_URL`（及需要的默认鉴权/credential）；确保 `credential_id` 在 Gateway 可用。
- 覆盖优先级：本次 overrides > `ctx.llm_slot_overrides` > `LLM_SLOTS` 默认；缺失时抛错，便于验证覆盖是否生效。
