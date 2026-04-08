# Meta-Agent 生成 Agent 的 SDK/契约落地方案

## 目标
- 生成的 Agent 默认使用 `zijin_sdk.call_llm`，按 slot→provider/model 动态解析，不写死。
- 首次生成锁定契约（输入/输出 schema、节点 IO、LLM slots），后续迭代必须兼容或升版本。
- Plan/站点可通过 ctx 覆盖 slot 配置，运行时可切换 provider。

## 关键要求
1) SDK 使用
   - 生成代码必须 `from zijin_sdk import call_llm, agent_node, load_prompts`。
   - LLM 节点调用：`call_llm(slot="<node_id>", messages=[...], ctx=ctx, slot_defaults=LLM_SLOTS)`。
   - 顶层 `invoke(payload, ctx=None)`，将 `ctx` 写入 `state["_ctx"]`。
   - 生成 `LLM_SLOTS` 作为默认，允许 ctx/overrides 覆盖。

2) 契约锁定与指纹
   - 契约内容：`input_schema`、`output_schema`、`nodes`(id/type/inputs/outputs)、`llm_slots`。
   - 生成时写出契约快照（如 `contract.json`）并计算指纹，存入版本记录。
   - 后续版本对比指纹，禁止破坏性变更（删改字段/节点/slot、类型不兼容）；不兼容需新版本号或重大变更流程。

3) Prompt（Meta-Agent generate）增强
   - 在 system prompt 中明确要求使用 `zijin_sdk`、按 slot 调用、生成 `invoke(payload, ctx=None)`。
   - 要求生成契约、契约指纹，并声明默认 slot 可被 ctx 覆盖。
   - 禁止写死 provider/model/key；缺 slot 要报错而非静默。

4) Plan/站点覆盖与运行时注入
   - Plan 执行器调用 Agent 时传 ctx：`site_id/plan_id/agent_key/agent_version/run_id` + `llm_slot_overrides`。
   - 覆盖优先级：per-call overrides > `ctx.llm_slot_overrides` > `LLM_SLOTS` 默认。
   - 覆盖存储在站点/Plan 绑定配置，执行时注入。

5) 校验与审查
   - 版本创建/发布时做契约兼容校验；不兼容阻断或要求升版本。
   - 自动审查检查：main.py 内的 INPUT/OUTPUT_SCHEMA、LLM_SLOTS、节点 IO 与契约一致；prompts 变量引用需有来源。
   - Plan 校验：绑定 Agent 时校验节点/IO/slot 是否匹配契约。

6) 工具与测试
   - 生成器输出 `contract.json`、`sample_request.json`、`.env.example`（含 `LLM_GATEWAY_URL` 提示）。
   - 附带契约单测模板：加载 contract 与代码常量对比，不一致则失败。
   - SDK 可选 debug 日志，打印 slot 解析结果便于验证覆盖。

## 落地步骤
1) 更新 Meta-Agent generate 的 system prompt（platform_engine_configs），加入 SDK/slot/ctx/契约指令。
2) 生成器写入契约快照/指纹，版本创建时落库；添加契约单测/样例文件输出。
3) 版本创建/发布 API 增加契约兼容校验；CI/审查流程也执行。
4) Plan 执行器注入 ctx 与 slot 覆盖；提供示例/测试脚本。
5) 观测与容错：缺 slot/credential 报错，禁止 latest 写入，默认 release 作用域。

