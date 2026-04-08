# 000 - 用户旅程（User Journeys）

本文以用户故事方式，串联平台核心路径，确保前后端对期望体验达成一致理解。

## 运营官·小张的一天（执行与追溯）
1. 登录控制台 → 进入“仪表盘”，查看昨日/今日 Runs 成功率与成本。
2. 切换到“运行台”，筛选某站点 Runs，发现一条失败记录，进入详情查看 Trace：
   - 展开 `scribe_blog_writer.scribe_core_writer` 节点，查看 IO 摘要与错误信息。
   - 点击“从此节点重试”（预留），系统发起一次新的补偿 Run。
3. 回到“运行台”列表，实时观察新 Run 的事件流（SSE），确认成功完成。
4. 切换“智慧书阁”，查看鸿钧最新洞见，采纳“增加权威外链”的建议，记录行动项。

关联核心 API：
- `GET /api/v1/engine/runs`（列表筛选）
- `GET /api/v1/engine/runs/{id}`（运行详情）
- `GET /api/v1/engine/runs/{id}/events`（Trace 事件）
- `POST /api/v1/engine/runs/{id}/retry`（预留：从节点/运行重试）

## 主编·李女士的一天（计划与治理）
1. 登录 → “计划管理”，新建营销活动 Plan：
   - 选择“由 AI 辅助生成”，描述“双十一大促内容矩阵”。
   - 接收盘古生成的 Plan 草案，进入拓扑编辑器微调步骤与条件，并保存为 `plan_campaign_double11` v1.0。
2. 在“站点管理”，将某站点默认计划设置为该 Plan；同时在“调度中心”（预留）创建 CRON：每周一/三/五 9:00 触发，输入源选择“主题队列”。
3. 切换“神祇名录”，册封一个新 `scribe` Agent 版本为 `stable`，并将旧版本标记为 `deprecated`。
4. 回到“仪表盘”，确认调度创建成功与即将运行的计划列表。

关联核心 API：
- `POST /api/v1/registry/plans`（创建 Plan）
- `PUT /api/v1/registry/plans/{id}`（编辑 Plan 定义/状态）
- `GET /api/v1/registry/agents`（查看可用神祇/版本/状态）
- `POST /api/v1/scheduler/jobs`（预留：创建调度任务）

## 平台管理员·王工的一天（平台与安全）
1. 校验“安全白皮书”要求：CORS 白名单、API Token 更换、数据库备份策略执行情况。
2. 查看“神祇名录”，关注心跳状态：某 `oracle` 显示 `unhealthy`，联系该团队恢复。
3. 通过 ADR-007 执行方案，新增一个 Worker 实例提升吞吐；观察 Redis 队列深度与系统稳定性。

关联核心 API / 运维动作：
- `GET /api/v1/registry/agents?status=stable`（名录健康概览）
- `POST /api/v1/registry/agents/{id}/heartbeat`（预留：上报心跳）
- Compose：新增 `backend-worker` 实例；监控 Redis 指标

---

本旅程仅为样例，后续可加入“新站点冷启动”“A/B 测试计划”等情节。
