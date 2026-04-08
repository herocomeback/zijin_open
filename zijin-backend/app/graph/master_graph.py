"""
MasterGraph：基于 WorkflowPlan 推导调度顺序
"""
from __future__ import annotations

from typing import Any, List, Sequence

from app.core.pangu import ExecutionUnit, WorkflowPlan, WorkflowStep
from app.graph.state import MasterState


class MasterGraph:
    """MasterGraph 封装 WorkflowPlan，并提供调度辅助方法"""

    def __init__(self, workflow_plan: WorkflowPlan):
        self.plan = workflow_plan
        self.steps = workflow_plan.steps
        self.step_index = {step.id: step for step in self.steps}
        if workflow_plan.execution_units:
            self.execution_units = workflow_plan.execution_units
        else:
            self.execution_units = [ExecutionUnit(step_ids=[step.id]) for step in self.steps]

    # ---------- 调度 ----------

    def next_steps(self, state: MasterState) -> List[WorkflowStep]:
        """
        返回下一步需要执行的单个节点（严格串行）。
        """
        for unit in self.execution_units:
            pending_ids = [step_id for step_id in unit.step_ids if not state.is_done(step_id)]
            if not pending_ids:
                continue
            return [self.step_index[step_id] for step_id in pending_ids]
        return []

    def remaining_steps(self, state: MasterState) -> List[WorkflowStep]:
        """返回尚未完成的步骤列表（保持原始顺序）"""
        return [step for step in self.steps if not state.is_done(step.id)]

    def resolve_path(self, state: MasterState, path: str) -> Any:
        """暴露 JSONPath 解析用于 finalize/output 计算"""
        return self._resolve_path(state, path)

    # ---------- 内部工具 ----------

    def _resolve_path(self, state: MasterState, path: str) -> Any:
        if not path or not path.startswith("$"):
            return path

        tokens = self._tokenize_path(path)
        current: Any = {
            "input": state.input,
            "ctx": state.ctx,
            "data": state.data,
            "steps": state.data.get("steps", {}),
            "metrics": state.metrics,
            "completed_steps": state.completed_steps,
            "skipped_steps": state.skipped_steps,
        }

        for token in tokens:
            if token == "":
                continue
            if isinstance(current, dict):
                current = current.get(token)
            elif isinstance(current, Sequence) and not isinstance(current, str):
                try:
                    idx = int(token)
                    current = current[idx]
                except (ValueError, IndexError):
                    return None
            else:
                return None

            if current is None:
                return None

        return current

    def _tokenize_path(self, path: str) -> List[str]:
        trimmed = path[1:]  # remove leading $
        if trimmed.startswith("."):
            trimmed = trimmed[1:]
        if not trimmed:
            return []
        # 简单分割，不支持复杂数组表达式；可按需扩展
        parts: List[str] = []
        buffer = ""
        for char in trimmed:
            if char in ".[]":
                if buffer:
                    parts.append(buffer)
                    buffer = ""
                continue
            buffer += char
        if buffer:
            parts.append(buffer)
        return parts
