# 000 - 开发者入职指南（Developer Onboarding）

目标：新同学在一个下午跑通端到端流程，理解平台核心概念与开发路径。

## 1. 启动平台（Compose）
```bash
git clone <repo>
cd zijin
cp .env.example .env  # 如需，调整密码
docker-compose up -d
# 验证
curl http://localhost:8000/healthz
open http://localhost:3000
```

## 2. 创建一个最简外部 Agent（Hello Agent）
以 FastAPI 为例（独立目录，另开终端）：
```python
# app.py
from fastapi import FastAPI
from pydantic import BaseModel

class Input(BaseModel):
    name: str

class Output(BaseModel):
    message: str

app = FastAPI()

@app.post("/invoke")
async def invoke(inp: Input) -> Output:
    return Output(message=f"Hello, {inp.name} from HelloAgent!")
```
运行：
```bash
pip install fastapi uvicorn pydantic
uvicorn app:app --reload --port 8080
```

## 3. 册封 Agent（接口化注册）
```bash
curl -X POST http://localhost:8000/api/v1/agents/register \
  -H 'Content-Type: application/json' \
  -H 'X-Zijin-Token: <AGENT_TOKEN>' \
  -d '{
    "module": "scribe",
    "agent_id": "hello_agent",
    "version": "1.0.0",
    "entry_point": "http://host.docker.internal:8080/invoke",
    "input_schema": {"type":"object","properties":{"name":{"type":"string","description":"who to greet"}},"required":["name"]},
    "output_schema": {"type":"object","properties":{"message":{"type":"string"}},"required":["message"]}
  }'
```
> 说明：
> - 使用 **`host.docker.internal`** 可让容器访问宿主机 8080 端口（适用于 Mac/Windows）。
> - 若为 **Linux**，可用宿主机实际 IP，或将 Agent 与 `zijin_network` 同网（推荐把 Agent 容器加入 `zijin_network`），亦可使用 `--network=host`（注意与 compose 网络的兼容性）。

## 4. 新建一个 Plan（直接文本）
```bash
curl -X POST http://localhost:8000/api/v1/registry/plans \
  -H 'Content-Type: application/json' \
  -d '{
    "name": "plan_hello",
    "version": "1.0.0",
    "definition": "name: plan_hello\nversion: \"1.0.0\"\nsteps:\n  - \"scribe_hello_agent:1.0.0\"\n"
  }'
```
> 说明：此处 DSL 为最简 YAML 示例；后续由“计划编辑器”生成/校验更完整的 DSL。

## 5. 启动一次 Run 并查看事件
准备两个 UUID（可临时用固定 UUID 以便测试）：
```bash
SITE_ID=00000000-0000-0000-0000-000000000001
PLAN_ID=$(curl -s http://localhost:8000/api/v1/registry/plans | jq -r '.[0].id')

curl -s -X POST http://localhost:8000/api/v1/engine/runs \
  -H 'Content-Type: application/json' \
  -d "{\"site_id\": \"$SITE_ID\", \"plan_id\": \"$PLAN_ID\", \"initial_input\": {\"name\": \"Zijin\"}}" | jq

# 查询事件（若已落库）
RUN_ID=<上一步返回的 id>
curl -s http://localhost:8000/api/v1/engine/runs/$RUN_ID/events | jq
```

## 6. 下一步
- 在“计划编辑器”中图形化构建 DSL；尝试由“盘古生成”启动器生成草案并微调。
- 将 Hello Agent 拆为独立仓库（agent-scribe_hello_agent），添加 Dockerfile 与 compose。
- 参考 `docs/contracts/agent-heartbeat.md` 实现心跳与健康探测。
