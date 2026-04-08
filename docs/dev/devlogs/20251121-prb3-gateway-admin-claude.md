# Devlog — PRB3: Gateway-Admin API Proxy

Date: 2025-11-21
Author: Claude

## Scope

- Adds admin gateway proxy under `/api/v1/admin/gateway/*`.
- Uses `httpx.AsyncClient` singleton, error mapping, SSE passthrough, idempotency key passthrough for writes.
- Optional downstream auth via `LLM_GATEWAY_ADMIN_TOKEN`.

## Config

- `LLM_GATEWAY_BASE_URL` (e.g., `http://llm-gateway:8888/admin`)
- `LLM_GATEWAY_ADMIN_TOKEN` (optional)
- `GATEWAY_REQUEST_TIMEOUT` (default 15s), `GATEWAY_SSE_TIMEOUT` (unused; client-driven)

## Mounting

- File: `app/api/v1/router.py`
  - Mounted as `/api/v1/admin/gateway/*` with tag `gateway-admin`.
- Lifecycle hooks in `app/main.py` init/close AsyncClient.

## Call Flow

- `call_gateway(method, path, *, params, json_data, headers, stream=False)`
  - Builds URL = `LLM_GATEWAY_BASE_URL + path`
  - Injects downstream token if configured, else preserves upstream `Authorization` when provided by endpoint collection.
  - Maps non-2xx errors to `{ code, message, detail }` with original status.
  - `stream=True` returns `httpx.Response` for SSE passthrough.

## Headers Passthrough

- Writes: forward `Idempotency-Key` from upstream.
- Authorization: if `LLM_GATEWAY_ADMIN_TOKEN` is NOT set, forward upstream `Authorization`.

## Endpoints

1) Models
- GET `/models` → `{ items, total }`
- GET `/models/{alias}` → item
- PUT `/models/{alias}` → item
- DELETE `/models/{alias}` → 204
- POST `/models/{alias}/test-route` → `{ selected, fallback[], reason }`

2) Credentials
- GET `/credentials` → `{ items, total }`
- POST `/credentials` → item
- PATCH `/credentials/{id}` → item

3) Quotas
- GET `/quotas` → `{ items, total }`
- POST `/quotas` → item
- PUT `/quotas/{id}` → item
- DELETE `/quotas/{id}` → 204

4) Logs
- GET `/logs` → `{ items, total }`
- GET `/logs/{request_id}` → detail

5) Stats
- GET `/stats/overview` → overview
- GET `/stats/timeseries` → series

6) Playground
- POST `/playground/chat?inspect&stream?`
  - `stream=true` → `text/event-stream` via `StreamingResponse`
  - else → sync JSON

## Curl (Examples)

List models
```
curl -H "Authorization: Bearer admin_token_default" \
  http://localhost:8000/api/v1/admin/gateway/models | jq .
```

Update model
```
curl -X PUT -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -H "Idempotency-Key: test-123" \
  -d '{"alias":"gpt-4","provider":"openai"}' \
  http://localhost:8000/api/v1/admin/gateway/models/gpt-4 | jq .
```

Playground stream
```
curl -N -H "Authorization: Bearer admin_token_default" \
  -H "Content-Type: application/json" \
  -d '{"messages":[{"role":"user","content":"hi"}]}' \
  'http://localhost:8000/api/v1/admin/gateway/playground/chat?stream=true'
```

## Error Mapping

- Non-2xx from downstream is returned with original status and a JSON body:
  `{ code, message, detail }`. If body is not JSON, synthesize `{ code: HTTP_<status>, message: <reason>, detail: <text_snippet> }`.

## Security

- Upstream authorization handled by platform (admin-only access).
- Downstream: prefer `LLM_GATEWAY_ADMIN_TOKEN`; if not set, pass upstream `Authorization`.
- Writes should include `Idempotency-Key` to prevent duplicate side effects.

## Status

- Delivered and locally verified. Minor headers passthrough improvements included.

