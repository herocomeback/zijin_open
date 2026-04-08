"""
Plan Architect Plan 创建服务
从 assembled_plan 创建 SitePlan 和 SitePlanVersion
"""
import json
import logging
from typing import Dict, Any, List, Optional, Tuple, Union
from sqlalchemy.orm import Session

from app.db import models
from app.schemas.site_plan import PlanDependencyCreate
from app.services.site_plan_validator import validate_site_plan_dependencies

logger = logging.getLogger(__name__)


def extract_dependencies_from_plan_dsl(plan_dsl: Dict[str, Any]) -> List[PlanDependencyCreate]:
    """
    从 Plan DSL 中提取 Agent 依赖关系
    
    Args:
        plan_dsl: Plan DSL 对象（已解析的 JSON/YAML）
        
    Returns:
        dependencies: PlanDependencyCreate 列表
    """
    dependencies = []
    steps = plan_dsl.get("steps", [])
    step_order = 0
    
    def process_step(step: Any, step_order: int) -> int:
        """递归处理 step（支持普通 step 和 parallel block）"""
        if isinstance(step, str):
            # 简写形式：直接是 agent 字符串
            agent_ref = step
            step_id = agent_ref.split(":")[0] if ":" in agent_ref else agent_ref
            agent_key, version = _parse_agent_ref(agent_ref)
            if agent_key:
                dependencies.append(PlanDependencyCreate(
                    agent_key=agent_key,
                    agent_version_tag=version or "stable",
                    alias_in_plan=step_id,
                    step_id=step_id,
                    step_order=step_order,
                ))
            return step_order + 1
        elif isinstance(step, dict) and "agent" not in step and "parallel" not in step:
            # 可能是对象格式的 agent 引用（直接是 agent 对象）
            agent_key, version = _parse_agent_ref(step)
            if agent_key:
                step_id = step.get("id") or agent_key
                dependencies.append(PlanDependencyCreate(
                    agent_key=agent_key,
                    agent_version_tag=version or "stable",
                    alias_in_plan=step_id,
                    step_id=step_id,
                    step_order=step_order,
                ))
            return step_order + 1
        elif isinstance(step, dict):
            if "parallel" in step:
                # Parallel block
                parallel_steps = step.get("parallel", [])
                for sub_step in parallel_steps:
                    step_order = process_step(sub_step, step_order)
                return step_order
            elif "agent" in step or step.get("type") == "approval":
                # StepObject
                agent_ref = step.get("agent")
                # 兼容字符串和对象格式的 step_id 提取
                if isinstance(agent_ref, dict):
                    step_id = step.get("id") or agent_ref.get("key") or agent_ref.get("agent_key")
                elif isinstance(agent_ref, str):
                    step_id = step.get("id") or (agent_ref.split(":")[0] if ":" in agent_ref else agent_ref)
                else:
                    step_id = step.get("id") or str(agent_ref) if agent_ref else None
                
                if agent_ref:
                    agent_key, version = _parse_agent_ref(agent_ref)
                    if agent_key:
                        dependencies.append(PlanDependencyCreate(
                            agent_key=agent_key,
                            agent_version_tag=version or "stable",
                            alias_in_plan=step_id,
                            step_id=step_id,
                            step_order=step_order,
                            input_mapping=step.get("inputs"),
                            output_mapping=step.get("outputs"),
                        ))
                return step_order + 1
        return step_order
    
    for step in steps:
        step_order = process_step(step, step_order)
    
    return dependencies


def _parse_agent_ref(agent_ref: Union[str, Dict[str, Any], None]) -> Tuple[Optional[str], Optional[str]]:
    """
    解析 agent 引用（支持字符串和对象两种格式）
    
    字符串格式：module_agent_id:version 或 module_agent_id
    对象格式：{"key": "module_agent_id", "version": "version"} 或 {"agent_key": "...", "version": "..."}
    
    Args:
        agent_ref: agent 引用（字符串或字典）
    
    Returns:
        (agent_key, version)
    """
    if not agent_ref:
        return None, None
    
    # 如果是字典（对象格式）
    if isinstance(agent_ref, dict):
        # 支持多种字段名
        agent_key = agent_ref.get("key") or agent_ref.get("agent_key") or agent_ref.get("agent")
        version = agent_ref.get("version") or agent_ref.get("version_tag")
        return agent_key, version
    
    # 如果是字符串格式
    if isinstance(agent_ref, str):
        if ":" in agent_ref:
            parts = agent_ref.split(":", 1)
            return parts[0], parts[1]
        else:
            return agent_ref, None
    
    # 其他类型，尝试转换为字符串
    return str(agent_ref), None


