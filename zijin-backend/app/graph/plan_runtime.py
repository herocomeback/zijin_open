"""
Plan Runtime (白皮书版)：
- 读取 site_plan_versions + site_plan_dependencies + atomic_agent_versions
- 解析 Plan DSL（YAML/JSON）并构造执行拓扑
- 占位执行：串行遍历 dependencies，模拟调用并写入事件与 output_data

后续可替换为真实 LangGraph 执行。
"""
from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

import yaml
from sqlalchemy.orm import Session

from app.db import models
from app.services.atomic_invoker import AtomicInvoker, AtomicInvokeError

logger = logging.getLogger(__name__)


class PlanRuntimeError(Exception):
    pass


class StepExecutionError(Exception):
    def __init__(self, step_id: str, message: str):
        super().__init__(message)
        self.step_id = step_id


class PlanRuntime:
    def __init__(self, db: Session, plan_run: models.PlanRun):
        self.db = db
        self.plan_run = plan_run
        self.plan_version = (
            db.query(models.SitePlanVersion)
            .filter(models.SitePlanVersion.id == plan_run.plan_version_id)
            .first()
        )
        if not self.plan_version:
            raise PlanRuntimeError("Plan version not found")
        self.dependencies = (
            db.query(models.SitePlanDependency)
            .filter(models.SitePlanDependency.plan_version_id == self.plan_version.id)
            .order_by(models.SitePlanDependency.step_order.asc().nulls_last())
            .all()
        )
        self.output: Dict[str, Any] = {}
        self.input_data = plan_run.input_data or {}
        # 记录步骤错误，用于 on_error 策略
        self.step_errors: Dict[str, str] = {}
        # 运行级指标累积
        self.metrics = {
            "total_cost_usd": 0.0,
            "total_tokens": 0,
        }
        self.budget = self._read_budget()

    def _read_budget(self) -> Dict[str, Any]:
        definition = self._parse_definition()
        policies = definition.get("policies", {}) if isinstance(definition, dict) else {}
        budget = policies.get("budget", {}) if isinstance(policies, dict) else {}
        return {
            "max_cost_usd": budget.get("max_cost_usd"),
            "max_latency_ms": budget.get("max_latency_ms"),
            "step_timeout_sec": budget.get("step_timeout_sec"),
        }

    def _check_budget(self, step_id: Optional[str] = None) -> None:
        max_cost = self.budget.get("max_cost_usd")
        if max_cost is not None and self.metrics.get("total_cost_usd", 0) > max_cost:
            self._record_event(
                "budget_exceeded",
                node_id=step_id,
                payload={
                    "type": "cost",
                    "current": self.metrics.get("total_cost_usd", 0),
                    "limit": max_cost,
                },
            )
            raise PlanRuntimeError(f"Budget exceeded: {self.metrics['total_cost_usd']} > {max_cost}")
        # 延迟检查（如果设置了 max_latency_ms）
        max_latency = self.budget.get("max_latency_ms")
        if max_latency is not None and self.plan_run.started_at:
            elapsed_ms = (datetime.utcnow() - self.plan_run.started_at).total_seconds() * 1000
            if elapsed_ms > max_latency:
                self._record_event(
                    "budget_exceeded",
                    node_id=step_id,
                    payload={
                        "type": "latency",
                        "current_ms": elapsed_ms,
                        "limit_ms": max_latency,
                    },
                )
                raise PlanRuntimeError(f"Latency budget exceeded: {elapsed_ms}ms > {max_latency}ms")

    def _record_event(self, event_type: str, *, node_id: Optional[str] = None, payload: Optional[Dict[str, Any]] = None) -> None:
        evt = models.PlanRunEvent(
            run_id=self.plan_run.id,
            event_type=event_type,
            node_id=node_id,
            payload=payload,
        )
        self.db.add(evt)
        self.db.flush()

    def _parse_definition(self) -> Dict[str, Any]:
        definition_text = self.plan_version.definition
        try:
            # 尝试 YAML/JSON 解析
            return yaml.safe_load(definition_text)
        except Exception:
            try:
                return json.loads(definition_text)
            except Exception as exc:
                raise PlanRuntimeError(f"Plan definition parse failed: {exc}") from exc

    def _is_cancelled(self) -> bool:
        """
        检查是否已取消
        优先检查 DB 状态，其次检查 Redis cancel key（如果存在）
        """
        # 刷新 run 状态
        self.db.refresh(self.plan_run)
        # 检查 DB 中是否被标记取消
        if self.plan_run.status == "canceled":
            return True
        
        # 检查 Redis cancel key（worker 可能设置了取消信号）
        try:
            from app.services.plan_run_queue import is_plan_run_canceled
            if is_plan_run_canceled(self.plan_run.id):
                # 发现取消信号，更新 DB 状态
                self.plan_run.status = "canceled"
                self.plan_run.completed_at = datetime.utcnow()
                self.db.add(self.plan_run)
                self.db.commit()
                return True
        except Exception:
            # Redis 检查失败不影响执行，只记录日志
            pass
        
        return False

    def _next_steps(self, definition: Dict[str, Any]) -> List[Dict[str, Any]]:
        steps = definition.get("steps")
        if isinstance(steps, list) and steps:
            return steps
        # 回退：用 dependencies 作为串行步骤
        result = []
        for dep in self.dependencies:
            result.append(
                {
                    "id": dep.step_id or dep.alias_in_plan or dep.agent_version_tag,
                    "agent": dep.agent_version_tag,
                    "alias": dep.alias_in_plan,
                }
            )
        return result

    async def _invoke_agent(self, step_id: str, step: Dict[str, Any], agent_ref: str, inputs: Dict[str, Any]) -> Dict[str, Any]:
        """
        调用原子 Agent（atomic_agents 域）。若不存在则报错。
        """
        try:
            invoker = AtomicInvoker(db=self.db)
            timeout_sec = step.get("timeout_sec")
            retries_cfg = step.get("retries", {}) or {}
            max_attempts = retries_cfg.get("max_attempts", 1)
            backoff = retries_cfg.get("backoff", 1.0)
            entry_point = step.get("entry_point") or step.get("endpoint")
            if timeout_sec is None and self.budget.get("step_timeout_sec"):
                timeout_sec = self.budget.get("step_timeout_sec")

            return await invoker.invoke(
                agent_ref=agent_ref,
                payload=inputs,
                metadata={"step_id": step_id},
                endpoint=entry_point,
                timeout=timeout_sec,
                max_attempts=max_attempts,
                backoff_base=backoff if isinstance(backoff, (int, float)) else 1.0,
            )
        except AtomicInvokeError as exc:
            raise StepExecutionError(step_id, str(exc)) from exc

    def _resolve_inputs(self, step: Dict[str, Any]) -> Dict[str, Any]:
        """
        输入映射：
        - 支持 $.input.xxx 读取 run.input_data
        - 支持 $.steps.<id>.* 读取上一步输出
        - 其他值按原样返回（常量）
        """
        inputs_cfg = step.get("inputs") or {}
        resolved = dict(self.input_data)
        if isinstance(inputs_cfg, dict):
            for key, value in inputs_cfg.items():
                if isinstance(value, str) and value.startswith("$."):
                    resolved[key] = self._get_path_value(value)
                else:
                    resolved[key] = value
        return resolved

    def _get_path_value(self, path: str) -> Any:
        """
        增强 JSONPath 支持：
        - $.input.xxx - 读取 run.input_data
        - $.steps.<step_id>.output.<field> - 读取上一步输出
        - $.steps.<step_id> - 读取整个步骤输出对象
        - $.ctx.xxx - 读取运行上下文（run_id, plan_id, site_id 等）
        - $.metrics.xxx - 读取运行级指标（total_cost_usd, total_tokens）
        """
        if path.startswith("$.input."):
            key = path.replace("$.input.", "", 1)
            return self.input_data.get(key)
        if path.startswith("$.steps."):
            rest = path.replace("$.steps.", "", 1)
            parts = rest.split(".")
            if not parts:
                return None
            step_id = parts[0]
            data = self.output.get(step_id) or {}
            if len(parts) == 1:
                return data
            cur: Any = data
            for p in parts[1:]:
                if isinstance(cur, dict):
                    cur = cur.get(p)
                else:
                    return None
            return cur
        if path.startswith("$.ctx."):
            key = path.replace("$.ctx.", "", 1)
            ctx = {
                "run_id": str(self.plan_run.id),
                "plan_version_id": str(self.plan_version.id),
                "site_id": str(self.plan_run.site_id) if self.plan_run.site_id else None,
                "thread_id": self.plan_run.thread_id,
            }
            return ctx.get(key)
        if path.startswith("$.metrics."):
            key = path.replace("$.metrics.", "", 1)
            return self.metrics.get(key)
        return None

    async def _execute_step(self, step: Dict[str, Any]) -> Tuple[str, Dict[str, Any]]:
        node_id = step.get("id") or step.get("alias") or step.get("agent")
        agent_ref = step.get("agent")
        if not agent_ref:
            raise StepExecutionError(node_id or "unknown", "agent is required")

        inputs = self._resolve_inputs(step)
        self._record_event(
            "step_started",
            node_id=node_id,
            payload={"agent": agent_ref},
        )
        self.db.commit()

        try:
            self._check_budget()
            result = await self._invoke_agent(node_id, step, agent_ref, inputs)
            # 默认把 output 字段存入 steps
            output_obj = result.get("output", result)
            self.output[node_id] = output_obj
            # 累加 metrics
            metrics = result.get("metrics") or {}
            if isinstance(metrics, dict):
                cost = metrics.get("total_cost_usd") or metrics.get("cost_usd") or 0
                tokens = metrics.get("total_tokens") or metrics.get("tokens") or 0
                try:
                    self.metrics["total_cost_usd"] += float(cost or 0)
                except Exception:
                    pass
                try:
                    self.metrics["total_tokens"] += int(tokens or 0)
                except Exception:
                    pass
            self._record_event(
                "step_completed",
                node_id=node_id,
                payload={"output_keys": list(output_obj.keys()) if isinstance(output_obj, dict) else []},
            )
            self.db.commit()
            return node_id, result
        except StepExecutionError as exc:
            self.step_errors[node_id] = str(exc)
            on_error = step.get("on_error", "fail")
            self._record_event(
                "step_failed",
                node_id=node_id,
                payload={"error": str(exc), "on_error": on_error},
            )
            self.db.commit()
            if on_error == "continue":
                return node_id, {"error": str(exc)}
            if on_error == "skip":
                return node_id, {"skipped": True, "error": str(exc)}
            # 默认 fail
            raise

    async def _execute_parallel(self, block: Dict[str, Any]) -> None:
        parallel_steps = block.get("parallel")
        if not isinstance(parallel_steps, list) or not parallel_steps:
            return
        tasks = [self._execute_step(step) for step in parallel_steps]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        for res in results:
            if isinstance(res, Exception):
                raise res

    async def run(self) -> None:
        """
        执行流程（异步版本，避免嵌套事件循环）：
        - 按 steps 顺序遍历；支持 `parallel` 块（并行执行）
        - 记录 run/step 事件
        - 取消时中断
        - 错误时标记 failed，写 run_failed 事件
        """
        definition = self._parse_definition()
        steps = self._next_steps(definition)

        self.plan_run.status = "running"
        self.plan_run.started_at = datetime.utcnow()
        self.db.add(self.plan_run)
        self._record_event("run_started", payload={"plan_version": str(self.plan_version.id)})
        self.db.commit()

        try:
            for step in steps:
                if self._is_cancelled():
                    self.plan_run.status = "canceled"
                    self.plan_run.completed_at = datetime.utcnow()
                    self.db.add(self.plan_run)
                    self._record_event("run_canceled", payload={"source": "runtime"})
                    self.db.commit()
                    return

                # 并行块
                if isinstance(step, dict) and "parallel" in step:
                    await self._execute_parallel(step)
                    continue

                await self._execute_step(step)

            # 计算总耗时
            if self.plan_run.started_at:
                duration_ms = int((datetime.utcnow() - self.plan_run.started_at).total_seconds() * 1000)
                self.plan_run.duration_ms = duration_ms
                self.metrics["duration_ms"] = duration_ms
            
            # 更新运行级指标
            self.plan_run.total_tokens = self.metrics.get("total_tokens", 0)
            self.plan_run.total_cost_usd = self.metrics.get("total_cost_usd", 0.0)
            
            # 聚合输出
            self.plan_run.output_data = {
                "steps": self.output,
                "definition": definition,
                "metrics": self.metrics,
            }
            # 更新运行级 metrics（JSONB 字段）
            if self.plan_run.metrics is None:
                self.plan_run.metrics = {}
            if isinstance(self.plan_run.metrics, dict):
                self.plan_run.metrics.update(self.metrics)
            self.plan_run.status = "completed"
            self.plan_run.completed_at = datetime.utcnow()
            self.db.add(self.plan_run)
            # 运行摘要
            summary = {
                "total_steps": len(steps),
                "completed_steps": len(self.output),
                "failed_steps": len(self.step_errors),
                "output_keys": list(self.plan_run.output_data.keys()),
                "metrics": self.metrics,
            }
            self._record_event("run_completed", payload=summary)
            self.db.commit()
        except StepExecutionError as exc:
            self.plan_run.status = "failed"
            self.plan_run.error_message = str(exc)
            self.plan_run.completed_at = datetime.utcnow()
            self.db.add(self.plan_run)
            self._record_event(
                "run_failed",
                payload={"error": str(exc), "step_id": exc.step_id},
            )
            self.db.commit()
        except Exception as exc:
            self.plan_run.status = "failed"
            self.plan_run.error_message = str(exc)
            self.plan_run.completed_at = datetime.utcnow()
            self.db.add(self.plan_run)
            self._record_event(
                "run_failed",
                payload={"error": str(exc)},
            )
            self.db.commit()

