# 2025 Q4 架构增强 - Docker 集成测试追踪

> 本文档用于追踪 2025 Q4 架构增强功能的集成测试进度。测试环境要求完全基于 Docker Compose 构建，模拟生产环境部署。

## 一、测试环境准备

### 1.1 前置要求
- [ ] Docker Desktop / Docker Engine (v24+)
- [ ] Docker Compose (v2.20+)
- [ ] 本地 `.env` 配置文件已就绪 (参考 `.env.example`)

### 1.2 环境重置与启动
为了确保测试环境的纯净性，建议每次完整测试前执行以下重置步骤：

```bash
# 1. 停止并移除所有容器、网络和卷 (慎用：会清空数据库)
docker-compose down -v

# 2. 重新构建所有镜像 (确保包含最新代码)
docker-compose build --no-cache

# 3. 启动服务 (后台运行)
docker-compose up -d

# 4. 检查容器状态 (等待所有服务 healthcheck 通过)
docker-compose ps
```

**预期状态**：
- `zijin_db` (postgres): healthy
- `zijin_redis`: running
- `zijin_llm_gateway`: healthy
- `zijin_backend`: running (端口 8000)
- `zijin_worker`: running
- `zijin_frontend`: running (端口 3000)
- `zijin_chroma`: running (端口 8001)
- `zijin_minio`: running (端口 9000/9001)

---

## 二、冒烟测试 (Smoke Testing)

验证核心服务是否正常连通。

- [ ] **数据库连接**: Backend 能成功连接 Postgres 并完成 Alembic 迁移。
- [ ] **LLM Gateway**: 访问 `http://localhost:8888/health` 返回 200。
- [ ] **Backend API**: 访问 `http://localhost:8000/docs` 能打开 Swagger UI。
- [ ] **Frontend UI**: 访问 `http://localhost:3000` 能加载登录页/仪表盘。
- [ ] **Console Smoke Script**: 运行 `scripts/smoke/run_console_smoke.sh` (需确保脚本适配 docker 环境或在宿主机配置好 host)

---

## 三、功能验证清单 (Functional Testing)

### 3.1 Plan DSL & 引擎增强 (E1)
- [ ] **Plan 级 LLM 策略**:
    - 创建包含 `llm_policies` 的 Plan。
    - 运行 Plan，验证 Agent 是否使用了指定的模型 (查看 Gateway 日志或 Trace)。
- [ ] **显式 IO 映射**:
    - 创建使用 `inputs`/`outputs` 显式声明数据流的 Plan。
    - 运行 Plan，验证下游 Agent 是否正确接收到了上游数据。
    - 验证 Plan Editor 可视化连线是否显示。
- [ ] **并行执行**:
    - 创建包含 `parallel` 块的 Plan (例如并行生成中英文草稿)。
    - 运行 Plan，观察日志确认步骤是并发执行的。
    - 测试 `on_error: fail_fast` 和 `continue` 的行为差异。

### 3.2 盘古智能编排 (E2)
- [ ] **智能生成**:
    - 在 Plan Editor 中使用“盘古生成”功能，输入自然语言需求 (例如“写一篇关于高血压的科普文章”)。
    - 验证生成的 Plan 是否合理 (包含正确的 Agent、IO 映射)。
    - 验证生成的 Plan 能否成功运行。

### 3.3 外部 Agent 生态 (E3)
- [ ] **Agent 注册**: 模拟外部 Agent 调用 `/api/v1/agents/register` 接口注册。
- [ ] **健康检查**:
    - 验证 Agent 列表页显示心跳状态。
    - 手动触发 Agent 心跳检测，确认状态更新。
    - 模拟 Agent 离线 (停止对应容器或 Mock 服务)，验证状态变为 `degraded` / `offline`。

### 3.4 鸿钧能力扩展 (E5)
- [ ] **内容效果闭环**:
    - 调用 API 上报内容效果数据 (`POST /metrics/content-performance`)。
    - 在 Insights 页面查看生成的洞见。
    - 在站点详情页查看内容效果 Tab。
- [ ] **成本管控**:
    - 运行数次 Plan 产生 Token 消耗。
    - 查看 Dashboard 成本趋势图。
    - 查看站点详情页的成本报表。
    - (可选) 触发成本预警阈值，验证系统行为。

### 3.5 内容资产与合规 (E6, E7, E8)
- [ ] **素材库**: 上传图片/文本素材，验证列表显示和预览。
- [ ] **知识库**: 创建知识库，上传文档，验证 RAG 检索 (可在 Plan 中使用 RAG)。
- [ ] **人工审核**:
    - 运行包含 `type: approval` 节点的 Plan。
    - 验证 Run 暂停在审核节点。
    - 在审核工作台进行“通过”或“拒绝”操作，验证流程继续或终止。
- [ ] **合规检查**:
    - 配置敏感词库。
    - 运行包含敏感词的内容生成 Plan。
    - 验证合规报告生成，且 Run 详情页显示警告/阻断。

### 3.6 调度与多站点 (E9, E10)
- [ ] **依赖调度**: 配置 Plan B 依赖 Plan A 完成后触发，验证联动执行。
- [ ] **动态频率**: 启用动态调度，验证下一次执行时间是否根据效果分调整。
- [ ] **站点组**: 创建站点组，添加成员站点。
- [ ] **Plan 共享**: 设置 Plan 可见性为 `site_group`，验证同组站点可见。
- [ ] **Dashboard 对标**: 查看对标视图，确认同组站点数据对比。

### 3.7 前端交互优化 (E4)
- [ ] **Run 重试**: 对失败的 Run 点击“从失败节点重试”，验证新 Run 创建及起始点。
- [ ] **Insights 处理**: 对洞见点击“标记已处理”，验证状态更新。
- [ ] **Cron 可读性**: 调度器列表显示 Cron 的人类可读描述。
- [ ] **Diff 视图**: Plan 版本对比显示 Side-by-Side 差异。
- [ ] **宪法编辑**: 站点配置页 JSON 编辑器支持高亮和格式化。
- [ ] **其他**: 深色模式切换、Gateway 权重图表显示。

---

## 四、问题追踪 (Issue Tracking)

| ID | 模块 | 问题描述 | 状态 | 修复 PR/Commit |
|----|------|----------|------|----------------|
| Bug-001 | Example | (示例) 某些 Agent 在 Docker 内部无法解析 Gateway 地址 | Open | - |

---

## 五、测试总结

- **测试开始时间**: YYYY-MM-DD
- **测试结束时间**: YYYY-MM-DD
- **通过率**: 0%
- **结论**: (待评估 - Release / Fix Required)

