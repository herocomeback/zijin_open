# PRB4: Contract Unification - Engine/Registry List Endpoints

**Date**: 2025-11-22
**Phase**: Backend API Contract Alignment
**Components**: 3 modified files
**Changes**: Unified pagination, search, sort parameters + total field

## Overview

统一 Engine/Registry 列表端点的契约：补全 total 字段、参数统一（limit/offset/search/sort/order）、排序字段白名单。

## Changes

### 1. Runs (Engine) - app/api/v1/endpoints/runs.py

**GET /api/v1/engine/runs**

参数：
- `limit` (1-100, default 20): 分页大小
- `offset` (default 0): 分页偏移
- `status`: 按状态过滤
- `search` / `q`: 搜索 run_id（兼容两个参数）
- `sort`: 排序字段（created_at / updated_at / status，默认 created_at）
- `order`: 排序顺序（asc / desc，默认 desc）

响应：`Array[RunRead]`（保持数组格式，无变更）
**新增响应头**：`X-Total-Count: <int>`（总记录数）

排序白名单：created_at, updated_at, status（非法字段回退为 created_at desc）

### 2. Plans (Registry) - app/api/v1/endpoints/plans.py

**GET /api/v1/registry/plans**

参数：同 Runs

响应：**改为对象封装**
```json
{
  "plans": [...],
  "total": 10,
  "limit": 20,
  "offset": 0
}
```

排序白名单：name, version, updated_at, status（默认 updated_at desc）
搜索作用于：name/version（ilike 模糊匹配）

### 3. Agents (Registry) - app/api/v1/endpoints/agents.py

**GET /api/v1/registry/agents**

参数：同 Runs，新增 `module` 过滤

响应：**改为对象封装**
```json
{
  "agents": [...],
  "total": 10,
  "limit": 20,
  "offset": 0
}
```

排序白名单：module, agent_id, version, updated_at, status（默认 updated_at desc）
搜索作用于：agent_id（ilike 模糊匹配）

## curl 验证示例

### Runs 列表（数组 + X-Total-Count）
```bash
curl -s -H "Authorization: Bearer admin_token_default" \
  'http://localhost:8000/api/v1/engine/runs?limit=10&offset=0&sort=created_at&order=desc' \
  -i | grep X-Total-Count

# 响应体：[{...}, {...}]
# 响应头：X-Total-Count: 42
```

### Plans 列表（对象包装）
```bash
curl -s -H "Authorization: Bearer admin_token_default" \
  'http://localhost:8000/api/v1/registry/plans?limit=10&offset=0&search=test&sort=name' | jq .

# 响应：{
#   "plans": [...],
#   "total": 5,
#   "limit": 10,
#   "offset": 0
# }
```

### Agents 列表（对象包装）
```bash
curl -s -H "Authorization: Bearer admin_token_default" \
  'http://localhost:8000/api/v1/registry/agents?limit=10&module=example&q=test' | jq .

# 响应：{
#   "agents": [...],
#   "total": 3,
#   "limit": 10,
#   "offset": 0
# }
```

## 兼容性

- Runs：响应体保持数组，仅新增响应头（前端无需改动）
- Plans/Agents：响应体改为对象，前端需适配解析逻辑
- 搜索参数：`search` 和 `q` 均可用（兼容现有逻辑）
- 排序字段白名单：防止 SQL injection，非法字段自动回退默认排序

## 文件统计

| 文件 | 变更 | 说明 |
|------|------|------|
| app/api/v1/endpoints/runs.py | +40/-5 | 新增分页/搜索/排序 + X-Total-Count |
| app/api/v1/endpoints/plans.py | +48/-6 | 对象封装 + 分页/搜索/排序 |
| app/api/v1/endpoints/agents.py | +58/-10 | 对象封装 + 分页/搜索/排序 + module 过滤 |
| **Total** | **+146/-21** | |

## 验收标准

- [x] Runs 返回数组 + X-Total-Count 响应头
- [x] Plans 返回 {plans, total, limit, offset}
- [x] Agents 返回 {agents, total, limit, offset}
- [x] search/q 参数兼容
- [x] 排序字段白名单（防 SQL injection）
- [x] 非法排序字段自动回退默认值
- [x] 分页参数统一 (limit/offset)
- [x] Python 语法检查通过

## 后续

- Engine/Registry 其他端点（POST/PUT/DELETE）保持不变
- 前端适配 Plans/Agents 新响应格式
- 可选：缓存层（Redis，TTL 5min）
