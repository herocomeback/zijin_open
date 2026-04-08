# Agent / Plan 存储契约（内部版）

## 1. 目的

我们通过 Meta-Agent 生成 Agent，通过 Plan-Architect 生成 Plan。部分 Agent 需要持久化状态（业务实体、记忆、索引）。本设计明确平台如何提供存储，使：

- Agent 不需自备数据库实例，直接使用平台存储 API/SDK。
- 存储访问可控（权限、隔离、审计），并随发布/版本治理演进。
- Plan 编排专注 IO 链路，不必嵌入“数据库步骤”，但能校验存储契约。

## 2. 关键结论

1) 存储是平台能力，Agent 不自管数据库实例。  
2) 是否需要存储由 Meta-Agent 在生成阶段声明；默认无存储。  
3) Plan-Architect 自身不需要存储，但应校验 Plan 中 Agent 的存储依赖与作用域。  
4) 默认保持 release 级作用域，防止 latest 漂移影响数据语义。

## 3. Agent 侧存储需求声明

### 3.1 声明模型

内部分层的命名空间（namespace）：

- `prod/<site_id>/<agent_key>/<release>/<collection>` — 生产。  
- `sandbox/<user_or_team>/<agent_key>/<release>/<collection>` — 调试/未绑站点，必须 TTL。  
- （可选未来）`global/...` — 需审批。

声明字段（概念）：

- `enabled`：是否需要存储（默认 false）  
- `scope`：隔离与版本策略（默认 site + release）  
- `collections`：逻辑集合列表（推荐）  
- `external_data_sources`：可选外部源（需管理员配置）

示例：

```yaml
storage_requirements:
  enabled: true
  scope:
    isolation: site    # site|global
    versioning: release  # release|latest
  collections:
    - name: articles
      schema:
        type: object
        required: [id, title, content, status]
        properties:
          id: { type: string }
          title: { type: string, maxLength: 200 }
          content: { type: string }
          status: { type: string, enum: [draft, published] }
          tags: { type: array, items: { type: string } }
      indexes:
        - fields: [status]
        - fields: [tags]
      unique:
        - fields: [id]
      lifecycle:
        ttl_days: 90
  external_data_sources: []
```

### 3.2 默认策略

- 未声明时 `enabled: false`。  
- 如果启用，默认 release 作用域（不建议 latest 直写）。

## 4. 存储类型（平台侧）

1) 逻辑集合（默认）  
   - Postgres JSONB，有限查询 DSL，支持 schema 校验、索引。  
2) 托管物理表（少量白名单）  
   - 需复杂约束/事务/高并发筛选时使用，DDL 仅由平台发布执行。  
3) 外部数据源（可选）  
   - 由平台托管凭证与审计。  
4) 对象存储（MinIO）  
   - 大体量/二进制，通过预签名 URL 访问，命名空间与集合对齐，可选元数据表。

## 5. 隔离、安全、治理

### 5.1 命名空间

通用（概念）：`<env>/<site_id>/<producer_type>/<producer_key>/<producer_version>/<collection>`  
内部简化：`prod/<site_id>/<agent_key>/<release>/<collection>`；`sandbox/<user_or_team>/<agent_key>/<release>/<collection>`。

### 5.2 权限

- 最小权限：按集合或对象前缀授予读/写/追加。  
- 禁止直接 SQL；仅通过平台 API/SDK。  
- 全量审计：`agent_key/agent_version/plan_id/run_id/user/time/op/namespace/key`。

### 5.3 版本与演进

- schema 绑定 Agent 版本；发布阶段注册/升级集合或执行受控迁移（物理表）。  
- 回滚策略由 Agent 声明（读旧写新或严格隔离）。

## 6. 与 Plan-Architect 的关系

- Plan-Architect 不内置“存储节点”，仅在校验阶段检查：  
  - 跨步骤隐式存储耦合；  
  - 长跑/重试需持久中间态；  
  - 命名空间/版本匹配。  
- 存储仍是 Agent 内部契约，Plan 只做 IO 编排。

## 7. 平台存储 API + SDK（内部版）

### 7.1 集合 API（PostgreSQL）

