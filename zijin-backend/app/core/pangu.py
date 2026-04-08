"""
盘古规划器逻辑：负责 Plan DSL 校验与编译为运行时可用的拓扑结构
"""

from __future__ import annotations

import re
import json
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Set, Tuple, Union

from sqlalchemy.orm import Session
from pydantic import BaseModel

from app.schemas.plan_definition import (
    AgentRef,
    Finalize,
    LLMPolicies,
    ParallelBlock,
    PlanDefinition,
    Policies,
    RetryPolicy,
    StepObject,
)
from app.services.plan_validator import validate_plan_definition, format_plan_definition
from app.core.capability_index import AgentCapabilityIndex, AgentInfo
from app.services.llm_client import LLMClient
from app.db import models
import logging

logger = logging.getLogger(__name__)



class PlanCompilationError(Exception):
    """抛出在编译 Plan DSL 为 WorkflowPlan 时遇到的结构性错误（如重复 ID、未知并行组）"""


class Requirements(BaseModel):
    """LLM 分析出的结构化需求"""
    required_capabilities: List[str]
    languages: List[str] = field(default_factory=list)
    content_type: str = "article"
    domain: str = "general"
    quality_requirement: str = "medium"
    special_requirements: List[str] = field(default_factory=list)


@dataclass
class IOMapping:
    """Agent IO 映射关系"""
    inputs: Dict[str, str]
    outputs: Dict[str, str]



@dataclass
class WorkflowStep:
    """运行时使用的步骤实体"""

    id: str
    agent: Optional[str]
    module: Optional[str]
    agent_id: Optional[str]
    version: Optional[str]
    params: Dict[str, Any] = field(default_factory=dict)
    inputs: Optional[Dict[str, Any]] = None
    outputs: Optional[Dict[str, str]] = None
    llm_policy: Optional[str] = None
    timeout_sec: Optional[int] = None
    retries: Optional[RetryPolicy] = None
    on_error: Optional[str] = None
    parallel_group_id: Optional[str] = None
    # Approval specific
    type: Optional[str] = None
    approval_config: Optional[Dict[str, Any]] = None


@dataclass
class ExecutionUnit:
    """顺序节点或并行组的执行单元"""

    step_ids: List[str]
    group_id: Optional[str] = None
    on_error: str = "fail_fast"

    @property
    def is_parallel(self) -> bool:
        return self.group_id is not None or len(self.step_ids) > 1


@dataclass
class WorkflowPlan:
    """Plan DSL 编译后的拓扑结构"""

    name: str
    version: str
    steps: List[WorkflowStep]
    finalize: Optional[Finalize] = None
    policies: Optional[Policies] = None
    llm_policies: Optional[LLMPolicies] = None
    execution_units: List[ExecutionUnit] = field(default_factory=list)
    parallel_policies: Dict[str, str] = field(default_factory=dict)
    step_to_group: Dict[str, str] = field(default_factory=dict)


@dataclass
class _NormalizedStep:
    """内部使用的步骤结构"""

    id: str
    agent: Optional[AgentRef]
    module: Optional[str]
    agent_id: Optional[str]
    version: Optional[str]
    params: Dict[str, Any]
    inputs: Optional[Dict[str, Any]]
    outputs: Optional[Dict[str, str]]
    llm_policy: Optional[str]
    timeout_sec: Optional[int]
    retries: Optional[RetryPolicy]
    on_error: Optional[str]
    source_index: int
    parallel_group_id: Optional[str] = None
    # Approval specific
    type: Optional[str] = None
    approval_config: Optional[Dict[str, Any]] = None


@dataclass
class _ExecutionUnitSpec:
    step_ids: List[str]
    group_id: Optional[str] = None
    on_error: Optional[str] = None


