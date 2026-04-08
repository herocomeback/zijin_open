"""
IOMapper：负责 Plan DSL 显式 IO 映射解析与写入
"""
from __future__ import annotations

from typing import Any, Dict, Optional

from app.core.pangu import WorkflowStep
from app.graph.state import MasterState


class IOMapper:
    """解析 step.inputs / step.outputs，让数据流显式可见。"""

    def __init__(self, state: MasterState):
        self._state = state

    def resolve_inputs(self, step: WorkflowStep) -> Optional[Dict[str, Any]]:
        """根据 step.inputs 解析参数，返回 Agent 应接收的输入。"""
        if not step.inputs:
            return None
        resolved: Dict[str, Any] = {}
        for key, expression in step.inputs.items():
            resolved[key] = self._resolve_state_expression(expression)
        return resolved

    def apply_outputs(self, step: WorkflowStep, agent_response: Dict[str, Any]) -> Dict[str, Any]:
        """根据 step.outputs 定义，从 Agent 响应中提取值并写入 state.data.steps."""
        mapped_outputs: Dict[str, Any]
        if step.outputs:
            mapped_outputs = {}
            for key, expression in step.outputs.items():
                mapped_outputs[key] = self._resolve_response_expression(agent_response, expression)
        else:
            mapped_outputs = {
                "result": agent_response.get("output", agent_response),
            }

        step_entry = self._state.get_step_store(step.id)
        step_entry["outputs"] = mapped_outputs
        return mapped_outputs

    # ---------- 解析工具 ----------

    def _resolve_state_expression(self, expression: Any) -> Any:
        if not isinstance(expression, str) or not expression.startswith("$."):
            return expression

        if expression == "$.input":
            return self._state.input
        if expression.startswith("$.input."):
            return self._get_nested(self._state.input, expression[8:])

        if expression == "$.ctx":
            return self._state.ctx
        if expression.startswith("$.ctx."):
            return self._get_nested(self._state.ctx, expression[6:])

        if expression == "$.data":
            return self._state.data
        if expression.startswith("$.data."):
            return self._resolve_data_expression(expression[7:])

        if expression == "$.steps":
            return self._state.data.get("steps", {})
        if expression.startswith("$.steps."):
            steps_store = self._state.data.get("steps", {})
            return self._get_nested(steps_store, expression[8:])

        # 兼容旧 DSL，默认回退到 modules 命名空间
        modules_store = self._state.data.get("modules", {})
        return self._get_nested(modules_store, expression[2:])

    def _resolve_response_expression(self, response: Dict[str, Any], expression: Any) -> Any:
        if not isinstance(expression, str) or not expression.startswith("$."):
            return expression
        if expression == "$.output":
            return response.get("output", response)
        if expression.startswith("$.output."):
            output_payload = response.get("output", response)
            return self._get_nested(output_payload, expression[9:])
        if expression == "$.metrics":
            return response.get("metrics")
        if expression.startswith("$.metrics."):
            return self._get_nested(response.get("metrics", {}), expression[10:])
        # 默认允许直接从响应根读取
        return self._get_nested(response, expression[2:])

    def _resolve_data_expression(self, expression: str) -> Any:
        """
        支持以下访问方式：
        - $.data.modules.writer.output
        - $.data.steps.draft.outputs.content
        - $.data.writer.output （兼容旧语法）
        """
        modules_store = self._state.data.get("modules", {})
        steps_store = self._state.data.get("steps", {})

        if not expression:
            return {"modules": modules_store, "steps": steps_store}

        if expression.startswith("modules."):
            return self._get_nested(modules_store, expression[8:])
        if expression.startswith("steps."):
            return self._get_nested(steps_store, expression[6:])

        # 默认兼容旧语法，直接视为 modules 命名空间
        return self._get_nested(modules_store, expression)

    def _get_nested(self, obj: Any, path: str) -> Any:
        if not path:
            return obj
        current = obj
        for token in path.split("."):
            if isinstance(current, dict):
                current = current.get(token)
            else:
                return None
            if current is None:
                return None
        return current