- `put(namespace, key, data)`：JSONB upsert，校验 schema，审计。  
- `get(namespace, key)`：按主键取一条。  
- `delete(namespace, key)`：删除。  
- `query(namespace, filters, sort, limit, offset)`：支持 `= / in / range`，分页有上限，必须带 namespace。  
- 可选 `increment(namespace, key, field, delta)`：简单计数。

### 7.2 对象 API（MinIO）

- `get_upload_url(namespace, key, content_type, size_hint?)`：预签名上传。  
- `get_download_url(namespace, key, expires_in?)`：预签名下载。  
- （可选）`register_blob(namespace, key, uri, size, sha256, content_type)`：若启用元数据表。

### 7.3 SDK 保证

- Token 绑定命名空间与权限（集合级 / 前缀级）。  
- 所有调用必须显式 namespace。  
- 审计上下文自动注入：`agent_key/agent_version/run_id/user`。  
- 错误码：Unauthorized、SchemaValidationError、NotFound（配额/限流预留）。

## 8. 物理模型（简化）

1) `agent_collections`  
   - 字段：`id`，`namespace`（唯一），`env`，`scope_type`（prod|sandbox），`scope_ref`（site_id 或 user/team），`agent_key`，`agent_version`，`collection`，`schema`(JSONB，可选)，`indexes`(JSONB，可选)，`ttl_days`(可空)，`created_at/updated_at`。  
   - 用途：声明 + 索引/TTL 管理。

2) `agent_collection_records`  
   - 字段：`id`(bigserial)，`namespace`，`key`，`data`(JSONB)，`version_tag`(可选)，`created_at/updated_at`，`expires_at`(可空)。  
   - 约束/索引：`UNIQUE(namespace, key)`；`(namespace, expires_at)`；可选 `(namespace, updated_at)`；后续可按 hash(namespace) 或时间分区。

3) （可选）`agent_blobs`  
   - 字段：`id`，`namespace`，`key`，`uri`，`size_bytes`，`sha256`，`content_type`，`created_at`。  
   - 仅在需要对象元数据查询时启用；否则直接用 MinIO 路径。

### 8.1 索引治理

- 仅创建在 `agent_collections.indexes` 声明且预批准的字段索引。  
- 所有查询必须包含 `namespace`。  
- TTL 通过 `expires_at` + 定时清理；sandbox 必填 TTL。

## 9. 发布与资源发放

1) Meta-Agent 在生成的 Agent 规范中输出 `storage_requirements`。  
2) 发布流水线：  
   - 创建/更新 `agent_collections`，执行 schema 校验钩子；  
   - 按声明创建受限索引（`agent_collection_records`）；  
   - 分配 namespace + token（prod 或 sandbox）；  
   - 对象存储分配前缀与签名策略。  
3) 运行时：Agent 仅用 SDK + token 访问，无直连 DB/MinIO 凭证。  
4) Plan-Architect：只校验 stateful Agent 的作用域一致性，不落存储。

## 10. 数据生命周期（暂不做配额）

- Sandbox：必须 TTL，定期清理，不可自动提升为 prod。  
- Prod：可选 TTL；可在删除前归档到 MinIO（JSON/Parquet）。  
- 备份：沿用 PG 备份；MinIO 开启版本化或生命周期以便恢复。

## 11. 运维指引（内部）

- 优先无存储；确需存储先用逻辑集合（JSONB + schema + namespace 隔离）。  
- 仅在确有强约束/高并发筛选时申请托管物理表。  
- 外部数据源属集成范畴：凭证托管、最小权限、审计、网络隔离。  
- 监控：QPS/错误率/慢查询；MinIO 上传失败率；过期清理。  
- 分区/归档：必要时对 `agent_collection_records` 做分区，热冷分层，防表膨胀。

## 12. 未决问题

- 是否需要 Plan 级命名空间以提升可重现性？  
- 配额（容量/QPS）与 UI 呈现何时引入？  
- 查询 DSL 是否标准化，还是先限定键查/轻过滤？  
- 如何为 stateful Agent 提供测试/夹具/回放能力？
