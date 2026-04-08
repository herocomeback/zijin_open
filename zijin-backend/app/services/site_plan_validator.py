"""
轻量站点计划依赖校验工具（针对 site_plan_* 域）

目标：
- 校验 plan version 的 dependencies 是否引用有效的 agent/version
- 校验别名/顺序/映射形状
- 版本锁定校验（确保依赖的版本存在且状态可用）
- 预留进一步 DSL 校验入口
"""
from typing import List, Dict, Tuple, Optional
import hashlib
import json

from app.db import models
from app.schemas.site_plan import PlanDependencyCreate


class SitePlanValidationResult:
    def __init__(self, errors: List[Dict[str, str]] | None = None, warnings: List[Dict[str, str]] | None = None):
        self.errors = errors or []
        self.warnings = warnings or []

    @property
    def is_valid(self) -> bool:
        return not self.errors


def _compute_fingerprint(definition: str, dependencies: List[PlanDependencyCreate]) -> str:
    """计算 Plan 的指纹（用于版本锁定和变更检测）"""
    deps_str = json.dumps([d.model_dump() for d in dependencies], sort_keys=True)
    combined = f"{definition}\n{deps_str}"
    return hashlib.sha256(combined.encode()).hexdigest()[:16]


def validate_site_plan_dependencies(
    db_session, deps: List[PlanDependencyCreate], require_version_lock: bool = True, execution_mode: str = "production", validation_context: str = "create"
) -> Tuple[Dict[str, models.AtomicAgent], SitePlanValidationResult]:
    """
    校验 site plan 依赖列表。

    Args:
        require_version_lock: 是否要求所有依赖必须指定版本（版本锁定）
        execution_mode: 执行模式（production/test），用于状态校验
        validation_context: 校验上下文（create/execute）
            - "create": 创建/更新 Plan 时的校验（新 Plan 禁止选择 deprecated 版本）
            - "execute": 执行 Plan 时的校验（已有 Plan 引用 deprecated 版本允许继续执行 + 告警）

    Returns: (agent_map, validation_result)
    """
    errors: List[Dict[str, str]] = []
    warnings: List[Dict[str, str]] = []
    if not deps:
        return {}, SitePlanValidationResult(errors, warnings)

    alias_seen = {}
    order_seen = {}
    agent_keys = {d.agent_key for d in deps}

    agents = (
        db_session.query(models.AtomicAgent)
        .filter(models.AtomicAgent.key.in_(list(agent_keys)))
        .all()
    )
    agent_map = {a.key: a for a in agents}

    for dep in deps:
        # 别名/顺序重复
        if dep.alias_in_plan:
            if dep.alias_in_plan in alias_seen:
                errors.append(
                    {"alias_in_plan": dep.alias_in_plan, "error": "duplicate_alias", "detail": f"alias '{dep.alias_in_plan}' repeated"}
                )
            alias_seen[dep.alias_in_plan] = True
        if dep.step_order is not None:
            if dep.step_order in order_seen:
                errors.append(
                    {"step_order": str(dep.step_order), "error": "duplicate_step_order", "detail": f"step_order {dep.step_order} repeated"}
                )
            order_seen[dep.step_order] = True

        # Agent/版本
        agent = agent_map.get(dep.agent_key)
        if not agent:
            errors.append(
                {"agent_key": dep.agent_key, "error": "agent_not_found", "detail": f"agent '{dep.agent_key}' not found"}
            )
            continue

        # 版本锁定校验
        if require_version_lock and not dep.agent_version_tag:
            errors.append(
                {
                    "agent_key": dep.agent_key,
                    "error": "version_lock_required",
                    "detail": f"agent '{dep.agent_key}' must specify version for version locking",
                }
            )
            continue

        if dep.agent_version_tag:
            version = (
                db_session.query(models.AtomicAgentVersion)
                .filter(
                    models.AtomicAgentVersion.agent_id == agent.id,
                    models.AtomicAgentVersion.version == dep.agent_version_tag,
                )
                .first()
            )
            if not version:
                errors.append(
                    {
                        "agent_key": dep.agent_key,
                        "agent_version_tag": dep.agent_version_tag,
                        "error": "agent_version_not_found",
                        "detail": f"agent '{dep.agent_key}' version '{dep.agent_version_tag}' not found",
                    }
                )
                continue
            # 检查版本状态（根据执行模式和校验上下文）
            if execution_mode == "production":
                # 生产模式：只允许 published，禁止 draft/pending_review
                if version.status == "pending_review":
                    errors.append(
                        {
                            "agent_key": dep.agent_key,
                            "agent_version_tag": dep.agent_version_tag,
                            "error": "version_pending_review",
                            "detail": f"agent '{dep.agent_key}' version '{dep.agent_version_tag}' is pending review, cannot be used in production",
                        }
                    )
                elif version.status == "draft":
                    errors.append(
                        {
                            "agent_key": dep.agent_key,
                            "agent_version_tag": dep.agent_version_tag,
                            "error": "version_is_draft",
                            "detail": f"agent '{dep.agent_key}' version '{dep.agent_version_tag}' is draft, cannot be used in production",
                        }
                    )
                elif version.status == "deprecated":
                    # 规范 6.1.5.4：
                    # - 新 Plan 选择 deprecated 版本 → 禁止（validation_context="create"）
                    # - 已有 Plan 引用 deprecated 版本 → 允许继续执行 + 告警（validation_context="execute"）
                    if validation_context == "create":
                        errors.append(
                            {
                                "agent_key": dep.agent_key,
                                "agent_version_tag": dep.agent_version_tag,
                                "error": "version_is_deprecated",
                                "detail": f"agent '{dep.agent_key}' version '{dep.agent_version_tag}' is deprecated, cannot be used in new plans",
                            }
                        )
                    else:
                        # 执行上下文：允许继续执行，但给出警告
                        warnings.append(
                            {
                                "agent_key": dep.agent_key,
                                "agent_version_tag": dep.agent_version_tag,
                                "warning": "version_is_deprecated",
                                "detail": f"agent '{dep.agent_key}' version '{dep.agent_version_tag}' is deprecated, consider upgrading",
                            }
                        )
            else:
                # 测试模式：允许 draft 和 published，禁止 pending_review
                if version.status == "pending_review":
                    errors.append(
                        {
                            "agent_key": dep.agent_key,
                            "agent_version_tag": dep.agent_version_tag,
                            "error": "version_pending_review",
                            "detail": f"agent '{dep.agent_key}' version '{dep.agent_version_tag}' is pending review, cannot be executed",
                        }
                    )
                elif version.status == "draft":
                    warnings.append(
                        {
                            "agent_key": dep.agent_key,
                            "agent_version_tag": dep.agent_version_tag,
                            "warning": "version_is_draft",
                            "detail": f"agent '{dep.agent_key}' version '{dep.agent_version_tag}' is draft, may not be stable",
                        }
                    )

        # 映射形状
        if dep.input_mapping is not None and not isinstance(dep.input_mapping, dict):
            errors.append(
                {"agent_key": dep.agent_key, "error": "input_mapping_not_object", "detail": "input_mapping must be object"}
            )
        if dep.output_mapping is not None and not isinstance(dep.output_mapping, dict):
            errors.append(
                {"agent_key": dep.agent_key, "error": "output_mapping_not_object", "detail": "output_mapping must be object"}
            )

    return agent_map, SitePlanValidationResult(errors, warnings)
