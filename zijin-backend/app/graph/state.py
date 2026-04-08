"""
MasterState 定义：运行时在节点间传递的全局状态
"""
from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List, Optional, ClassVar

from pydantic import BaseModel, ConfigDict, Field


class MasterState(BaseModel):
    """
    MasterGraph 在运行过程中共享的状态容器

    - input：运行入口参数（站点 ID、主题等）
    - ctx：运行上下文（run_id、plan_id、版本等）
    - data：模块输出与指标，按 module 命名空间划分
    - metrics：聚合指标（tokens/cost/latency）
    - completed_steps：已完成步骤 ID（顺序保持执行先后）
    - skipped_steps：被跳过的步骤及原因
    - current_steps：当前正在执行/调度的步骤（用于 UI/调度可视化）
    """

    model_config = ConfigDict(arbitrary_types_allowed=True)

    RESERVED_DATA_KEYS: ClassVar[set[str]] = {"modules", "steps"}

    input: Dict[str, Any] = Field(default_factory=dict)
    ctx: Dict[str, Any] = Field(default_factory=dict)
    data: Dict[str, Any] = Field(default_factory=lambda: {"modules": {}, "steps": {}})
    metrics: Dict[str, Any] = Field(
        default_factory=lambda: {
            "total_tokens": 0,
            "total_cost_usd": 0.0,
            "latency_ms": 0,
        }
    )
    error: Optional[Dict[str, Any]] = None
    completed_steps: List[str] = Field(default_factory=list)
    skipped_steps: Dict[str, str] = Field(default_factory=dict)
    current_steps: List[str] = Field(default_factory=list)
    parallel_groups: Dict[str, Dict[str, Any]] = Field(default_factory=dict)
    
    # Approval state: step_id -> status ("pending", "approved", "rejected")
    approvals: Dict[str, str] = Field(default_factory=dict)

    def snapshot(self) -> Dict[str, Any]:
        """返回可序列化的状态快照（用于持久化/事件）"""
        payload = self.model_dump()
        payload["data"] = self._export_data()
        return payload

    @classmethod
    def from_snapshot(cls, data: Dict[str, Any]) -> MasterState:
        """从快照恢复状态"""
        return cls.model_validate(data)

    # ---------- 状态记录相关 ----------

    def model_post_init(self, __context: Any) -> None:
        self._normalize_data()

    def _normalize_data(self) -> None:
        """确保 data 字段始终包含 modules/steps 两个命名空间"""
        raw = dict(self.data or {})
        modules_raw = raw.get("modules")
        steps_raw = raw.get("steps")
        modules_bucket = modules_raw if isinstance(modules_raw, dict) else {}
        steps_bucket = steps_raw if isinstance(steps_raw, dict) else {}

        # 兼容旧结构：把顶层的模块数据迁移到 modules 命名空间
        for key, payload in raw.items():
            if key in self.RESERVED_DATA_KEYS:
                continue
            modules_bucket.setdefault(key, payload)

        self.data = {"modules": modules_bucket, "steps": steps_bucket}
        self._sync_module_aliases()

    def _ensure_modules_bucket(self) -> Dict[str, Any]:
        modules_bucket = self.data.get("modules")
        if not isinstance(modules_bucket, dict):
            modules_bucket = {}
            self.data["modules"] = modules_bucket
        return modules_bucket

    def _ensure_steps_bucket(self) -> Dict[str, Any]:
        steps_bucket = self.data.get("steps")
        if not isinstance(steps_bucket, dict):
            steps_bucket = {}
            self.data["steps"] = steps_bucket
        return steps_bucket

    def _sync_module_aliases(self) -> None:
        """为了兼容既有访问方式，保留 state.data[module] 的别名。"""
        modules_bucket = self._ensure_modules_bucket()

        # 移除失效的别名
        for key in list(self.data.keys()):
            if key in self.RESERVED_DATA_KEYS:
                continue
            if key not in modules_bucket:
                self.data.pop(key)

        # 重建别名引用
        for module, payload in modules_bucket.items():
            if module in self.RESERVED_DATA_KEYS:
                continue
            self.data[module] = payload

    def _export_data(self) -> Dict[str, Any]:
        """导出统一结构的 data，避免把别名写入持久化记录。"""
        modules = deepcopy(self._ensure_modules_bucket())
        steps = deepcopy(self._ensure_steps_bucket())
        return {"modules": modules, "steps": steps}

    def get_step_store(self, step_id: str) -> Dict[str, Any]:
        steps_bucket = self._ensure_steps_bucket()
        return steps_bucket.setdefault(step_id, {})

    def get_module_store(self, module: str) -> Dict[str, Any]:
        modules_bucket = self._ensure_modules_bucket()
        store = modules_bucket.setdefault(module, {})
        if module not in self.RESERVED_DATA_KEYS:
            self.data[module] = store
        return store

    def mark_started(self, step_ids: List[str]) -> None:
        """记录当前调度的步骤"""
        self.current_steps = list(step_ids)

    def clear_current(self, step_id: str) -> None:
        """步骤结束后从 current_steps 中移除"""
        if step_id in self.current_steps:
            self.current_steps.remove(step_id)

    def mark_completed(
        self,
        step_id: str,
        module: Optional[str],
        *,
        output: Optional[Any] = None,
        metrics: Optional[Dict[str, Any]] = None,
        extra: Optional[Dict[str, Any]] = None,
    ) -> None:
        """记录步骤完成，并写回模块输出/指标"""
        entry: Optional[Dict[str, Any]] = None
        if module:
            entry = self.get_module_store(module)
            if output is not None:
                entry["output"] = output
            if metrics:
                entry_metrics = entry.setdefault("metrics", {})
                entry_metrics.update(metrics)
            if extra:
                entry.update(extra)

        if metrics:
            self._accumulate_metrics(metrics)

        if step_id not in self.completed_steps:
            self.completed_steps.append(step_id)
        self.skipped_steps.pop(step_id, None)
        self.clear_current(step_id)

    def mark_skipped(self, step_id: str, reason: str = "condition_not_met") -> None:
        """记录步骤被跳过及原因"""
        self.skipped_steps[step_id] = reason
        self.clear_current(step_id)

    def mark_error(self, step_id: str, error_payload: Dict[str, Any]) -> None:
        """记录运行级错误快照"""
        self.error = {"step_id": step_id, **error_payload}
        self.clear_current(step_id)

    # ---------- 查询辅助 ----------

    def is_completed(self, step_id: str) -> bool:
        return step_id in self.completed_steps

    def is_skipped(self, step_id: str) -> bool:
        return step_id in self.skipped_steps

    def is_done(self, step_id: str) -> bool:
        return self.is_completed(step_id) or self.is_skipped(step_id)

    # ---------- 内部工具 ----------

    def _accumulate_metrics(self, delta: Dict[str, Any]) -> None:
        """将节点层指标累加到运行级 metrics"""
        for key in ("total_tokens", "total_cost_usd", "latency_ms"):
            if key in delta and isinstance(delta[key], (int, float)):
                current = self.metrics.get(key, 0)
                self.metrics[key] = current + delta[key]

    # ---------- 并行组辅助 ----------

    def start_parallel_group(self, group_id: Optional[str], step_ids: List[str], *, policy: Optional[str] = None) -> None:
        if not group_id:
            return
        self.parallel_groups[group_id] = {
            "step_ids": list(step_ids),
            "statuses": {step_id: "pending" for step_id in step_ids},
            "policy": policy,
        }

    def update_parallel_step_status(self, group_id: Optional[str], step_id: str, status: str) -> None:
        if not group_id:
            return
        group = self.parallel_groups.setdefault(
            group_id, {"step_ids": [], "statuses": {}}
        )
        statuses = group.setdefault("statuses", {})
        statuses[step_id] = status
        steps = group.setdefault("step_ids", [])
        if step_id not in steps:
            steps.append(step_id)

    def clear_parallel_group(self, group_id: Optional[str]) -> None:
        if not group_id:
            return
        self.parallel_groups.pop(group_id, None)