def create_plan_from_session(
    db: Session,
    session: models.PlanArchitectSession,
    plan_name: str,
    plan_key: str,
    plan_version: str = "1.0.0",
    plan_description: Optional[str] = None,
    site_id: Optional[Any] = None,
    created_by: Optional[str] = None,
) -> models.SitePlan:
    """
    从 PlanArchitectSession 创建 SitePlan 和 SitePlanVersion
    
    Args:
        db: 数据库会话
        session: PlanArchitectSession 对象
        plan_name: Plan 名称
        plan_key: Plan key（唯一标识）
        plan_version: Plan 版本（默认 "1.0.0"）
        plan_description: Plan 描述
        site_id: 关联的站点 ID
        created_by: 创建者
        
    Returns:
        created_plan: 创建的 SitePlan 对象
    """
    if not session.assembled_plan:
        raise ValueError("Session has no assembled_plan. Please run assemble first.")
    
    plan_dsl = session.assembled_plan.get("plan_dsl")
    if not plan_dsl:
        raise ValueError("assembled_plan.plan_dsl is missing")
    
    # 如果 plan_dsl 是字符串（YAML 或 JSON），尝试解析
    if isinstance(plan_dsl, str):
        # 先尝试 JSON
        try:
            plan_dsl = json.loads(plan_dsl)
        except json.JSONDecodeError:
            # JSON 失败，尝试 YAML
            try:
                import yaml
                plan_dsl = yaml.safe_load(plan_dsl)
            except ImportError:
                raise ValueError("plan_dsl is a string but neither JSON nor YAML parser is available")
            except Exception as e:
                raise ValueError(f"Failed to parse plan_dsl as YAML: {e}")
    
    # 确保 plan_dsl 是字典
    if not isinstance(plan_dsl, dict):
        raise ValueError("plan_dsl must be a dict or parseable YAML/JSON string")
    
    # 先做 Plan DSL 结构校验，提供更友好的错误信息
    try:
        from app.schemas.plan_definition import PlanDefinition
        # 使用 Pydantic 验证 Plan DSL 结构
        plan_definition = PlanDefinition.model_validate(plan_dsl)
        # 验证通过后，使用验证后的数据（确保类型正确）
        plan_dsl = plan_definition.model_dump(exclude_unset=True)
    except Exception as e:
        # 将 Pydantic 验证错误转换为更友好的错误信息
        error_msg = str(e)
        if "validation error" in error_msg.lower() or "field required" in error_msg.lower():
            raise ValueError(f"Plan DSL structure validation failed: {error_msg}. Please check that the plan_dsl contains required fields (name, version, steps).")
        raise ValueError(f"Plan DSL structure validation failed: {error_msg}")
    
    # 提取依赖关系
    dependencies = extract_dependencies_from_plan_dsl(plan_dsl)
    
    # 验证依赖
    agents_map, validation = validate_site_plan_dependencies(
        db, dependencies, require_version_lock=True, execution_mode="production"
    )
    if not validation.is_valid:
        raise ValueError(f"Plan dependencies validation failed: {validation.errors}")
    
    # 创建 SitePlan
    site_plan = models.SitePlan(
        key=plan_key,
        name=plan_name,
        description=plan_description or session.user_request,
        site_id=site_id,
        status="draft",
        created_by=created_by,
    )
    db.add(site_plan)
    db.flush()
    
    # 将 plan_dsl 转换为字符串（优先 YAML，否则 JSON）
    if isinstance(plan_dsl, dict):
        try:
            import yaml
            definition_text = yaml.dump(plan_dsl, allow_unicode=True, default_flow_style=False)
        except ImportError:
            # 如果没有 yaml，使用 JSON
            definition_text = json.dumps(plan_dsl, ensure_ascii=False, indent=2)
    else:
        definition_text = str(plan_dsl)
    
    # 创建 SitePlanVersion
    site_plan_version = models.SitePlanVersion(
        plan_id=site_plan.id,
        version=plan_version,
        status="draft",
        is_latest=True,
        definition=definition_text,
        global_input_schema=plan_dsl.get("input_schema") or session.assembled_plan.get("input_schema"),
        global_output_schema=plan_dsl.get("output_schema") or session.assembled_plan.get("output_schema"),
    )
    db.add(site_plan_version)
    db.flush()
    
    # 创建依赖关系
    for dep in dependencies:
        agent = agents_map.get(dep.agent_key)
        if not agent:
            logger.warning(f"Agent {dep.agent_key} not found in agents_map, skipping dependency")
            continue
        
        db.add(
            models.SitePlanDependency(
                plan_version_id=site_plan_version.id,
                agent_id=agent.id,
                agent_version_tag=dep.agent_version_tag,
                alias_in_plan=dep.alias_in_plan,
                step_id=dep.step_id,
                step_order=dep.step_order,
                input_mapping=dep.input_mapping,
                output_mapping=dep.output_mapping,
            )
        )
    
    # 更新 session（但不 commit，由调用方统一 commit）
    session.created_plan_id = site_plan.id
    session.was_accepted = True
    session.status = "accepted"
    
    # 不在这里 commit，由调用方统一管理事务
    db.flush()
    db.refresh(site_plan)
    
    return site_plan
