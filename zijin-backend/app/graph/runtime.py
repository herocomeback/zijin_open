"""
Runtime Engine：负责把 WorkflowPlan + MasterGraph 运行到底
"""
from __future__ import annotations

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
from uuid import UUID

import httpx
from sqlalchemy import case
from sqlalchemy.orm import Session

from app.core.pangu import PanguPlanner, WorkflowPlan, WorkflowStep, PlanCompilationError
from app.core.invoker import ModuleInvoker, AgentInvocationError
from app.db import models
from app.graph.master_graph import MasterGraph
from app.graph.nodes import imperial_router
from app.graph.state import MasterState
from app.graph.checkpoint import checkpoint_store
from app.graph.cancellation import cancellation_store
from app.services.plan_validator import PlanValidationError, validate_plan_definition
from app.core.shangshu import ShangshuFormatter
from app.core.luban import LubanPublisher
from app.core.hongjun import HongjunLearner
from app.core.io_mapper import IOMapper
from app.core.rag import rag_service
from app.services.notifications import NotificationService


logger = logging.getLogger(__name__)


class EngineExecutionError(Exception):
    """运行时执行失败"""


class EnginePaused(Exception):
    """Engine Paused (e.g. waiting for approval)"""


class ParallelStepError(Exception):
    """并行分支执行失败时用于上报的内部异常"""

    def __init__(self, step_id: str, original: Exception):
        super().__init__(str(original))
        self.step_id = step_id
        self.original = original


class BudgetExceededError(EngineExecutionError):
    """预算守卫触发"""


class EngineCancelled(Exception):
    """Raised when a run is cancelled externally."""


