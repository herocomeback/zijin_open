# 006 - MinIO 作为数据湖与冷归档存储

Status: accepted
Date: 2025-11-18

## 决策
使用 MinIO 存储 artifacts 与 run_events 冷归档（JSONL/Parquet），成为数据湖入口，后续支持 Trino/Spark/Athena 分析。

## 背景
海量历史事件与产物需要低成本持久化，并支持灵活的离线计算。

## 方案
- 桶：`artifacts`（产物）与 `archive`（归档）
- 命名：`{site_id}/{run_id}/{agent}/{version}/{name}.{ext}`
- 安全：桶私有；必要资源通过 CDN 暴露；生命周期策略控制成本

## 取舍
- 优点：低成本、可扩展、与大数据生态良好兼容
- 风险：对象一致性与元数据管理需约束；权限管理需严格
