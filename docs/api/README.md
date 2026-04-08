# API 文档

这个目录存放 API 接口文档。

## 自动生成

FastAPI 自动生成 Swagger 文档，访问:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

## 手动文档

- `endpoints.md` - 平台业务 API 端点清单
- `trace-index-api.md` - Trace 索引 API 开发文档（Backend 团队）
- 统一 LLM 网关：
  - `../spec/llm-provider.md`（网关规范与治理能力）
  - `../guides/external-agent-gateway.md`（外置 Agent 对接指南）
  - `gateway-admin.md`（网关 Admin API：模型/凭证/日志/配额/统计/设置）
  - `openapi-gateway-admin.yaml`（Admin API OpenAPI 3 规范，供联调与生成客户端）
