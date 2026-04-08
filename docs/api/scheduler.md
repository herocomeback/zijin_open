# 调度中心 API（预留草案）

> 说明：本 API 作为 v1.1 功能预留，v1.0 可手动触发。

## 概念
- Job：定时任务定义
- Input Source：输入源（主题队列/AI 动态选题）

## 端点
- `GET /api/v1/scheduler/jobs` → Job[]
- `POST /api/v1/scheduler/jobs` → 创建 Job
- `GET /api/v1/scheduler/jobs/{id}` → Job
- `PUT /api/v1/scheduler/jobs/{id}` → 更新 Job
- `DELETE /api/v1/scheduler/jobs/{id}` → 删除 Job
- `POST /api/v1/scheduler/jobs/{id}/run` → 立即触发

## Job 模型（草案）
```json
{
  "id": "uuid",
  "name": "健康网每周三更",
  "site_id": "uuid",
  "plan_id": "uuid",
  "cron": "0 9 * * 1,3,5",
  "input_source": {
    "type": "queue|ai",
    "config": {"queue_id": "..."}
  },
  "status": "active|paused",
  "next_run_at": "2025-01-01T09:00:00Z",
  "created_at": "...",
  "updated_at": "..."
}
```

## 行为
- 到时刻 → 后端调用 `POST /engine/runs` 启动一次运行
- 失败策略：记录错误并告警；不阻塞后续排程

