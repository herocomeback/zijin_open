"""
Plan Architect 增强服务（4 节点流程）
支持 decompose -> select -> validate -> assemble 完整流程
"""
import json
import logging
import time
import asyncio
from typing import Dict, Any, Optional, List
from uuid import UUID
from sqlalchemy.orm import Session

from app.db import models
from app.services.llm_client import LLMClient
from app.services.plan_architect_agent_retrieval import PlanArchitectAgentRetrieval

logger = logging.getLogger(__name__)


class PlanArchitectEnhancedService:
    """
    Plan Architect 增强服务
    管理 4 节点流程：decompose -> select -> validate -> assemble
    """
    
    def __init__(self, db: Session):
        self.db = db
        self.llm_client = LLMClient()
        self.agent_retrieval = PlanArchitectAgentRetrieval(db)
    
    async def get_prompt_config(self, stage: str):
        """获取指定阶段的 Prompt 配置"""
        config = (
            self.db.query(models.PlatformLLMEngineConfig)
            .filter(
                models.PlatformLLMEngineConfig.engine_type == "plan_architect",
                models.PlatformLLMEngineConfig.stage == stage,
                models.PlatformLLMEngineConfig.is_active == True
            )
            .first()
        )
        return config
    
    def _record_history(
        self,
        session: models.PlanArchitectSession,
        stage: str,
        action: str,
        input_data: Optional[Dict[str, Any]] = None,
        output_data: Optional[Dict[str, Any]] = None,
        llm_call_metadata: Optional[Dict[str, Any]] = None,
        user_modifications: Optional[Dict[str, Any]] = None,
        error_info: Optional[Dict[str, Any]] = None,
        created_by: Optional[str] = None,
    ):
        """记录操作历史到 session_history 表"""
        try:
            history = models.PlanArchitectSessionHistory(
                session_id=session.id,
                stage=stage,
                action=action,
                input_data=input_data,
                output_data=output_data,
                llm_call_metadata=llm_call_metadata,
                user_modifications=user_modifications,
                error_info=error_info,
                created_by=created_by,
            )
            self.db.add(history)
            # 不立即 commit，由调用方统一 commit
        except Exception as e:
            # 历史记录失败不应影响主流程
            logger.warning(f"Failed to record history for session {session.id}, stage {stage}: {e}")
    
    def _apply_user_overrides(self, session: models.PlanArchitectSession, stage: str, default_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        应用用户修改（override）- 深度合并
        
        Args:
            session: Session 对象
            stage: 阶段名称
            default_data: 默认数据（LLM 生成的结果）
            
        Returns:
            应用了用户修改后的数据
        """
        user_modifications = session.user_modifications or {}
        stage_overrides = user_modifications.get(stage, {})
        
        if not stage_overrides:
            return default_data
        
        # 确保 default_data 是字典
        if not isinstance(default_data, dict):
            # 如果不是字典，直接返回用户修改（如果也是字典）
            if isinstance(stage_overrides, dict):
                return stage_overrides.copy()
            return default_data
        
        # 确保 stage_overrides 是字典
        if not isinstance(stage_overrides, dict):
            return default_data
        
        # 深度合并用户修改
        def deep_merge(base: Dict[str, Any], override: Dict[str, Any]) -> Dict[str, Any]:
            """深度合并两个字典"""
            result = base.copy() if base else {}
            for key, value in override.items():
                if key in ["updated_at", "updated_by"]:
                    continue  # 跳过元数据字段
                if isinstance(value, dict) and isinstance(result.get(key), dict):
                    # 递归深度合并
                    result[key] = deep_merge(result[key], value)
                elif isinstance(value, list):
                    # 列表直接替换（如果需要更复杂的合并逻辑，可以后续扩展）
                    result[key] = value
                else:
                    # 其他类型直接替换
                    result[key] = value
            return result
        
        return deep_merge(default_data, stage_overrides)
    
    async def execute_decompose(
        self,
        session: models.PlanArchitectSession,
        user_request: str,
        context: Optional[Dict[str, Any]] = None,
        created_by: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        执行 decompose 节点（任务分解）
        
        Returns:
            decompose_result: {
                "understanding": "...",
                "tasks": [...],
                "notes": "..."
            }
        """
        config = await self.get_prompt_config("decompose")
        if not config:
            raise ValueError(f"Prompt config not found for stage: decompose")
        
        # 构建 user prompt（使用真正的 Jinja2 模板渲染）
        # 同时提供 context 的 JSON 字符串和原对象，满足不同使用场景：
        # - context_json: 用于直接展示（{{context}} 会输出格式化的 JSON）
        # - context: 用于 Jinja2 控制结构（{% for item in context %} 等）
        context_json = json.dumps(context, ensure_ascii=False, indent=2) if context else None
        
        user_prompt = self._render_template(
            template=config.user_prompt_template or "用户需求：{{user_request}}",
            variables={
                "user_request": user_request,
                "context": context,  # 原对象，支持 Jinja2 控制结构
                "context_json": context_json,  # JSON 字符串，用于直接展示
            }
        )
        
        # 调用 LLM
        messages = [
            {"role": "system", "content": config.system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        # 优先使用 config 的 credential_id，其次使用 session 的
        credential_id = config.credential_id or (str(session.credential_id) if session.credential_id else None)
        
        # 重试逻辑：对 JSON 解析失败和字段缺失进行重试
        max_retries = 2
        last_error = None
        
        for attempt in range(max_retries + 1):
            try:
                response = await self.llm_client.chat(
                    model=config.model_alias,
                    messages=messages,
                    temperature=config.temperature,
                    max_tokens=config.max_tokens,
                    top_p=config.top_p,
                    timeout_ms=config.timeout_ms,
                    credential_id=credential_id,
                    response_format={"type": "json_object"}  # 强制 JSON 输出
                )
                
                # 解析 JSON 响应
                try:
                    result = json.loads(response.content)
                except json.JSONDecodeError:
                    import re
                    json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
                    if json_match:
                        result = json.loads(json_match.group())
                    else:
                        raise ValueError(f"Failed to parse LLM response as JSON: {response.content}")
                
                # 验证输出格式
                if "tasks" not in result:
                    raise ValueError("LLM response missing 'tasks' field")
                
                # 成功，跳出重试循环
                break
                
            except (ValueError, json.JSONDecodeError) as e:
                last_error = e
                if attempt < max_retries:
                    logger.warning(f"[Plan Architect] Decompose attempt {attempt + 1} failed: {e}, retrying...")
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
                else:
                    raise
            except Exception as e:
                # 非 JSON/字段错误，不重试
                raise
        else:
            # 所有重试都失败
            raise last_error or ValueError("Failed to execute decompose after retries")
        
        # 记录 LLM 调用
        llm_calls = session.llm_calls or []
        llm_calls.append({
            "stage": "decompose",
            "model": config.model_alias,
            "tokens": response.usage.get("total_tokens", 0) if response.usage else 0,
            "timestamp": time.time()
        })
        
        # 应用用户修改（如果有）
        result = self._apply_user_overrides(session, "decompose", result)
        
        # 记录到 session_history
        self._record_history(
            session=session,
            stage="decompose",
            action="execute",
            input_data={"user_request": user_request, "context": context},
            output_data=result,
            llm_call_metadata={
                "model": config.model_alias,
                "tokens": response.usage.get("total_tokens", 0) if response.usage else 0,
                "temperature": config.temperature,
            },
            created_by=created_by,
        )
        
        session.decomposed_tasks = result
        session.llm_calls = llm_calls
        session.total_tokens = (session.total_tokens or 0) + (response.usage.get("total_tokens", 0) if response.usage else 0)
        
        return result
    
    async def execute_select(
        self,
        session: models.PlanArchitectSession,
        tasks: List[Dict[str, Any]],
        candidate_agents: Dict[str, List[Dict[str, Any]]],
        created_by: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        执行 select 节点（Agent 选择）
        
        Args:
            tasks: 任务列表
            candidate_agents: 每个任务的候选 Agent 列表
        
        Returns:
            select_result: {
                "selections": [...],
                "unmatched_tasks": [...],
                "overall_confidence": "..."
            }
        """
        config = await self.get_prompt_config("select")
        if not config:
            raise ValueError(f"Prompt config not found for stage: select")
        
        # 构建 user prompt（使用真正的 Jinja2 模板渲染）
        tasks_json = json.dumps(tasks, ensure_ascii=False, indent=2)
        candidate_agents_json = json.dumps(candidate_agents, ensure_ascii=False, indent=2)
        
        user_prompt = self._render_template(
            template=config.user_prompt_template or "",
            variables={
                "tasks_json": tasks_json,
                "candidate_agents_json": candidate_agents_json,
            }
        )
        
        # 调用 LLM
        messages = [
            {"role": "system", "content": config.system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        # 优先使用 config 的 credential_id，其次使用 session 的
        credential_id = config.credential_id or (str(session.credential_id) if session.credential_id else None)
        
        # 重试逻辑：对 JSON 解析失败和字段缺失进行重试
        max_retries = 2
        last_error = None
        
        for attempt in range(max_retries + 1):
            try:
                response = await self.llm_client.chat(
                    model=config.model_alias,
                    messages=messages,
                    temperature=config.temperature,
                    max_tokens=config.max_tokens,
                    top_p=config.top_p,
                    timeout_ms=config.timeout_ms,
                    credential_id=credential_id,
                    response_format={"type": "json_object"}  # 强制 JSON 输出
                )
                
                # 解析 JSON 响应
                try:
                    result = json.loads(response.content)
                except json.JSONDecodeError:
                    import re
                    json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
                    if json_match:
                        result = json.loads(json_match.group())
                    else:
                        raise ValueError(f"Failed to parse LLM response as JSON: {response.content}")
                
                # 基本字段验证
                if not isinstance(result, dict):
                    raise ValueError(f"LLM response is not a JSON object: {type(result)}")
                
                # 验证 select 输出格式
                if "selections" not in result:
                    raise ValueError("LLM response missing 'selections' field (required for select)")
                
                # 成功，跳出重试循环
                break
                
            except (ValueError, json.JSONDecodeError) as e:
                last_error = e
                if attempt < max_retries:
                    logger.warning(f"[Plan Architect] Select attempt {attempt + 1} failed: {e}, retrying...")
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
                else:
                    raise
            except Exception as e:
                raise
        else:
            raise last_error or ValueError("Failed to execute select after retries")
        
        # 记录 LLM 调用
        llm_calls = session.llm_calls or []
        llm_calls.append({
            "stage": "select",
            "model": config.model_alias,
            "tokens": response.usage.get("total_tokens", 0) if response.usage else 0,
            "timestamp": time.time()
        })
        
        # 应用用户修改（如果有）
        result = self._apply_user_overrides(session, "select", result)
        
        # 记录到 session_history
        self._record_history(
            session=session,
            stage="select",
            action="execute",
            input_data={"tasks": tasks, "candidate_agents": candidate_agents},
            output_data=result,
            llm_call_metadata={
                "model": config.model_alias,
                "tokens": response.usage.get("total_tokens", 0) if response.usage else 0,
                "temperature": config.temperature,
            },
            created_by=created_by,
        )
        
        session.select_result = result
        session.llm_calls = llm_calls
        session.total_tokens = (session.total_tokens or 0) + (response.usage.get("total_tokens", 0) if response.usage else 0)
        
        return result
    
    async def execute_validate(
        self,
        session: models.PlanArchitectSession,
        selected_agents: List[Dict[str, Any]],
        plan_input_schema: Optional[Dict[str, Any]] = None,
        created_by: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        执行 validate 节点（Schema 校验）
        
        Args:
            selected_agents: 已选择的 Agent 列表
            plan_input_schema: Plan 的输入 Schema
        
        Returns:
            validate_result: {
                "is_compatible": bool,
                "compatibility_checks": [...],
                "suggested_adapters": [...],
                "overall_assessment": "..."
            }
        """
        config = await self.get_prompt_config("validate")
        if not config:
            raise ValueError(f"Prompt config not found for stage: validate")
        
        # 构建 agent_chain_json（按执行顺序排列）
        agent_chain_json = json.dumps(selected_agents, ensure_ascii=False, indent=2)
        plan_input_schema_json = json.dumps(plan_input_schema or {}, ensure_ascii=False, indent=2)
        
        user_prompt = self._render_template(
            template=config.user_prompt_template or "",
            variables={
                "agent_chain_json": agent_chain_json,
                "plan_input_schema": plan_input_schema_json,
            }
        )
        
        # 调用 LLM
        messages = [
            {"role": "system", "content": config.system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        # 优先使用 config 的 credential_id，其次使用 session 的
        credential_id = config.credential_id or (str(session.credential_id) if session.credential_id else None)
        
        # 重试逻辑：对 JSON 解析失败和字段缺失进行重试
        max_retries = 2
        last_error = None
        
        for attempt in range(max_retries + 1):
            try:
                response = await self.llm_client.chat(
                    model=config.model_alias,
                    messages=messages,
                    temperature=config.temperature,
                    max_tokens=config.max_tokens,
                    top_p=config.top_p,
                    timeout_ms=config.timeout_ms,
                    credential_id=credential_id,
                    response_format={"type": "json_object"}  # 强制 JSON 输出
                )
                
                # 解析 JSON 响应
                try:
                    result = json.loads(response.content)
                except json.JSONDecodeError:
                    import re
                    json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
                    if json_match:
                        result = json.loads(json_match.group())
                    else:
                        raise ValueError(f"Failed to parse LLM response as JSON: {response.content}")
                
                # 基本字段验证
                if not isinstance(result, dict):
                    raise ValueError(f"LLM response is not a JSON object: {type(result)}")
                
                # 验证 validate 输出格式
                if "is_compatible" not in result:
                    raise ValueError("LLM response missing 'is_compatible' field (required for validate)")
                
                # 成功，跳出重试循环
                break
                
            except (ValueError, json.JSONDecodeError) as e:
                last_error = e
                if attempt < max_retries:
                    logger.warning(f"[Plan Architect] Validate attempt {attempt + 1} failed: {e}, retrying...")
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
                else:
                    raise
            except Exception as e:
                raise
        else:
            raise last_error or ValueError("Failed to execute validate after retries")
        
        # 记录 LLM 调用
        llm_calls = session.llm_calls or []
        llm_calls.append({
            "stage": "validate",
            "model": config.model_alias,
            "tokens": response.usage.get("total_tokens", 0) if response.usage else 0,
            "timestamp": time.time()
        })
        
        # 应用用户修改（如果有）
        result = self._apply_user_overrides(session, "validate", result)
        
        # 记录到 session_history
        self._record_history(
            session=session,
            stage="validate",
            action="execute",
            input_data={"selected_agents": selected_agents, "plan_input_schema": plan_input_schema},
            output_data=result,
            llm_call_metadata={
                "model": config.model_alias,
                "tokens": response.usage.get("total_tokens", 0) if response.usage else 0,
                "temperature": config.temperature,
            },
            created_by=created_by,
        )
        
        session.validate_result = result
        session.llm_calls = llm_calls
        session.total_tokens = (session.total_tokens or 0) + (response.usage.get("total_tokens", 0) if response.usage else 0)
        
        return result
    
    async def execute_assemble(
        self,
        session: models.PlanArchitectSession,
        tasks: List[Dict[str, Any]],
        selected_agents: List[Dict[str, Any]],
        compatibility_report: Dict[str, Any],
        created_by: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        执行 assemble 节点（计划组装）
        
        Args:
            tasks: 任务列表
            selected_agents: 已选择的 Agent 列表
            compatibility_report: Schema 兼容性报告
        
        Returns:
            assemble_result: {
                "plan_dsl": {...}
            }
        """
        config = await self.get_prompt_config("assemble")
        if not config:
            raise ValueError(f"Prompt config not found for stage: assemble")
        
        # 构建 user prompt（支持 Jinja2 风格的模板变量）
        # 根据文档，assemble 节点需要的变量：
        # - user_request: 用户原始需求
        # - tasks_json: 任务分解结果
        # - selections_json: Agent 选择结果（从 select_result 中提取）
        # - compatibility_report_json: Schema 兼容性报告
        tasks_json = json.dumps(tasks, ensure_ascii=False, indent=2)
        # selections_json 需要从 select_result 中提取 selections
        selections_from_result = session.select_result.get("selections", []) if hasattr(session, 'select_result') and session.select_result else []
        selections_json = json.dumps(selections_from_result, ensure_ascii=False, indent=2)
        # 修复：定义 selected_agents_json（完整的 selected_agents 列表的 JSON）
        selected_agents_json = json.dumps(selected_agents, ensure_ascii=False, indent=2)
        compatibility_report_json = json.dumps(compatibility_report, ensure_ascii=False, indent=2)
        user_request = session.user_request
        
        user_prompt = self._render_template(
            template=config.user_prompt_template or "",
            variables={
                "user_request": user_request,
                "tasks_json": tasks_json,
                "decomposed_tasks": tasks_json,  # 兼容旧变量名
                "selections_json": selections_json,
                "selected_agents_json": selected_agents_json,  # 完整的 selected_agents 列表
                "compatibility_report_json": compatibility_report_json,
                "compatibility_report": compatibility_report_json,  # 兼容旧变量名
                "compatibility_issues": compatibility_report_json,  # 兼容旧变量名
            }
        )
        
        # 调用 LLM
        messages = [
            {"role": "system", "content": config.system_prompt},
            {"role": "user", "content": user_prompt}
        ]
        
        # 优先使用 config 的 credential_id，其次使用 session 的
        credential_id = config.credential_id or (str(session.credential_id) if session.credential_id else None)
        
        # 重试逻辑：对 JSON 解析失败和字段缺失进行重试
        max_retries = 2
        last_error = None
        
        for attempt in range(max_retries + 1):
            try:
                response = await self.llm_client.chat(
                    model=config.model_alias,
                    messages=messages,
                    temperature=config.temperature,
                    max_tokens=config.max_tokens,
                    top_p=config.top_p,
                    timeout_ms=config.timeout_ms,
                    credential_id=credential_id,
                    response_format={"type": "json_object"}  # 强制 JSON 输出
                )
                
                # 解析 JSON 响应
                try:
                    result = json.loads(response.content)
                except json.JSONDecodeError:
                    import re
                    json_match = re.search(r'\{.*\}', response.content, re.DOTALL)
                    if json_match:
                        result = json.loads(json_match.group())
                    else:
                        raise ValueError(f"Failed to parse LLM response as JSON: {response.content}")
                
                # 基本字段验证
                if not isinstance(result, dict):
                    raise ValueError(f"LLM response is not a JSON object: {type(result)}")
                
                # 验证 assemble 输出格式
                if "plan_dsl" not in result:
                    raise ValueError("LLM response missing 'plan_dsl' field")
                
                # 成功，跳出重试循环
                break
                
            except (ValueError, json.JSONDecodeError) as e:
                last_error = e
                if attempt < max_retries:
                    logger.warning(f"[Plan Architect] Assemble attempt {attempt + 1} failed: {e}, retrying...")
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
                else:
                    raise
            except Exception as e:
                raise
        else:
            raise last_error or ValueError("Failed to execute assemble after retries")
        
        # 记录 LLM 调用
        llm_calls = session.llm_calls or []
        llm_calls.append({
            "stage": "assemble",
            "model": config.model_alias,
            "tokens": response.usage.get("total_tokens", 0) if response.usage else 0,
            "timestamp": time.time()
        })
        
        # 应用用户修改（如果有）
        result = self._apply_user_overrides(session, "assemble", result)
        
        # 记录到 session_history
        self._record_history(
            session=session,
            stage="assemble",
            action="execute",
            input_data={"tasks": tasks, "selected_agents": selected_agents, "compatibility_report": compatibility_report},
            output_data=result,
            llm_call_metadata={
                "model": config.model_alias,
                "tokens": response.usage.get("total_tokens", 0) if response.usage else 0,
                "temperature": config.temperature,
            },
            created_by=created_by,
        )
        
        session.assembled_plan = result
        session.llm_calls = llm_calls
        session.total_tokens = (session.total_tokens or 0) + (response.usage.get("total_tokens", 0) if response.usage else 0)
        
        return result
    
    def _render_template(self, template: str, variables: Dict[str, Any]) -> str:
        """
        使用 Jinja2 渲染模板（如果可用），否则回退到简单字符串替换
        
        Args:
            template: 模板字符串
            variables: 模板变量字典
            
        Returns:
            渲染后的字符串
        """
        if not template:
            return ""
        
        try:
            from jinja2 import Environment, StrictUndefined
            # 使用 StrictUndefined 确保未定义的变量会报错（更安全）
            env = Environment(undefined=StrictUndefined)
            # 自动转义 HTML（虽然这里是文本，但保持安全）
            env.autoescape = False
            template_obj = env.from_string(template)
            return template_obj.render(**variables)
        except ImportError:
            # 如果 Jinja2 不可用，回退到简单替换
            logger.warning("Jinja2 not available, falling back to simple string replacement")
        except Exception as e:
            # 如果 Jinja2 渲染失败，回退到简单替换
            logger.warning(f"Jinja2 template rendering failed, falling back to simple replacement: {e}")
        
        # 回退方案：简单字符串替换（支持多种占位符格式）
        result = template
        for key, value in variables.items():
            if value is not None:
                # 对于 dict/list 类型，使用 JSON 序列化而不是 str()，避免输出 Python repr
                if isinstance(value, (dict, list)):
                    try:
                        value_str = json.dumps(value, ensure_ascii=False, indent=2)
                    except (TypeError, ValueError):
                        # 如果 JSON 序列化失败，回退到 str()
                        value_str = str(value)
                else:
                    value_str = str(value)
                
                # 支持多种格式：
                # - {{var}}
                # - {{ var }}（带空格）
                # - {var}
                # - { var }（带空格）
                patterns = [
                    f"{{{{{key}}}}}",  # {{var}}
                    f"{{{{ {key} }}}}",  # {{ var }}
                    f"{{{key}}}",  # {var}
                    f"{{ {key} }}",  # { var }
                ]
                for pattern in patterns:
                    result = result.replace(pattern, value_str)
        return result