class Engine:
    """运行时引擎"""

    def __init__(
        self,
        *,
        db: Session,
        run: models.Run,
        plan: models.Plan,
        invoker: Optional[ModuleInvoker] = None,
    ):
        self.db = db
        self.run = run
        self.plan = plan
        self.invoker = invoker or ModuleInvoker(db=db)
        self._planner = PanguPlanner()
        self.workflow: WorkflowPlan = self._compile_plan()
        self.master_graph = MasterGraph(self.workflow)
        self._formatter = ShangshuFormatter(self.master_graph)
        self._publisher = LubanPublisher(self.db)
        self._hongjun = HongjunLearner(self.db)
        self._notifications = NotificationService()

        # T37: 如果是重试且指定了节点，尝试从父 Run 恢复
        if self.run.retry_from_node and self.run.parent_run_id:
            self._hydrate_from_parent(str(self.run.parent_run_id), self.run.retry_from_node)
        else:
            # 全新运行
            self.state = MasterState(
                input=self.run.initial_input or {},
                ctx={
                    "run_id": str(self.run.id),
                    "plan_id": str(self.plan.id),
                    "plan_name": self.plan.name,
                    "plan_version": self.plan.version,
                    "site_id": str(self.run.site_id),
                },
            )
            self._checkpoint()

    async def estimate_cost(self) -> Dict[str, Any]:
        """
        基于历史数据预估本次运行成本
        E5-09
        """
        # 查询该 Plan 最近 10 次成功运行的成本
        recent_runs = (
            self.db.query(models.Run)
            .filter(models.Run.plan_id == self.plan.id)
            .filter(models.Run.status == "completed")
            .order_by(models.Run.created_at.desc())
            .limit(10)
            .all()
        )

        if not recent_runs:
            return {"estimated_cost_usd": None, "confidence": "low"}

        costs = [float((r.metrics or {}).get("total_cost_usd") or 0) for r in recent_runs]
        if not costs:
             return {"estimated_cost_usd": 0.0, "confidence": "low"}

        avg_cost = sum(costs) / len(costs)
        
        # Simple std dev
        if len(costs) > 1:
            variance = sum((c - avg_cost) ** 2 for c in costs) / (len(costs) - 1)
            std_dev = variance ** 0.5
        else:
            std_dev = 0.0

        confidence = "high" if len(costs) >= 5 and std_dev < avg_cost * 0.3 else "medium"

        return {
            "estimated_cost_usd": avg_cost,
            "cost_range": [max(0, avg_cost - std_dev), avg_cost + std_dev],
            "confidence": confidence,
            "sample_size": len(costs),
        }

    def _compile_plan(self) -> WorkflowPlan:
        try:
            definition = validate_plan_definition(self.plan.definition)
        except PlanValidationError as exc:
            raise EngineExecutionError(f"Plan definition invalid: {exc}") from exc
        try:
            return self._planner.compile_plan(definition)
        except PlanCompilationError as exc:
            raise EngineExecutionError(f"Plan compilation failed: {exc}") from exc

    def _hydrate_from_parent(self, parent_run_id: str, from_node: str) -> None:
        """从父 Run 恢复状态并执行回滚（T37）"""
        snapshot = checkpoint_store.load(parent_run_id)
        if not snapshot:
            # 父状态丢失，降级为从头开始（但保留原始 input）
            self.state = MasterState(
                input=self.run.initial_input or {},
                ctx={
                    "run_id": str(self.run.id),
                    "plan_id": str(self.plan.id),
                    "plan_name": self.plan.name,
                    "plan_version": self.plan.version,
                    "site_id": str(self.run.site_id),
                },
            )
        else:
            state = MasterState.from_snapshot(snapshot)
            # 更新 Context
            state.ctx["run_id"] = str(self.run.id)
            state.ctx["parent_run_id"] = parent_run_id
            
            # 回滚步骤：移除 from_node 及其之后的所有记录
            if from_node in state.completed_steps:
                idx = state.completed_steps.index(from_node)
                state.completed_steps = state.completed_steps[:idx]
            
            # 重置 error 状态
            state.error = None
            
            self.state = state
        
        # 立即保存新 Run 的初始状态
        self._checkpoint()

    async def run_until_complete(self) -> None:
        """驱动整个 Workflow，直到全部步骤执行/跳过"""
        self._start_run()
        try:
            while True:
                self._check_cancelled()
                ready_steps = imperial_router(self.state, self.master_graph)
                if not ready_steps:
                    remaining = self.master_graph.remaining_steps(self.state)
                    if remaining:
                        missing_ids = ", ".join(step.id for step in remaining)
                        raise EngineExecutionError(f"Router stalled with pending steps: {missing_ids}")
                    break
                self._ensure_within_budget()
                if len(ready_steps) > 1:
                    group_id = ready_steps[0].parallel_group_id
                    policy = "fail_fast"
                    if group_id:
                        policy = self.workflow.parallel_policies.get(group_id, "fail_fast")
                    await self._execute_parallel_group(ready_steps, policy)
                else:
                    await self._execute_step(ready_steps[0])
                self._check_cancelled()
            self._finalize_run()
        except EnginePaused:
            self._handle_paused()
        except EngineCancelled:
            self._handle_cancelled()
        except BudgetExceededError as exc:
            self._fail_run(exc, status_override="failed_budget_exceeded")
            raise
        except (AgentInvocationError, EngineExecutionError, PlanCompilationError, PlanValidationError) as exc:
            # 已知的业务异常
            logger.error(f"Run {self.run.id} failed with known error: {exc}")
            self._fail_run(exc)
            raise
        except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.RequestError) as exc:
            # 网络错误
            logger.error(f"Run {self.run.id} failed with network error: {exc}")
            self._fail_run(exc)
            raise
        except Exception as exc:
            # 其他未预期的错误，记录详细信息
            logger.error(f"Run {self.run.id} failed with unexpected error: {exc}", exc_info=True)
            self._fail_run(exc)
            raise

    # ---------- 执行 ----------

    async def _execute_parallel_group(self, steps: List[WorkflowStep], policy: str) -> None:
        tracking_id = self._parallel_tracking_id(steps)
        if tracking_id:
            self.state.start_parallel_group(tracking_id, [step.id for step in steps], policy=policy)
            self._checkpoint()

        try:
            if policy == "fail_fast":
                await asyncio.gather(*(self._run_parallel_step(step, policy, tracking_id, collect_errors=False) for step in steps))
                return

            async def runner(step: WorkflowStep):
                return await self._run_parallel_step(
                    step,
                    policy,
                    tracking_id,
                    collect_errors=(policy == "collect"),
                )

            results = await asyncio.gather(*(runner(step) for step in steps))
            if policy == "collect":
                failures = [res for res in results if isinstance(res, ParallelStepError)]
                if failures:
                    detail = [
                        {"step": failure.step_id, "error": str(failure.original)}
                        for failure in failures
                    ]
                    raise EngineExecutionError(
                        f"Parallel group encountered failures: {detail}"
                    )
        finally:
            if tracking_id:
                self.state.clear_parallel_group(tracking_id)
                self._checkpoint()

    async def _run_parallel_step(
        self,
        step: WorkflowStep,
        policy: str,
        tracking_id: Optional[str],
        *,
        collect_errors: bool,
    ) -> Optional[ParallelStepError]:
        failure_override = policy if policy in {"continue", "collect"} else None
        try:
            await self._execute_step(step, failure_override=failure_override)
            self._mark_parallel_step(tracking_id, step.id)
            return None
        except ParallelStepError as exc:
            self._mark_parallel_step(tracking_id, step.id, status="failed")
            if collect_errors:
                return exc
            raise
        except asyncio.CancelledError:
            self._mark_parallel_step(tracking_id, step.id, status="cancelled")
            raise
        except (AgentInvocationError, EngineExecutionError, ParallelStepError) as exc:
            # 已知的业务异常
            logger.error(f"Parallel step {step.id} failed: {exc}")
            self._mark_parallel_step(tracking_id, step.id, status="failed")
            raise
        except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.RequestError) as exc:
            # 网络错误
            logger.error(f"Parallel step {step.id} network error: {exc}")
            self._mark_parallel_step(tracking_id, step.id, status="failed")
            raise
        except Exception as exc:  # pylint: disable=broad-except
            # 其他未预期的错误，记录详细信息
            logger.error(f"Parallel step {step.id} unexpected error: {exc}", exc_info=True)
            self._mark_parallel_step(tracking_id, step.id, status="failed")
            raise

    def _parallel_tracking_id(self, steps: List[WorkflowStep]) -> Optional[str]:
        if not steps:
            return None
        explicit_id = steps[0].parallel_group_id
        if explicit_id:
            return explicit_id
        identifiers = ",".join(sorted(step.id for step in steps))
        return f"__implicit_parallel__:{identifiers}"

    def _mark_parallel_step(self, group_id: Optional[str], step_id: str, *, status: Optional[str] = None) -> None:
        if not group_id:
            return
        resolved_status = status
        if resolved_status is None:
            if self.state.is_skipped(step_id):
                resolved_status = "skipped"
            elif self.state.is_completed(step_id):
                resolved_status = "completed"
            else:
                resolved_status = "pending"
        self.state.update_parallel_step_status(group_id, step_id, resolved_status)
        self._checkpoint()

    async def _handle_approval_step(self, step: WorkflowStep) -> None:
        """
        处理审核节点逻辑：
        1. 检查 DB 是否有 pending approval
        2. 如果没有，创建 approval 记录，并抛出 EnginePaused 暂停运行
        3. 如果有，检查状态：
           - approved: 继续
           - rejected: 抛出异常阻断
           - pending: 继续抛出 EnginePaused
        """
        approval = (
            self.db.query(models.Approval)
            .filter(models.Approval.run_id == self.run.id)
            .filter(models.Approval.step_id == step.id)
            .first()
        )
        config = step.approval_config or {}

        if not approval:
            # First time reaching this step: Create Approval Request
            snapshot = self.state.snapshot()
            io_mapper = IOMapper(self.state)
            resolved_inputs = io_mapper.resolve_inputs(step)
            content_snapshot = {
                "inputs": resolved_inputs,
                "state": snapshot.get("data"),
                "ctx": snapshot.get("ctx"),
            }
            # Remove empty fields to keep payload concise
            content_snapshot = {
                key: value for key, value in content_snapshot.items() if value is not None
            }

            new_approval = models.Approval(
                run_id=self.run.id,
                step_id=step.id,
                title=config.get("title") or "Approval Required",
                description=config.get("description"),
                reviewers=config.get("reviewers"),
                status="pending",
                content_snapshot=content_snapshot or snapshot.get("data", {}),
                timeout_action=config.get("timeout_action"),
            )
            # Handle timeout calc
            timeout_hours = config.get("timeout_hours")
            if timeout_hours:
                new_approval.timeout_at = datetime.utcnow() + timedelta(hours=timeout_hours)
                
            self.db.add(new_approval)
            
            # Update Run status to paused
            self.run.status = "paused"
            self.db.add(self.run)
            
            self.db.commit()
            self.state.approvals[step.id] = "pending"

            self._notifications.send_approval_notification(
                approval=new_approval,
                event="approval_requested",
                subject=f"[审批待处理] {new_approval.title or step.id}",
                message=(
                    f"Run {self.run.id} 在节点 {step.id} 请求人工审核，请尽快处理。"
                ),
            )
            
            self._record_event(
                "approval_requested",
                node_id=step.id,
                payload={"approval_id": str(new_approval.id)}
            )
            raise EnginePaused(f"Run paused for approval at step {step.id}")
            
        elif approval.status == "pending":
            self.state.approvals[step.id] = "pending"
            # Still pending, keep pausing
            # We assume Engine is re-triggered periodically or via webhook
            # Check timeout logic here if needed (or separate sweeper)
            raise EnginePaused(f"Run still waiting for approval at step {step.id}")

        elif approval.status == "revision_requested":
            self.state.approvals[step.id] = "revision_requested"
            raise EnginePaused(
                f"Approval for step {step.id} requested revision, waiting for updated content"
            )
            
        elif approval.status == "rejected":
            self.state.approvals[step.id] = "rejected"
            raise EngineExecutionError(
                f"Approval rejected at step {step.id}: {approval.rejection_reason}"
            )
             
        elif approval.status == "approved":
            self.state.approvals[step.id] = "approved"
            # Resume
            return
             
        else:
             raise EngineExecutionError(f"Unknown approval status: {approval.status}")

    async def _execute_step(self, step: WorkflowStep, *, failure_override: Optional[str] = None) -> None:
        node_id = step.id
        self._record_event(
            "node_started",
            node_id=node_id,
            payload={"agent": step.agent, "type": step.type},
        )
        try:
            # 1. Handle Approval Steps
            if step.type == "approval":
                await self._handle_approval_step(step)
                # If we get here, approval is granted and we can complete the step
                self.state.mark_completed(step.id, module="system", output={"status": "approved"})
                self._record_event("node_completed", node_id=node_id, payload={"status": "approved"})
                self._checkpoint()
                return

            # 2. Handle Normal Agent Steps
            io_mapper = IOMapper(self.state)
            resolved_inputs = io_mapper.resolve_inputs(step)
            agent = self._resolve_agent(step)
            request_payload = self._build_agent_payload(step, agent, resolved_inputs)
            response = await self._invoke_with_retries(step, agent.entry_point, request_payload)

            output = response.get("output", response)
            metrics = response.get("metrics")
            extra = {k: v for k, v in response.items() if k not in {"output", "metrics"}}
            io_mapper.apply_outputs(step, response)
            self.state.mark_completed(
                step.id,
                module=step.module,
                output=output,
                metrics=metrics,
                extra=extra if extra else None,
            )
            self._record_event(
                "node_completed",
                node_id=node_id,
                payload={"output": output, "metrics": metrics},
            )
            self._checkpoint()
        except EngineCancelled:
            raise
        except (AgentInvocationError, EngineExecutionError) as exc:
            # 已知的业务异常，直接处理
            handled = self._handle_step_failure(step, exc)
            if handled:
                self._checkpoint()
                return
        except (httpx.TimeoutException, httpx.HTTPStatusError, httpx.RequestError) as exc:
            # 网络相关错误
            logger.error(f"Network error executing step {step.id}: {exc}")
            handled = self._handle_step_failure(step, exc)
            if handled:
                self._checkpoint()
                return
        except Exception as exc:
            # 其他未预期的错误，记录详细信息
            logger.error(f"Unexpected error executing step {step.id}: {exc}", exc_info=True)
            handled = self._handle_step_failure(step, exc)
            if handled:
                self._checkpoint()
                return

            error_message = str(exc)
            if failure_override == "continue":
                self.state.mark_skipped(step.id, reason="parallel_continue_error")
                self._record_event(
                    "node_skipped",
                    node_id=node_id,
                    payload={"policy": "parallel_continue", "error": error_message},
                )
                self._checkpoint()
                return

            if failure_override == "collect":
                self.state.mark_error(step.id, {"message": error_message})
                self._record_event(
                    "node_failed",
                    node_id=node_id,
                    payload={"error": error_message, "policy": "parallel_collect"},
                )
                self._checkpoint()
                raise ParallelStepError(step.id, exc)

            self.state.mark_error(step.id, {"message": error_message})
            self._record_event(
                "node_failed",
                node_id=node_id,
                payload={"error": error_message},
            )
            self._checkpoint()
            raise
        self._check_cancelled()

    def _resolve_agent(self, step: WorkflowStep) -> models.Agent:
        # E5-12: 模型降级逻辑
        # 检查站点宪法中是否启用了降级，以及是否触发了阈值
        # 暂未完全实现从宪法动态读取降级配置，这里预留 hook
        # degradation_policy = self._get_degradation_policy()
        # if degradation_policy and self._should_degrade(degradation_policy):
        #     step = self._apply_degradation(step, degradation_policy)

        query = (
            self.db.query(models.Agent)
            .filter(models.Agent.module == step.module)
            .filter(models.Agent.agent_id == step.agent_id)
        )
        if step.version:
            query = query.filter(models.Agent.version == step.version)
        else:
            stable_first = case((models.Agent.status == "stable", 1), else_=0)
            query = query.order_by(stable_first.desc(), models.Agent.version.desc())
        agent = query.first()
        if not agent:
            raise EngineExecutionError(f"Agent '{step.agent}' is not registered")
        return agent

    def _build_agent_payload(
        self,
        step: WorkflowStep,
        agent: models.Agent,
        resolved_inputs: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        payload = {
            "run_id": str(self.run.id),
            "step_id": step.id,
            "agent": step.agent,
            "agent_id": step.agent_id,
            "entry_point": agent.entry_point,
            "input": self.state.input,
            "ctx": self.state.ctx,
            "params": step.params or {},
            "state": self.state.snapshot(),
        }
        if resolved_inputs is not None:
            payload["inputs"] = resolved_inputs
            
            # E6-08: RAG Integration
            if "rag_query" in resolved_inputs:
                rag_query = resolved_inputs["rag_query"]
                rag_kb = resolved_inputs.get("rag_kb")  # Optional: KB ID or Name
                rag_limit = resolved_inputs.get("rag_limit", 3)
                
                try:
                    target_kb = None
                    if rag_kb:
                        # Try by ID
                        try:
                            uuid_obj = UUID(str(rag_kb))
                            target_kb = self.db.get(models.KnowledgeBase, uuid_obj)
                        except ValueError:
                            pass
                        
                        if not target_kb:
                            # Try by name
                            target_kb = self.db.query(models.KnowledgeBase).filter(models.KnowledgeBase.name == str(rag_kb)).first()
                            
                    if target_kb:
                        # 使用带 db 的 RAGService 实例，以便从配置表读取 credential
                        from app.core.rag import RAGService
                        rag_service_with_db = RAGService(db=self.db)
                        results = rag_service_with_db.query(
                            collection_name=target_kb.collection_name,
                            query_text=rag_query,
                            n_results=int(rag_limit),
                            embedding_model=target_kb.embedding_model
                        )
                        # Format context
                        if results and results['documents']:
                            context = []
                            count = len(results['documents'][0])
                            for i in range(count):
                                item = {
                                    "content": results['documents'][0][i],
                                    "score": results['distances'][0][i] if results['distances'] else None,
                                    "source": results['metadatas'][0][i].get("title") if results['metadatas'] else None
                                }
                                context.append(item)
                            payload["rag_context"] = context
                except Exception as e:
                    logger.warning(f"RAG retrieval failed: {e}")

        if step.llm_policy:
            payload["llm_policy"] = step.llm_policy
        return payload

    def _ensure_within_budget(self) -> None:
        """在调度下一节点前执行预算守卫"""
        policies = self.workflow.policies
        if not policies or not policies.budget:
            return
        budget = policies.budget
        metrics = self.state.metrics or {}
        total_cost = float(metrics.get("total_cost_usd") or 0.0)
        total_latency = float(metrics.get("latency_ms") or metrics.get("total_latency_ms") or 0.0)

        violation: Optional[Tuple[str, float, float]] = None
        if budget.max_cost_usd is not None and total_cost > budget.max_cost_usd:
            violation = ("total_cost_usd", total_cost, float(budget.max_cost_usd))
        elif budget.max_latency_ms is not None and total_latency > budget.max_latency_ms:
            violation = ("latency_ms", total_latency, float(budget.max_latency_ms))

        if not violation:
            return

        metric_key, observed, threshold = violation
        if metric_key == "total_cost_usd":
            message = f"Cost ${observed:.2f} exceeds budget ${threshold:.2f}"
        else:
            message = f"Latency {observed:.0f}ms exceeds limit {threshold:.0f}ms"

        self.state.error = {
            "code": "BUDGET_EXCEEDED",
            "message": message,
            "metric": metric_key,
            "threshold": threshold,
            "observed": observed,
        }
        self._record_event(
            "budget_exceeded",
            payload={
                "metric": metric_key,
                "observed": observed,
                "threshold": threshold,
            },
        )
        self._checkpoint()
        raise BudgetExceededError(message)

    async def _invoke_with_retries(
        self,
        step: WorkflowStep,
        entry_point: str,
        payload: Dict[str, Any],
    ) -> Dict[str, Any]:
        policy = step.retries
        extra_attempts = policy.max_attempts if policy and policy.max_attempts is not None else 0
        max_attempts = max(1, 1 + int(extra_attempts))
        attempt = 0
        last_exc: Optional[Exception] = None

        while attempt < max_attempts:
            attempt += 1
            try:
                return await self.invoker.invoke(
                    entry_point,
                    payload,
                    run_id=self.run.id,
                    site_id=self.run.site_id,
                    agent_id=step.agent,
                    timeout=step.timeout_sec,
                )
            except EngineCancelled:
                raise
            except (httpx.TimeoutException, httpx.HTTPStatusError) as exc:
                # 网络错误，可重试
                last_exc = exc
                if attempt >= max_attempts or not self._is_retryable_error(exc):
                    raise
                delay = self._next_retry_delay(policy, attempt)
                logger.warning(f"Retryable network error on step {step.id}, attempt {attempt + 1}/{max_attempts}: {exc}")
            except (AgentInvocationError, EngineExecutionError) as exc:
                # 业务错误，根据策略决定是否重试
                last_exc = exc
                if attempt >= max_attempts or not self._is_retryable_error(exc):
                    raise
                delay = self._next_retry_delay(policy, attempt)
                logger.warning(f"Retryable execution error on step {step.id}, attempt {attempt + 1}/{max_attempts}: {exc}")
            except Exception as exc:  # pylint: disable=broad-except
                # 其他未预期的错误
                last_exc = exc
                logger.error(f"Unexpected error on step {step.id}, attempt {attempt + 1}/{max_attempts}: {exc}", exc_info=True)
                if attempt >= max_attempts or not self._is_retryable_error(exc):
                    raise
                delay = self._next_retry_delay(policy, attempt)
                self._record_event(
                    "node_retry_scheduled",
                    node_id=step.id,
                    payload={"attempt": attempt, "delay": delay, "error": str(exc)},
                )
                await asyncio.sleep(delay)

        assert last_exc is not None  # unreachable
        raise last_exc

    def _handle_step_failure(self, step: WorkflowStep, exc: Exception) -> bool:
        policy = (step.on_error or "fail").lower()
        error_message = str(exc)
        if policy == "skip":
            self.state.mark_skipped(step.id, reason="error")
            self._record_event(
                "node_skipped",
                node_id=step.id,
                payload={"policy": "skip", "error": error_message},
            )
            return True
        if policy == "continue":
            self.state.mark_completed(
                step.id,
                module=step.module,
                extra={
                    "status": "completed_with_error",
                    "error": {"message": error_message},
                },
            )
            self._record_event(
                "node_completed_with_error",
                node_id=step.id,
                payload={"policy": "continue", "error": error_message},
            )
            return True
        return False

    def _next_retry_delay(self, policy: Optional[Any], failures: int) -> float:
        backoff = policy.backoff if policy else None
        if not backoff:
            base, maximum = 1.0, 8.0
        elif backoff.startswith("fixed:"):
            try:
                return max(0.1, float(backoff.split(":", 1)[1]))
            except (ValueError, IndexError):
                return 1.0
        else:
            window = backoff.split(":", 1)[1] if ":" in backoff else "1..8"
            sep = ".." if ".." in window else ","
            parts = window.split(sep)
            try:
                base = float(parts[0])
                maximum = float(parts[1]) if len(parts) > 1 else base * 8
            except (ValueError, IndexError):
                base, maximum = 1.0, 8.0
            return min(maximum, base * (2 ** max(failures - 1, 0)))
        return min(maximum, base * (2 ** max(failures - 1, 0)))

    def _is_retryable_error(self, exc: Exception) -> bool:
        if isinstance(exc, EngineExecutionError):
            return False
        if isinstance(exc, httpx.HTTPStatusError):
            status_code = exc.response.status_code
            return status_code == 429 or status_code >= 500
        if isinstance(exc, httpx.RequestError):
            return True
        return False

    def _run_hongjun_analysis(self) -> None:
        """触发鸿钧分析（失败时不阻断主流程）"""
        try:
            self._hongjun.analyze_run(self.run.id)
            if self.run.site_id:
                self._hongjun.aggregate_insights(self.run.site_id)
            self.db.commit()
        except Exception as exc:  # pragma: no cover - 防御性
            logger.warning("Hongjun analysis failed for run %s: %s", self.run.id, exc)
            self.db.rollback()

    # ---------- Run 状态 ----------

    def _start_run(self) -> None:
        self.run.status = "running"
        self.run.started_at = datetime.utcnow()
        self.db.add(self.run)
        self.db.flush()
        self._record_event(
            "run_started",
            payload={
                "plan": {"name": self.plan.name, "version": self.plan.version},
                "site_id": str(self.run.site_id),
                "retry_from": self.run.retry_from_node if self.run.parent_run_id else None,
            },
        )
        self._checkpoint()

    def _finalize_run(self) -> None:
        final_output = self._formatter.format_output(self.state, self.workflow.finalize)
        self._publisher.publish_run_output(self.run, final_output)
        self.run.status = "completed"
        self.run.metrics = self.state.metrics
        self.run.final_output = final_output
        self.run.error = self.state.error
        self.run.finished_at = datetime.utcnow()
        self.db.add(self.run)
        self._record_event("run_completed", payload={"final_output": final_output})
        self.db.commit()
        self._archive_checkpoint()
        self._clear_checkpoint()
        
        # Trigger downstream jobs
        self._trigger_downstream_scheduler()
        
        self._run_hongjun_analysis()

    def _trigger_downstream_scheduler(self) -> None:
        """Notify scheduler runner about completion"""
        try:
            from app.services.scheduler_runner import SchedulerRunner
            runner = SchedulerRunner(poll_interval=0) # dummy interval
            runner.handle_event_trigger(self.run)
        except Exception as e:
            logger.error(f"Failed to trigger downstream jobs: {e}")

    def _handle_paused(self) -> None:
        """Handle run paused state"""
        self.run.status = "paused"
        self.db.add(self.run)
        self.db.commit()
        self._checkpoint()
        # Do NOT clear checkpoint, we need it to resume

    def _fail_run(self, exc: Exception, *, status_override: Optional[str] = None) -> None:
        self.run.status = status_override or "failed"
        self.run.error = {"message": str(exc)}
        self.run.finished_at = datetime.utcnow()
        self.db.add(self.run)
        self._record_event("run_failed", payload={"error": str(exc)})
        self.db.commit()
        self._archive_checkpoint()
        self._clear_checkpoint()
        self._run_hongjun_analysis()

    def _handle_cancelled(self) -> None:
        self.run.status = "canceled"
        self.run.finished_at = datetime.utcnow()
        self.db.add(self.run)
        self._record_event("run_canceled", payload={"source": "engine"})
        self.db.commit()
        self._archive_checkpoint()
        self._clear_checkpoint()
        self._run_hongjun_analysis()

    # ---------- 辅助 ----------

    def _record_event(self, event_type: str, *, node_id: Optional[str] = None, payload: Optional[Dict[str, Any]] = None) -> None:
        event = models.RunEvent(
            run_id=self.run.id,
            node_id=node_id,
            event_type=event_type,
            payload=payload,
        )
        self.db.add(event)
        self.db.flush()

    def _checkpoint(self) -> None:
        checkpoint_store.save(str(self.run.id), self.state.snapshot())

    def _archive_checkpoint(self) -> None:
        checkpoint_store.archive(str(self.run.id), self.state.snapshot())

    def _clear_checkpoint(self) -> None:
        checkpoint_store.delete(str(self.run.id))
        cancellation_store.clear(str(self.run.id))

    def _check_cancelled(self) -> None:
        if cancellation_store.is_cancelled(str(self.run.id)):
            raise EngineCancelled()


async def execute_run(db: Session, run_id: UUID) -> None:
    """辅助方法：给定 run_id 触发完整运行"""
    run = db.query(models.Run).filter(models.Run.id == run_id).first()
    if not run:
        raise EngineExecutionError(f"Run {run_id} not found")
    plan = db.query(models.Plan).filter(models.Plan.id == run.plan_id).first()
    if not plan:
        raise EngineExecutionError(f"Plan {run.plan_id} not found")
    engine = Engine(db=db, run=run, plan=plan)
    await engine.run_until_complete()
