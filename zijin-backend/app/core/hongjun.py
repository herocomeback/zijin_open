"""
鸿钧学习器：负责分析 Run 历史并产出洞见
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from statistics import mean
from typing import Any, Dict, List, Optional, Sequence
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.db import models


@dataclass
class _InsightSpec:
    """内部使用的洞见描述"""

    title: str
    description: str
    severity: str
    status: str = "open"
    tags: List[str] = field(default_factory=list)
    primary_metric: Optional[str] = None
    next_action: Optional[str] = None
    fingerprint: Optional[str] = None
    run_id: Optional[UUID] = None
    plan_id: Optional[UUID] = None
    site_id: Optional[UUID] = None
    meta: Optional[Dict[str, Any]] = None


class HongjunLearner:
    """鸿钧学习器 - 运行历史分析器"""

    def __init__(self, db: Session):
        self._db = db

    # ---------- Run 粒度 ----------

    def analyze_run(self, run_id: UUID) -> None:
        """分析单次运行并生成 Run 粒度洞见"""
        run = (
            self._db.query(models.Run)
            .filter(models.Run.id == run_id)
            .first()
        )
        if not run:
            return

        # 清理旧的 run 级洞见
        self._db.query(models.Insight).filter(models.Insight.run_id == run.id).delete()

        specs: List[_InsightSpec] = []
        metrics = run.metrics or {}
        total_cost = float(metrics.get("total_cost_usd") or 0.0)
        latency_ms = float(metrics.get("latency_ms") or metrics.get("total_latency_ms") or 0.0)
        duration_ms = float(run.duration_ms or 0.0)

        if run.status == "failed":
            specs.append(
                _InsightSpec(
                    title="运行失败告警",
                    description=f"运行 {run.id} 在站点 {run.site_id} 上失败：{(run.error or {}).get('message', '未知')}",
                    severity="critical",
                    tags=["runtime", "failure"],
                    next_action="检查失败节点日志，视情况重试",
                    fingerprint=f"run:{run.id}:failed",
                )
            )
        if run.status == "canceled":
            specs.append(
                _InsightSpec(
                    title="运行被取消",
                    description=f"运行 {run.id} 在执行过程中被取消，请确认是否存在长期占用的节点或重复调度。",
                    severity="warning",
                    tags=["runtime", "canceled"],
                    next_action="确认取消来源并评估是否需要重新执行",
                    fingerprint=f"run:{run.id}:canceled",
                )
            )

        baseline_cost = self._site_metric_baseline(run.site_id, metric="total_cost_usd", exclude_run=run.id)
        if total_cost >= 15 or (baseline_cost and total_cost >= baseline_cost * 1.5 and total_cost - baseline_cost >= 2):
            metric_label = f"${total_cost:.2f}"
            specs.append(
                _InsightSpec(
                    title="成本异常波动",
                    description=f"运行 {run.id} 的成本 {metric_label} 明显高于历史均值（≈${baseline_cost:.2f}）" if baseline_cost else f"运行 {run.id} 成本达到 {metric_label}",
                    severity="warning",
                    tags=["cost", "budget"],
                    primary_metric=metric_label,
                    next_action="检查高成本节点，评估是否需要限流或更换模型",
                    fingerprint=f"run:{run.id}:cost_spike",
                )
            )

        if duration_ms >= 300_000 or latency_ms >= 300_000:
            secs = max(duration_ms, latency_ms) / 1000
            specs.append(
                _InsightSpec(
                    title="运行耗时过长",
                    description=f"运行 {run.id} 耗时 {secs:.1f}s，超过 5 分钟阈值。",
                    severity="warning",
                    tags=["latency"],
                    primary_metric=f"{secs:.1f}s",
                    next_action="拆分长链路或优化慢节点提示词",
                    fingerprint=f"run:{run.id}:latency_spike",
                )
            )

        slowest_node = self._slowest_node(run.id)
        if slowest_node and slowest_node["latency_ms"] >= 120_000:
            node_secs = slowest_node["latency_ms"] / 1000
            specs.append(
                _InsightSpec(
                    title="慢节点检测",
                    description=f"节点 {slowest_node['node_id']} 耗时 {node_secs:.1f}s，为本次运行最慢节点。",
                    severity="info",
                    tags=["latency", "node"],
                    primary_metric=f"{node_secs:.1f}s",
                    next_action="检查该 Agent 的模型选择和输入大小",
                    fingerprint=f"run:{run.id}:slow_node:{slowest_node['node_id']}",
                )
            )

        if total_cost == 0 and run.status == "completed":
            specs.append(
                _InsightSpec(
                    title="零成本运行",
                    description=f"运行 {run.id} 完成但未记录任何成本，可能存在指标上报缺失。",
                    severity="info",
                    tags=["metrics"],
                    next_action="确认 Agent 是否正确回写 metrics",
                    fingerprint=f"run:{run.id}:missing_metrics",
                )
            )

        if not specs:
            return

        for spec in specs:
            record = models.Insight(
                site_id=spec.site_id or run.site_id,
                plan_id=spec.plan_id or run.plan_id,
                run_id=spec.run_id or run.id,
                title=spec.title,
                description=spec.description,
                severity=spec.severity,
                status=spec.status,
                tags=spec.tags,
                primary_metric=spec.primary_metric,
                next_action=spec.next_action,
                fingerprint=spec.fingerprint,
                source="hongjun",
                meta=spec.meta,
            )
            self._db.add(record)

    # ---------- Site 聚合 ----------

    def aggregate_insights(self, site_id: UUID) -> None:
        """聚合站点级别的长期趋势洞见"""
        runs = (
            self._db.query(models.Run)
            .filter(models.Run.site_id == site_id)
            .order_by(models.Run.created_at.desc())
            .limit(25)
            .all()
        )
        fingerprints = {
            "failure_rate": f"site:{site_id}:failure_rate",
            "latency_regression": f"site:{site_id}:latency_regression",
            "cost_regression": f"site:{site_id}:cost_regression",
        }

        if not runs:
            for key in fingerprints.values():
                self._resolve_insight(key)
            return

        failure_ratio = sum(1 for r in runs if r.status == "failed") / len(runs)
        if len(runs) >= 5 and failure_ratio >= 0.4:
            self._upsert_insight(
                fingerprint=fingerprints["failure_rate"],
                site_id=site_id,
                title="站点失败率偏高",
                description=f"最近 {len(runs)} 次运行有 {failure_ratio*100:.1f}% 失败，请检查 Plan 稳定性。",
                severity="critical",
                tags=["runtime", "failure"],
                primary_metric=f"{failure_ratio*100:.1f}%",
            )
        else:
            self._resolve_insight(fingerprints["failure_rate"])

        durations = [r.duration_ms for r in runs if r.duration_ms]
        if len(durations) >= 6:
            recent = durations[:3]
            historical = durations[3:]
            recent_avg = mean(recent)
            historical_avg = mean(historical)
            if historical_avg and recent_avg >= historical_avg * 1.3 and recent_avg >= 90_000:
                self._upsert_insight(
                    fingerprint=fingerprints["latency_regression"],
                    site_id=site_id,
                    title="运行耗时回归",
                    description="最近运行的平均耗时比历史值高出 30% 以上，建议检查慢节点。",
                    severity="warning",
                    tags=["latency"],
                    primary_metric=f"{recent_avg/1000:.1f}s vs {historical_avg/1000:.1f}s",
                )
            else:
                self._resolve_insight(fingerprints["latency_regression"])
        else:
            self._resolve_insight(fingerprints["latency_regression"])

        costs = [
            float((r.metrics or {}).get("total_cost_usd") or 0.0)
            for r in runs
            if (r.metrics or {}).get("total_cost_usd") is not None
        ]
        if len(costs) >= 6:
            recent = costs[:3]
            historical = costs[3:]
            recent_avg = mean(recent)
            historical_avg = mean(historical)
            if historical_avg and recent_avg >= historical_avg * 1.5 and recent_avg - historical_avg >= 2:
                self._upsert_insight(
                    fingerprint=fingerprints["cost_regression"],
                    site_id=site_id,
                    title="成本持续上升",
                    description="最近运行的平均成本显著高于历史水平，请检查模型路由和提示词。",
                    severity="warning",
                    tags=["cost"],
                    primary_metric=f"${recent_avg:.2f} vs ${historical_avg:.2f}",
                )
            else:
                self._resolve_insight(fingerprints["cost_regression"])
        else:
            self._resolve_insight(fingerprints["cost_regression"])

    # ---------- 内容效果分析 ----------

    def analyze_content_performance(self, perf_id: UUID) -> None:
        """分析单个内容的效果并生成洞见"""
        latest = self._db.query(models.ContentPerformance).get(perf_id)
        if not latest:
            return

        # 计算综合评分
        score = self._calculate_performance_score(latest)
        latest.performance_score = score
        self._db.add(latest)
        self._db.commit()

        # 获取上下文
        artifact_id = latest.artifact_id
        run_id = latest.run_id
        run = self._db.query(models.Run).get(run_id) if run_id else None
        
        # 与站点基线对比
        baseline = self._site_performance_baseline(latest.site_id)

        # 高表现内容洞见
        if baseline and score >= baseline * 1.5:
            self._upsert_insight(
                title="高表现内容",
                description=f"内容 {latest.url} 效果评分 {score:.1f}，显著高于站点均值 {baseline:.1f}",
                severity="info",
                tags=["content", "high_performer"],
                primary_metric=f"{score:.1f}",
                next_action="分析该内容的 Plan 参数，考虑作为模板推广",
                fingerprint=f"artifact:{artifact_id}:high_performer" if artifact_id else f"url:{latest.url}:high_performer",
                site_id=latest.site_id,
                run_id=run_id,
                plan_id=run.plan_id if run else None,
            )

        # 低表现内容洞见
        if baseline and score <= baseline * 0.5:
            self._upsert_insight(
                title="低表现内容预警",
                description=f"内容 {latest.url} 效果评分 {score:.1f}，低于站点均值 {baseline:.1f}",
                severity="warning",
                tags=["content", "low_performer"],
                primary_metric=f"{score:.1f}",
                next_action="检查内容质量、发布时间、关键词覆盖",
                fingerprint=f"artifact:{artifact_id}:low_performer" if artifact_id else f"url:{latest.url}:low_performer",
                site_id=latest.site_id,
                run_id=run_id,
                plan_id=run.plan_id if run else None,
            )

        # 趋势分析（如有多期数据）
        if artifact_id:
            performances = (
                self._db.query(models.ContentPerformance)
                .filter(models.ContentPerformance.artifact_id == artifact_id)
                .order_by(models.ContentPerformance.period_start.desc())
                .limit(2)
                .all()
            )
            if len(performances) >= 2:
                prev = performances[1]
                prev_score = prev.performance_score or self._calculate_performance_score(prev)
                
                if prev_score > 0 and score >= prev_score * 1.3:
                    self._upsert_insight(
                        title="内容热度上升",
                        description=f"内容 {latest.url} 近期效果提升 {((score/prev_score)-1)*100:.0f}%",
                        severity="info",
                        tags=["content", "trending"],
                        fingerprint=f"artifact:{artifact_id}:trending_up",
                        site_id=latest.site_id,
                        run_id=run_id,
                        plan_id=run.plan_id if run else None,
                    )

    def _calculate_performance_score(self, perf: models.ContentPerformance) -> float:
        """计算内容效果综合评分（0-100）"""
        # 加权评分模型（可配置）
        weights = {
            "pv": 0.2,
            "uv": 0.2,
            "avg_time_on_page": 0.25,
            "bounce_rate": 0.15,  # 反向指标
            "conversion_rate": 0.2,
        }
        score = 0.0
        if perf.pv:
            score += min(perf.pv / 1000, 1) * weights["pv"] * 100
        if perf.uv:
            score += min(perf.uv / 500, 1) * weights["uv"] * 100
        if perf.avg_time_on_page:
            score += min(perf.avg_time_on_page / 300, 1) * weights["avg_time_on_page"] * 100
        if perf.bounce_rate is not None:
            # bounce_rate 越低越好，假设 0.8 以上很差，0.2 以下很好
            # 简化：(1 - bounce_rate) * 100
            score += (1 - perf.bounce_rate) * weights["bounce_rate"] * 100
        if perf.conversion_rate:
            score += min(perf.conversion_rate / 0.05, 1) * weights["conversion_rate"] * 100
        return score

    def generate_optimization_suggestions(self, site_id: UUID) -> List[Dict]:
        """基于效果数据生成 Plan 优化建议（反哺盘古）"""
        # 找出高表现内容对应的 Run 参数
        high_performers = (
            self._db.query(models.ContentPerformance)
            .filter(models.ContentPerformance.site_id == site_id)
            .filter(models.ContentPerformance.performance_score >= 70)
            .order_by(models.ContentPerformance.performance_score.desc())
            .limit(10)
            .all()
        )

        suggestions = []
        if high_performers:
            # 分析高表现内容的共同特征
            run_ids = [p.run_id for p in high_performers if p.run_id]
            if run_ids:
                runs = self._db.query(models.Run).filter(models.Run.id.in_(run_ids)).all()
                # 提取 Plan 参数模式
                # 简单示例：统计最常用的 initial_input keys
                input_keys_counter = {}
                for run in runs:
                    if run.initial_input:
                        for k in run.initial_input.keys():
                            input_keys_counter[k] = input_keys_counter.get(k, 0) + 1
                
                common_keys = [k for k, v in input_keys_counter.items() if v >= len(runs) * 0.8]
                
                if common_keys:
                    suggestions.append({
                        "type": "plan_optimization",
                        "title": "高表现参数模式",
                        "description": f"高分内容普遍使用了以下输入参数：{', '.join(common_keys)}",
                        "patterns": {"common_input_keys": common_keys},
                    })
        return suggestions

    # ---------- 成本管控 ----------

    def generate_cost_report(self, site_id: UUID, period_days: int = 30) -> Dict:
        """生成站点成本报表"""
        since = datetime.utcnow() - timedelta(days=period_days)
        runs = (
            self._db.query(models.Run)
            .filter(models.Run.site_id == site_id)
            .filter(models.Run.created_at >= since)
            .all()
        )

        total_cost = sum(
            float((r.metrics or {}).get("total_cost_usd") or 0)
            for r in runs
        )

        # 按 Plan 分组
        by_plan = {}
        for run in runs:
            plan_id = str(run.plan_id)
            if plan_id not in by_plan:
                by_plan[plan_id] = {"cost": 0.0, "runs": 0}
            cost = float((run.metrics or {}).get("total_cost_usd") or 0)
            by_plan[plan_id]["cost"] += cost
            by_plan[plan_id]["runs"] += 1

        # 按日分组
        by_day = {}
        for run in runs:
            day = run.created_at.strftime("%Y-%m-%d")
            if day not in by_day:
                by_day[day] = 0.0
            by_day[day] += float((run.metrics or {}).get("total_cost_usd") or 0)

        return {
            "total_cost_usd": total_cost,
            "period_days": period_days,
            "run_count": len(runs),
            "avg_cost_per_run": total_cost / len(runs) if runs else 0,
            "by_plan": by_plan,
            "by_day": by_day,
        }

    def check_cost_threshold(self, site_id: UUID) -> None:
        """检查站点成本是否超过阈值"""
        site = self._db.query(models.Site).get(site_id)
        if not site:
            return

        # 从站点宪法读取成本阈值配置
        constitution = site.constitution or {}
        cost_limits = constitution.get("cost_limits", {})
        daily_limit = cost_limits.get("daily_usd")
        monthly_limit = cost_limits.get("monthly_usd")
        
        if not daily_limit and not monthly_limit:
            return

        # 计算当日/当月成本
        today = datetime.utcnow().date()
        month_start = today.replace(day=1)

        daily_cost = self._calculate_cost_since(site_id, datetime.combine(today, datetime.min.time())) if daily_limit else 0
        monthly_cost = self._calculate_cost_since(site_id, datetime.combine(month_start, datetime.min.time())) if monthly_limit else 0

        if daily_limit and daily_cost >= daily_limit * 0.8:
            self._upsert_insight(
                fingerprint=f"site:{site_id}:daily_cost_warning",
                site_id=site_id,
                title="日成本预警",
                description=f"今日成本 ${daily_cost:.2f} 已达到限额 ${daily_limit:.2f} 的 {daily_cost/daily_limit*100:.0f}%",
                severity="warning" if daily_cost < daily_limit else "critical",
                tags=["cost", "budget"],
                primary_metric=f"${daily_cost:.2f}/${daily_limit:.2f}",
                next_action="考虑暂停低优先级任务或启用模型降级策略",
            )
        else:
             self._resolve_insight(f"site:{site_id}:daily_cost_warning")

        if monthly_limit and monthly_cost >= monthly_limit * 0.8:
            self._upsert_insight(
                fingerprint=f"site:{site_id}:monthly_cost_warning",
                site_id=site_id,
                title="月成本预警",
                description=f"本月成本 ${monthly_cost:.2f} 已达到限额 ${monthly_limit:.2f} 的 {monthly_cost/monthly_limit*100:.0f}%",
                severity="warning" if monthly_cost < monthly_limit else "critical",
                tags=["cost", "budget"],
                primary_metric=f"${monthly_cost:.2f}/${monthly_limit:.2f}",
            )
        else:
            self._resolve_insight(f"site:{site_id}:monthly_cost_warning")

    def _calculate_cost_since(self, site_id: UUID, since: datetime) -> float:
        # 简单查询，实际可能需要更高效的聚合
        runs = (
            self._db.query(models.Run)
            .filter(models.Run.site_id == site_id)
            .filter(models.Run.created_at >= since)
            .all()
        )
        return sum(
            float((r.metrics or {}).get("total_cost_usd") or 0)
            for r in runs
        )

    def _site_performance_baseline(self, site_id: UUID) -> Optional[float]:
        """获取站点内容效果评分基线（平均值）"""
        rows = (
            self._db.query(models.ContentPerformance.performance_score)
            .filter(models.ContentPerformance.site_id == site_id)
            .filter(models.ContentPerformance.performance_score.isnot(None))
            .order_by(models.ContentPerformance.created_at.desc())
            .limit(50)
            .all()
        )
        scores = [r[0] for r in rows if r[0] is not None]
        if not scores:
            return None
        return mean(scores)

    # ---------- 站点对标 (E10-05) ----------

    def benchmark_site_performance(self, site_id: UUID) -> Dict:
        """与同组站点对标"""
        site = self._db.query(models.Site).get(site_id)
        if not site:
            return {"benchmark_available": False, "error": "Site not found"}

        # 获取站点所属的所有组
        memberships = self._db.query(models.SiteGroupMembership).filter(
            models.SiteGroupMembership.site_id == site_id
        ).all()
        group_ids = [m.group_id for m in memberships]

        if not group_ids:
            return {"benchmark_available": False, "error": "Site not in any group"}

        # 获取同组其他站点
        peer_sites = (
            self._db.query(models.Site)
            .join(models.SiteGroupMembership)
            .filter(models.SiteGroupMembership.group_id.in_(group_ids))
            .filter(models.Site.id != site_id)
            .distinct() # 去重，因为可能在多个组
            .all()
        )

        if not peer_sites:
            return {"benchmark_available": False, "error": "No peers in group"}

        # 计算各站点效果指标
        my_metrics = self._calculate_site_metrics(site_id)
        peer_metrics_list = [self._calculate_site_metrics(s.id) for s in peer_sites]
        
        # 过滤掉没有数据的 peer
        valid_peers = [m for m in peer_metrics_list if m.get("run_count", 0) > 0]

        return {
            "benchmark_available": True,
            "site_id": site_id,
            "group_count": len(group_ids),
            "peer_count": len(peer_sites),
            "my_metrics": my_metrics,
            "peer_avg": self._average_metrics(valid_peers),
            "ranking": self._calculate_ranking(my_metrics, valid_peers),
        }

    def _calculate_site_metrics(self, site_id: UUID) -> Dict[str, float]:
        """计算站点维度的核心指标"""
        # 过去 30 天
        since = datetime.utcnow() - timedelta(days=30)
        runs = (
            self._db.query(models.Run)
            .filter(models.Run.site_id == site_id)
            .filter(models.Run.created_at >= since)
            .all()
        )
        
        run_count = len(runs)
        if run_count == 0:
            return {"run_count": 0, "avg_score": 0, "avg_cost": 0, "success_rate": 0}

        # 成功率
        success_count = sum(1 for r in runs if r.status == "completed")
        success_rate = (success_count / run_count) * 100

        # 平均成本
        total_cost = sum(float((r.metrics or {}).get("total_cost_usd") or 0) for r in runs)
        avg_cost = total_cost / run_count

        # 内容平均分 (关联 ContentPerformance)
        # 这里简化处理，直接查 ContentPerformance
        scores = (
            self._db.query(models.ContentPerformance.performance_score)
            .filter(models.ContentPerformance.site_id == site_id)
            .filter(models.ContentPerformance.created_at >= since)
            .filter(models.ContentPerformance.performance_score.isnot(None))
            .all()
        )
        score_vals = [s[0] for s in scores]
        avg_score = mean(score_vals) if score_vals else 0.0

        return {
            "run_count": run_count,
            "avg_score": avg_score,
            "avg_cost": avg_cost,
            "success_rate": success_rate,
        }

    def _average_metrics(self, metrics_list: List[Dict[str, float]]) -> Dict[str, float]:
        """计算 peer 平均指标"""
        if not metrics_list:
            return {}
        
        keys = ["run_count", "avg_score", "avg_cost", "success_rate"]
        avg = {}
        for k in keys:
            vals = [m.get(k, 0) for m in metrics_list]
            avg[k] = mean(vals) if vals else 0
        return avg

    def _calculate_ranking(self, my: Dict[str, float], peers: List[Dict[str, float]]) -> Dict[str, str]:
        """计算排名 (e.g. Top 10%, Top 20%)"""
        if not peers:
            return {}
        
        all_metrics = peers + [my]
        count = len(all_metrics)
        
        rankings = {}
        keys = ["avg_score", "success_rate"] # 越高越好
        
        for k in keys:
            # 降序排列
            sorted_vals = sorted([m.get(k, 0) for m in all_metrics], reverse=True)
            my_val = my.get(k, 0)
            rank = sorted_vals.index(my_val) + 1
            percentile = (count - rank) / count * 100
            rankings[k] = f"Top {100 - percentile:.0f}%" if count > 1 else "N/A"
            
        # 成本越低越好
        sorted_cost = sorted([m.get("avg_cost", 0) for m in all_metrics])
        my_cost = my.get("avg_cost", 0)
        cost_rank = sorted_cost.index(my_cost) + 1
        cost_percentile = (count - cost_rank) / count * 100
        rankings["avg_cost"] = f"Top {100 - cost_percentile:.0f}%" if count > 1 else "N/A" # Lower cost is better rank? Usually "Top" implies good. Let's say "Cheaper than X%"
        
        return rankings

    # ---------- 内部工具 ----------

    def _site_metric_baseline(
        self,
        site_id: UUID,
        *,
        metric: str,
        limit: int = 10,
        exclude_run: Optional[UUID] = None,
    ) -> Optional[float]:
        query = (
            self._db.query(models.Run)
            .filter(models.Run.site_id == site_id)
            .filter(models.Run.status == "completed")
            .order_by(models.Run.created_at.desc())
        )
        if exclude_run:
            query = query.filter(models.Run.id != exclude_run)
        rows = query.limit(limit).all()
        values: List[float] = []
        for row in rows:
            metrics = row.metrics or {}
            if metric == "total_cost_usd":
                value = metrics.get("total_cost_usd")
            elif metric == "latency_ms":
                value = metrics.get("latency_ms") or metrics.get("total_latency_ms") or row.duration_ms
            else:
                value = None
            if value is not None:
                values.append(float(value))
        if not values:
            return None
        return mean(values)

    def _slowest_node(self, run_id: UUID) -> Optional[Dict[str, Any]]:
        events = (
            self._db.query(models.RunEvent)
            .filter(models.RunEvent.run_id == run_id)
            .filter(models.RunEvent.event_type == "node_completed")
            .all()
        )
        slowest: Optional[Dict[str, Any]] = None
        for event in events:
            payload = event.payload or {}
            metrics = payload.get("metrics") or {}
            latency = metrics.get("latency_ms")
            if latency is None:
                continue
            latency_val = float(latency)
            if not slowest or latency_val > slowest["latency_ms"]:
                slowest = {
                    "node_id": event.node_id or "",
                    "latency_ms": latency_val,
                }
        return slowest

    def _upsert_insight(
        self,
        *,
        fingerprint: str,
        site_id: UUID,
        title: str,
        description: str,
        severity: str,
        tags: Sequence[str],
        primary_metric: Optional[str] = None,
        next_action: Optional[str] = None,
        run_id: Optional[UUID] = None,
        plan_id: Optional[UUID] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        record = (
            self._db.query(models.Insight)
            .filter(models.Insight.fingerprint == fingerprint)
            .first()
        )
        now = datetime.utcnow()
        tags_list = list(tags)
        if record:
            record.title = title
            record.description = description
            record.severity = severity
            record.status = "open"
            record.tags = tags_list
            record.primary_metric = primary_metric
            record.next_action = next_action
            record.site_id = site_id
            if run_id: record.run_id = run_id
            if plan_id: record.plan_id = plan_id
            if meta: record.meta = meta
            record.source = "hongjun"
            record.updated_at = now
            record.resolved_at = None
        else:
            record = models.Insight(
                site_id=site_id,
                run_id=run_id,
                plan_id=plan_id,
                title=title,
                description=description,
                severity=severity,
                status="open",
                tags=tags_list,
                primary_metric=primary_metric,
                next_action=next_action,
                fingerprint=fingerprint,
                source="hongjun",
                meta=meta,
            )
            self._db.add(record)

    def _resolve_insight(self, fingerprint: str) -> None:
        if not fingerprint:
            return
        record = (
            self._db.query(models.Insight)
            .filter(models.Insight.fingerprint == fingerprint)
            .first()
        )
        if record and record.status != "resolved":
            record.status = "resolved"
            record.resolved_at = datetime.utcnow()
            record.updated_at = record.resolved_at