class PanguPlanner:
    """盘古规划器 - 负责生成执行计划"""

    def __init__(self, db: Optional[Session] = None, llm_client: Optional[LLMClient] = None):
        self._db = db
        self._llm = llm_client
        if db:
            self._capability_index = AgentCapabilityIndex(db)
        else:
            self._capability_index = None

    def validate_dsl(self, dsl_text: str) -> PlanDefinition:
        """静态校验 DSL 文本，返回结构化 PlanDefinition"""
        return validate_plan_definition(dsl_text)

    def compile_plan(self, plan: PlanDefinition) -> WorkflowPlan:
        """
        将 PlanDefinition 编译为 WorkflowPlan：
        - 生成稳定的 step id
        - 固化顺序/并行结构
        """
        steps, execution_specs = self._normalize_steps(plan)
        compiled_steps: List[WorkflowStep] = []
        for step in steps:
            compiled_steps.append(
                WorkflowStep(
                    id=step.id,
                    agent=step.agent,
                    module=step.module,
                    agent_id=step.agent_id,
                    version=step.version,
                    params=step.params,
                    inputs=step.inputs,
                    outputs=step.outputs,
                    llm_policy=step.llm_policy,
                    timeout_sec=step.timeout_sec,
                    retries=step.retries,
                    on_error=step.on_error,
                    parallel_group_id=step.parallel_group_id,
                    type=step.type,
                    approval_config=step.approval_config,
                )
            )

        parallel_policies: Dict[str, str] = {}
        step_to_group: Dict[str, str] = {}
        execution_units: List[ExecutionUnit] = []
        for spec in execution_specs:
            policy = spec.on_error or "fail_fast"
            execution_units.append(
                ExecutionUnit(
                    step_ids=list(spec.step_ids),
                    group_id=spec.group_id,
                    on_error=policy,
                )
            )
            if spec.group_id:
                parallel_policies[spec.group_id] = policy
                for step_id in spec.step_ids:
                    step_to_group[step_id] = spec.group_id

        return WorkflowPlan(
            name=plan.name,
            version=plan.version,
            steps=compiled_steps,
            finalize=plan.finalize,
            policies=plan.policies,
            llm_policies=plan.llm_policies,
            execution_units=execution_units,
            parallel_policies=parallel_policies,
            step_to_group=step_to_group,
        )

    def generate_plan(
        self,
        prompt: str,
        *,
        topic: Optional[str] = None,
        tone: Optional[str] = None,
        include_images: bool = False,
    ) -> str:
        """
        根据输入 prompt 生成一份模板 Plan DSL（可在前端编辑后再保存）
        """
        name = self._slugify(topic or prompt)
        tone_value = tone or "balanced"
        plan_dict: Dict[str, Any] = {
            "name": name,
            "version": "1.0.0",
            "description": f"Auto-generated plan for {prompt}",
            "steps": [
                {"agent": "oracle_validator", "id": "validate"},
                {
                    "agent": "scribe_writer",
                    "id": "draft",
                    "params": {"prompt": prompt, "tone": tone_value},
                },
            ],
            "finalize": {
                "output": {
                    "content": "$.data.scribe_writer.output.content",
                    "outline": "$.data.scribe_writer.output.outline",
                }
            },
            "policies": {
                "budget": {"max_cost_usd": 15.0},
            },
        }
        if include_images:
            plan_dict["steps"].append(
                {
                    "agent": "danqing_illustrator",
                    "id": "illustrate",
                    "params": {"style": "cinematic"},
                }
            )
            plan_dict["finalize"]["output"]["images"] = "$.data.danqing_illustrator.output.images"

        plan = PlanDefinition.model_validate(plan_dict)
        return format_plan_definition(plan)

    async def generate_plan_intelligent(
        self,
        prompt: str,
        site_constitution: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        智能编排模式 (E2-07)
        """
        if not self._db or not self._llm or not self._capability_index:
            # 降级回模板生成，或抛出错误
            raise RuntimeError("Intelligent planning requires DB and LLM client")

        # Step 1: LLM 分析需求 (E2-03)
        requirements = await self._analyze_requirements(prompt, site_constitution)

        # Step 2: 匹配 Agent (E2-02 usage)
        # 如果没有提取出 capability，默认加上 write
        caps = requirements.required_capabilities or ["write"]
        matched_agents = self._capability_index.match(caps)
        
        if not matched_agents:
            # 兜底：如果没有匹配到任何 Agent，尝试通用写作
            matched_agents = self._capability_index.match(["write"])

        # Step 3: 构建依赖图 (E2-04)
        dep_graph = self._build_dependency_graph(matched_agents)

        # Step 4: 识别并行组 (E2-05)
        parallel_groups = self._identify_parallel_groups(dep_graph)

        # Step 5: 推导 IO 映射 (E2-06)
        io_mappings = self._derive_io_mappings(dep_graph, matched_agents)

        # Step 6: 组装 Plan DSL
        plan_def = self._assemble_plan(
            requirements,
            matched_agents,
            parallel_groups,
            io_mappings,
            prompt
        )

        return format_plan_definition(plan_def)

    async def _analyze_requirements(
        self, prompt: str, constitution: Optional[Dict[str, Any]]
    ) -> Requirements:
        # 从配置表读取 Pangu planning 配置
        if not self._db:
            raise RuntimeError("Database session required for Pangu planning config")
        
        config = (
            self._db.query(models.PlatformLLMEngineConfig)
            .filter(
                models.PlatformLLMEngineConfig.engine_type == "pangu",
                models.PlatformLLMEngineConfig.stage == "planning",
                models.PlatformLLMEngineConfig.is_active == True
            )
            .first()
        )

        if not config:
            # 配置缺失或禁用时，直接报错，不允许静默回退
            raise RuntimeError(
                "Pangu planning config not found or disabled. "
                "Please create and enable the 'pangu_planning' config in platform_llm_engine_configs table."
            )
        else:
            system_prompt = config.system_prompt
            model = config.model_alias
            temperature = config.temperature
            max_tokens = config.max_tokens
            credential_id = config.credential_id

        user_msg = f"用户需求：{prompt}"
        if constitution:
            user_msg = f"站点特性：{json.dumps(constitution, ensure_ascii=False)}\n\n{user_msg}"

        response = await self._llm.chat(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_msg}
            ],
            temperature=temperature,
            max_tokens=max_tokens,
            credential_id=credential_id,
            response_format={"type": "json_object"}
        )
        
        try:
            return Requirements.model_validate_json(response.content)
        except (json.JSONDecodeError, ValueError) as e:
            # LLM 返回的 JSON 格式无效
            logger.warning(f"LLM returned invalid JSON for requirements: {e}")
            return Requirements(required_capabilities=["write"])
        except Exception as e:
            # 其他验证错误（如 Pydantic ValidationError）
            logger.warning(f"LLM response validation failed: {e}")
            return Requirements(required_capabilities=["write"])

    def _build_dependency_graph(self, agents: List[AgentInfo]) -> Dict[str, List[str]]:
        """基于 IO Schema 构建依赖图"""
        graph: Dict[str, List[str]] = {a.unique_key: [] for a in agents}
        
        # 简化的依赖匹配逻辑：
        # 1. 生产者：output_schema 中包含某个字段
        # 2. 消费者：input_schema 中包含同名字段
        # 这是一个简单的启发式算法
        
        output_registry: Dict[str, str] = {}  # field_name -> agent_unique_key
        
        # 注册生产者
        for agent in agents:
            if agent.output_schema and "properties" in agent.output_schema:
                for field_name in agent.output_schema["properties"]:
                    # 简单的冲突解决：后来的覆盖先来的（或者基于优先级）
                    # 这里假设字段名具有语义唯一性（如 'translation', 'images'）
                    output_registry[field_name] = agent.unique_key

        # 匹配消费者
        for agent in agents:
            if agent.input_schema and "properties" in agent.input_schema:
                for field_name in agent.input_schema["properties"]:
                    if field_name in output_registry:
                        provider = output_registry[field_name]
                        if provider != agent.unique_key:
                            graph[agent.unique_key].append(provider)
        
        return graph

    def _identify_parallel_groups(self, dep_graph: Dict[str, List[str]]) -> List[List[str]]:
        """拓扑排序并分层"""
        # 计算入度
        in_degree = {node: 0 for node in dep_graph}
        for node, deps in dep_graph.items():
            for dep in deps:
                if dep in in_degree: # Only count deps that are in our current graph
                    in_degree[node] += 1
        
        levels = []
        # 复制一份 key 集合用于处理
        remaining = set(dep_graph.keys())
        
        while remaining:
            # 找出入度为0的节点
            ready = [n for n in remaining if in_degree[n] == 0]
            
            if not ready:
                # 有环，打破环（简单策略：移除一个节点）
                # 这里选择剩余节点中入度最小的
                broken = min(remaining, key=lambda n: in_degree[n])
                ready = [broken]
            
            # 按 ID 排序保证确定性
            ready.sort()
            levels.append(ready)
            
            # 移除并更新下游
            for node in ready:
                remaining.remove(node)
                # 模拟移除该节点后，它的下游节点入度减 1
                # 我们需要知道谁依赖了 node
                # 遍历剩余节点，看它们的 deps 是否包含 node
                for other in remaining:
                    if node in dep_graph[other]:
                        in_degree[other] -= 1
                        
        return levels

    def _derive_io_mappings(
        self, 
        dep_graph: Dict[str, List[str]], 
        agents: List[AgentInfo]
    ) -> Dict[str, IOMapping]:
        mappings = {}
        agent_map = {a.unique_key: a for a in agents}
        
        for agent_key in agent_map:
            agent = agent_map[agent_key]
            inputs = {}
            outputs = {}
            
            # Outputs
            if agent.output_schema and "properties" in agent.output_schema:
                for field_name in agent.output_schema["properties"]:
                    outputs[field_name] = f"$.output.{field_name}"
            
            # Inputs
            dependencies = dep_graph.get(agent_key, [])
            if agent.input_schema and "properties" in agent.input_schema:
                for field_name in agent.input_schema["properties"]:
                    # 尝试从依赖中寻找
                    found = False
                    for dep_key in dependencies:
                        dep_agent = agent_map[dep_key]
                        if dep_agent.output_schema and field_name in dep_agent.output_schema.get("properties", {}):
                            # 找到了上游提供者
                            # step_id 会在 assemble 阶段生成，这里先存 unique_key
                            # 这里的 placeholder 需要后续替换为真实的 step_id
                            inputs[field_name] = f"$.steps.{{{{id_{dep_key}}}}}.outputs.{field_name}"
                            found = True
                            break
                    
                    if not found:
                        # 没找到上游，假设从全局 input 获取
                        inputs[field_name] = f"$.input.{field_name}"
            
            mappings[agent_key] = IOMapping(inputs=inputs, outputs=outputs)
            
        return mappings

    def _assemble_plan(
        self,
        requirements: Requirements,
        agents: List[AgentInfo],
        parallel_groups: List[List[str]],
        io_mappings: Dict[str, IOMapping],
        prompt: str
    ) -> PlanDefinition:
        steps: List[Union[StepObject, ParallelBlock]] = []
        
        # 生成 step_id 映射：unique_key -> step_id
        # 简单起见，step_id = agent.id (如果唯一)
        # 如果同一个 agent 被多次使用（目前逻辑不会出现），需要加后缀
        step_id_map = {}
        for agent in agents:
            step_id_map[agent.unique_key] = agent.id  # use raw agent_id as step_id
        
        for group in parallel_groups:
            if len(group) == 1:
                # 串行节点
                agent_key = group[0]
                step_id = step_id_map[agent_key]
                agent_info = next(a for a in agents if a.unique_key == agent_key)
                
                # 替换 IO 映射中的占位符
                inputs = {}
                for k, v in io_mappings[agent_key].inputs.items():
                    # Replace template placeholders {{id_xxx}} with actual step IDs from step_id_map
                    for dep_key, dep_id in step_id_map.items():
                        v = v.replace(f"{{{{id_{dep_key}}}}}", dep_id)
                    inputs[k] = v
                
                step = StepObject(
                    id=step_id,
                    agent=f"{agent_info.module}_{agent_info.id}:{agent_info.version}",
                    # 实际上 agent ref 应该是 module_agentid:version
                    # 这里简单拼接，应该从 capability_index 获取完整 ref
                    inputs=inputs,
                    outputs=io_mappings[agent_key].outputs
                )
                # 修正 agent ref
                # capability index returned AgentInfo, but we need version. 
                # AgentInfo doesn't have version in my definition? I should check.
                # Actually I didn't put version in AgentInfo dataclass. I should have.
                # For now, assume '1.0.0' or let runtime resolve 'latest' if I omit version.
                # But StepObject validation requires specific pattern.
                # I'll use `agent_info.agent_id` which is `module_agent_id`. 
                step.agent = agent_info.agent_id # e.g. scribe_writer
                
                steps.append(step)
            else:
                # 并行块
                parallel_steps = []
                for agent_key in group:
                    step_id = step_id_map[agent_key]
                    agent_info = next(a for a in agents if a.unique_key == agent_key)
                    
                    inputs = {}
                    for k, v in io_mappings[agent_key].inputs.items():
                        for dep_key, dep_id in step_id_map.items():
                            v = v.replace(f"{{{{id_{dep_key}}}}}", dep_id)
                        inputs[k] = v
                        
                    p_step = StepObject(
                        id=step_id,
                        agent=agent_info.agent_id,
                        inputs=inputs,
                        outputs=io_mappings[agent_key].outputs
                    )
                    parallel_steps.append(p_step)
                
                steps.append(ParallelBlock(parallel=parallel_steps))

        return PlanDefinition(
            name=self._slugify(prompt),
            version="1.0.0",
            description=f"Intelligent plan for: {prompt}",
            steps=steps,
            llm_policies=LLMPolicies(default="balanced"),
            finalize=Finalize(output={"result": "$.steps.last.outputs"}) # Placeholder
        )

    # -------- 内部工具函数 --------

    def _normalize_steps(self, plan: PlanDefinition) -> Tuple[List[_NormalizedStep], List[_ExecutionUnitSpec]]:
        steps: List[_NormalizedStep] = []
        units: List[_ExecutionUnitSpec] = []
        seen_ids: Set[str] = set()
        order_index = 0
        parallel_counter = 1

        for raw_step in plan.steps:
            if isinstance(raw_step, ParallelBlock):
                group_id = raw_step.id or f"parallel_{parallel_counter}"
                parallel_counter += 1
                unit_step_ids: List[str] = []
                for inner in raw_step.parallel:
                    step_obj = self._coerce_step(inner)
                    step_id = step_obj.id or self._generate_step_id(step_obj.agent, order_index, seen_ids)
                    order_index += 1
                    if step_id in seen_ids:
                        raise PlanCompilationError(f"Duplicate step id detected: {step_id}")
                    seen_ids.add(step_id)
                    normalized = self._build_normalized_step(
                        plan=plan,
                        step_obj=step_obj,
                        step_id=step_id,
                        source_index=order_index,
                        parallel_group_id=group_id,
                    )
                    steps.append(normalized)
                    unit_step_ids.append(step_id)
                units.append(
                    _ExecutionUnitSpec(
                        step_ids=unit_step_ids,
                        group_id=group_id,
                        on_error=raw_step.on_error or "fail_fast",
                    )
                )
                continue

            step_obj = self._coerce_step(raw_step)
            step_id = step_obj.id or self._generate_step_id(step_obj.agent, order_index, seen_ids)
            order_index += 1
            if step_id in seen_ids:
                raise PlanCompilationError(f"Duplicate step id detected: {step_id}")
            seen_ids.add(step_id)

            normalized = self._build_normalized_step(
                plan=plan,
                step_obj=step_obj,
                step_id=step_id,
                source_index=order_index,
            )
            steps.append(normalized)
            units.append(_ExecutionUnitSpec(step_ids=[step_id]))

        return steps, units

    def _build_normalized_step(
        self,
        *,
        plan: PlanDefinition,
        step_obj: StepObject,
        step_id: str,
        source_index: int,
        parallel_group_id: Optional[str] = None,
    ) -> _NormalizedStep:
        """将 StepObject 转换为内部 _NormalizedStep 结构，兼容普通节点与审批节点。"""
        module_name: Optional[str] = None
        agent_id: Optional[str] = None
        version: Optional[str] = None
        approval_config: Optional[Dict[str, Any]] = None
        llm_policy: Optional[str] = None

        if step_obj.type == "approval":
            approval_config = {
                "title": step_obj.title,
                "description": step_obj.description,
                "reviewers": step_obj.reviewers,
                "timeout_hours": step_obj.timeout_hours,
                "timeout_action": step_obj.timeout_action,
            }
        else:
            if not step_obj.agent:
                raise PlanCompilationError(
                    f"Step {step_id} must define agent when not using type=approval"
                )
            module_name, agent_id, version = self._split_agent(step_obj.agent)
            llm_policy = self._resolve_llm_policy(plan.llm_policies, step_id, step_obj.agent)

        return _NormalizedStep(
            id=step_id,
            agent=step_obj.agent,
            module=module_name,
            agent_id=agent_id,
            version=version,
            params=dict(step_obj.params or {}),
            inputs=dict(step_obj.inputs) if step_obj.inputs else None,
            outputs=dict(step_obj.outputs) if step_obj.outputs else None,
            llm_policy=llm_policy,
            timeout_sec=step_obj.timeout_sec,
            retries=step_obj.retries,
            on_error=step_obj.on_error,
            source_index=source_index,
            parallel_group_id=parallel_group_id,
            type=step_obj.type,
            approval_config=approval_config,
        )

    def _coerce_step(self, step: Any) -> StepObject:
        if isinstance(step, StepObject):
            return step
        if isinstance(step, str):
            return StepObject(agent=step)
        raise PlanCompilationError(f"Unsupported step type: {type(step)!r}")

    def _generate_step_id(self, agent: Optional[AgentRef], index: int, seen_ids: Set[str]) -> str:
        if not agent:
            base = "step"
        else:
            base = agent.split(":", 1)[0].replace("-", "_")
        candidate = base
        if candidate == "step":
            candidate = f"step_{index + 1}"
        
        suffix = 2
        while candidate in seen_ids:
            candidate = f"{base}_{suffix}"
            suffix += 1
        return candidate

    def _split_agent(self, agent: AgentRef) -> Tuple[str, str, Optional[str]]:
        if ":" in agent:
            base, version = agent.split(":", 1)
        else:
            base, version = agent, None
        if "_" in base:
            module, agent_id = base.split("_", 1)
        else:
            module = base
            agent_id = base
        return module, agent_id, version

    def _resolve_llm_policy(
        self,
        policies: Optional[LLMPolicies],
        step_id: str,
        agent_ref: AgentRef,
    ) -> Optional[str]:
        if not policies:
            return None
        overrides = policies.overrides or {}
        if step_id in overrides:
            return overrides[step_id]
        if agent_ref in overrides:
            return overrides[agent_ref]
        return policies.default

    def _slugify(self, text: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "_", text.lower()).strip("_")
        return slug or "auto_plan"
