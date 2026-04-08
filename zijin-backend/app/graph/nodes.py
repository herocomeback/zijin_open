"""
主图中核心节点的实现
"""
from __future__ import annotations

from typing import List

from app.graph.master_graph import MasterGraph
from app.graph.state import MasterState
from app.core.pangu import WorkflowStep


def imperial_router(state: MasterState, graph: MasterGraph) -> List[WorkflowStep]:
    """
    帝国路由节点 - 根据当前 MasterState 判断下一步执行的节点

    - 返回值为需要并行调度的 WorkflowStep 列表
    - 同时更新 state.current_steps，方便调度器/UI 展示
    """
    ready_steps = graph.next_steps(state)
    state.mark_started([step.id for step in ready_steps])
    return ready_steps
