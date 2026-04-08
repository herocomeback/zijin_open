"""
Meta-Agent 审查服务
负责代码审查的核心逻辑：代码拉取、LLM 调用、报告解析
"""
import json
import logging
import time
from typing import Dict, Any, Optional, List
from uuid import UUID

import httpx
from sqlalchemy.orm import Session

from app.db import models
from app.services.llm_client import LLMClient
from app.config import settings

logger = logging.getLogger(__name__)


class ReviewService:
    """审查服务"""

    def __init__(self):
        self.llm_client = LLMClient()

    async def fetch_code_from_gitea(
        self,
        repo_url: str,
        commit_sha: Optional[str] = None,
        ref: str = "main"
    ) -> Dict[str, str]:
        """
        从 Gitea 拉取代码文件
        
        Args:
            repo_url: 仓库 URL
            commit_sha: 指定的 commit SHA（如果提供，优先使用）
            ref: 分支/tag（默认 main）
        
        Returns:
            代码文件字典 {文件路径: 文件内容}
        """
        try:
            # 解析仓库 URL（返回 base_url, owner, repo）
            from app.services.gitea_client import parse_repo_url, GiteaClient
            base_url, owner, repo_name = parse_repo_url(repo_url)
            
            # 使用解析出的 base_url 和 owner 创建 GiteaClient
            # 因为 GiteaService 使用固定的 organization，可能不匹配实际仓库的 owner
            gitea_client = GiteaClient()
            gitea_client.base_url = base_url  # 使用解析出的 base_url
            # token 已经在 GiteaClient.__init__ 中从 settings 加载，无需额外设置
            
            # 使用 commit_sha 或 ref
            # 如果 ref 是 "latest"，尝试使用 "main" 或 "master"
            if ref == "latest":
                ref_to_use = commit_sha or "main"
            else:
                ref_to_use = commit_sha or ref
            
            logger.info(f"Fetching code from {repo_url} at ref: {ref_to_use}")
            
            # 尝试获取代码文件，如果失败则回退到其他常见分支
            code_files = {}
            refs_to_try = [ref_to_use]
            
            # 如果 ref_to_use 不是 commit_sha（长度通常为 40），尝试回退分支
            if not commit_sha and len(ref_to_use) != 40:
                # 尝试常见分支名
                fallback_refs = ["main", "master", "develop", "dev"]
                for fallback_ref in fallback_refs:
                    if fallback_ref not in refs_to_try:
                        refs_to_try.append(fallback_ref)
            
            # 获取主要代码文件
            target_files = ["main.py", "prompts.yaml", "requirements.txt"]
            
            # 递归获取所有文件
            async def fetch_files_recursive(path: str = "", current_ref: str = ref_to_use):
                """递归获取目录下的所有文件"""
                try:
                    tree_data = await gitea_client.get_tree(
                        owner=owner,
                        repo=repo_name,
                        ref=current_ref,
                        path=path
                    )
                    # Gitea API 返回的可能是单个文件或目录列表
                    items = tree_data if isinstance(tree_data, list) else [tree_data] if isinstance(tree_data, dict) else []
                    
                    for item in items:
                        if not isinstance(item, dict):
                            continue
                        
                        item_type = item.get("type", "")
                        item_name = item.get("name", "")
                        item_path = item.get("path", item_name)  # path 可能不存在，使用 name
                        
                        if item_type == "file":
                            # 只获取代码相关文件（排除二进制文件和大型文件）
                            if item_path and (
                                item_path.endswith((".py", ".yaml", ".yml", ".txt", ".md", ".json", ".toml", ".ini", ".cfg")) or
                                item_path in ["Dockerfile", "docker-compose.yml", ".gitignore", "README", "LICENSE"]
                            ):
                                # 跳过二进制文件或过大的文件
                                file_size = item.get("size", 0)
                                if file_size > 0 and file_size < 1024 * 1024:  # 小于 1MB
                                    if item_path not in code_files:
                                        try:
                                            file_data = await gitea_client.get_file(
                                                owner=owner,
                                                repo=repo_name,
                                                path=item_path,
                                                ref=current_ref
                                            )
                                            content = file_data.get('content', '')
                                            if content:
                                                code_files[item_path] = content
                                                logger.debug(f"Fetched file: {item_path} from ref {current_ref}")
                                        except Exception as e:
                                            logger.debug(f"Failed to fetch file {item_path} from ref {current_ref}: {e}")
                        elif item_type == "dir":
                            # 递归获取子目录
                            await fetch_files_recursive(item_path, current_ref)
                except httpx.HTTPStatusError as e:
                    if e.response.status_code == 404:
                        logger.debug(f"Path not found in Gitea: {path} at ref {current_ref}")
                    else:
                        logger.debug(f"Gitea API error fetching directory {path} at ref {current_ref}: {e.response.status_code} - {e.response.text}")
                    raise  # 重新抛出，让上层处理
                except Exception as e:
                    logger.debug(f"Failed to fetch directory {path} at ref {current_ref}: {e}")
                    raise  # 重新抛出，让上层处理
            
            # 尝试每个 ref，直到成功获取文件
            successful_ref = None
            last_error = None
            
            for attempt_ref in refs_to_try:
                try:
                    logger.debug(f"Attempting to fetch files from {repo_url} at ref: {attempt_ref}")
                    
                    # 先尝试获取目标文件
                    for file_path in target_files:
                        try:
                            file_data = await gitea_client.get_file(
                                owner=owner,
                                repo=repo_name,
                                path=file_path,
                                ref=attempt_ref
                            )
                            content = file_data.get('content', '')
                            if content:
                                code_files[file_path] = content
                                logger.debug(f"Fetched target file: {file_path} from ref {attempt_ref}")
                        except httpx.HTTPStatusError as e:
                            if e.response.status_code != 404:
                                logger.debug(f"Gitea API error fetching {file_path} from ref {attempt_ref}: {e.response.status_code} - {e.response.text}")
                        except Exception as e:
                            logger.debug(f"Failed to fetch {file_path} from ref {attempt_ref}: {e}")
                    
                    # 尝试递归获取所有文件
                    try:
                        await fetch_files_recursive("", attempt_ref)
                        successful_ref = attempt_ref
                        logger.info(f"Successfully fetched files from {repo_url} at ref: {attempt_ref}")
                        break  # 成功获取，退出循环
                    except httpx.HTTPStatusError as e:
                        if e.response.status_code == 404:
                            logger.debug(f"Ref {attempt_ref} not found in {repo_url}, trying next ref...")
                            last_error = f"Ref {attempt_ref} not found (404)"
                        else:
                            logger.warning(f"Gitea API error with ref {attempt_ref}: {e.response.status_code} - {e.response.text}")
                            last_error = f"Gitea API error: {e.response.status_code} - {e.response.text}"
                    except Exception as e:
                        logger.warning(f"Failed to fetch files from ref {attempt_ref}: {e}")
                        last_error = str(e)
                except Exception as e:
                    logger.warning(f"Unexpected error with ref {attempt_ref}: {e}")
                    last_error = str(e)
            
            if not code_files:
                # 所有 ref 都失败了
                error_msg = (
                    f"未能从 Gitea 获取代码文件。"
                    f"仓库: {repo_url}, "
                    f"尝试的 refs: {', '.join(refs_to_try)}, "
                    f"最后错误: {last_error or '未知错误'}。"
                    f"请检查：1) 仓库中是否有代码文件（.py, .yaml, .txt 等）"
                    f"2) ref/commit_sha 是否正确 3) Gitea 权限是否足够"
                )
                logger.warning(error_msg)
            else:
                logger.info(f"Successfully fetched {len(code_files)} files from {repo_url} at ref: {successful_ref or ref_to_use}")
            
            return code_files
        except Exception as e:
            logger.error(f"Failed to fetch code from Gitea {repo_url}: {e}", exc_info=True)
            raise

    async def perform_review_with_db(
        self,
        db: Session,
        review_type: str,  # initial_review, release_review, manual_review
        agent_id: UUID,
        user_request: str,
        code_files: Dict[str, str],
        agent_key: Optional[str] = None,
        version: Optional[str] = None,
        commit_sha: Optional[str] = None,
        credential_id: Optional[str] = None,
        decision_id: Optional[UUID] = None,
        source: Optional[str] = None,  # 显式传递 source，避免误判
    ) -> Dict[str, Any]:
        """
        执行审查
        
        Args:
            review_type: 审查类型
            agent_id: Agent ID
            user_request: 用户原始需求
            code_files: 代码文件字典
            agent_key: Agent key
            version: 版本号
            commit_sha: Commit SHA
            credential_id: LLM 凭证 ID
            decision_id: 决策 ID（可选）
        
        Returns:
            审查结果字典
        """
        start_time = time.time()
        
        logger.info(
            f"perform_review_with_db called: review_type={review_type}, agent_id={agent_id}, "
            f"credential_id={credential_id}, code_files_count={len(code_files) if code_files else 0}"
        )
        
        try:
            # 1. 获取审查 Prompt 配置
            stage_map = {
                "initial_review": "initial_review",
                "release_review": "release_review",
                "manual_review": "release_review",  # 手动审查使用发布审查的 prompt
            }
            stage = stage_map.get(review_type, "release_review")
            logger.info(f"Fetching prompt config for stage={stage}")
            
            prompt_config = await self.get_prompt_config(db, stage)
            
            if not prompt_config:
                logger.error(f"Prompt config not found for stage={stage}")
                raise ValueError(f"审查配置不存在：stage={stage}")
            
            logger.info(f"Prompt config retrieved successfully for stage={stage}")
            
            # 2. 构建 LLM 消息
            system_prompt = prompt_config.system_prompt
            user_prompt_template = prompt_config.user_prompt_template or ""
            
            # 准备代码文件内容
            main_py = code_files.get("main.py", "")
            prompts_yaml = code_files.get("prompts.yaml", "")
            requirements_txt = code_files.get("requirements.txt", "")
            
            # 准备其他文件
            additional_files = ""
            for file_path, content in code_files.items():
                if file_path not in ["main.py", "prompts.yaml", "requirements.txt"]:
                    additional_files += f"\n### {file_path}\n\n```\n{content}\n```\n"
            
            # 构建用户提示词（根据审查类型使用不同的模板变量）
            if review_type == "initial_review":
                # 初始审查需要 template_key 和 selected_tools（从 decision 获取）
                template_key = ""
                selected_tools = ""
                if decision_id:
                    decision = db.query(models.MetaAgentDecision).filter(
                        models.MetaAgentDecision.id == decision_id
                    ).first()
                    if decision:
                        template_key = decision.selected_template or ""
                        selected_tools = ", ".join(decision.selected_tools or [])
                
                user_content = user_prompt_template.format(
                    user_request=user_request,
                    agent_key=agent_key or "",
                    template_key=template_key,
                    selected_tools=selected_tools,
                    main_py=main_py,
                    prompts_yaml=prompts_yaml,
                    requirements_txt=requirements_txt,
                )
            else:
                # 发布审查和手动审查
                # 如果显式传递了 source，使用它；否则根据 commit_sha 判断（向后兼容）
                source_value = source if source else ("gitea" if commit_sha else "generated")
                user_content = user_prompt_template.format(
                    user_request=user_request,
                    agent_id=str(agent_id) if agent_id else "",
                    agent_key=agent_key or "",
                    version=version or "",
                    source=source_value,
                    commit_sha=commit_sha or "",
                    main_py=main_py,
                    prompts_yaml=prompts_yaml,
                    requirements_txt=requirements_txt,
                    additional_files=additional_files,
                )
            
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ]
            
            # 3. 调用 LLM
            model = prompt_config.model_alias
            temperature = prompt_config.temperature
            max_tokens = prompt_config.max_tokens
            timeout_ms = prompt_config.timeout_ms
            
            # 检查是否是 Ollama 模型
            use_response_format = True
            if model and ("ollama/" in model.lower() or model.lower().startswith("ollama")):
                use_response_format = False
            
            chat_kwargs = {
                "model": model,
                "messages": messages,
                "temperature": temperature,
                "max_tokens": max_tokens,
            }
            if use_response_format:
                chat_kwargs["response_format"] = {"type": "json_object"}
            if timeout_ms:
                chat_kwargs["timeout_ms"] = timeout_ms
            
            logger.info(
                f"Calling LLM for {review_type} with credential_id={credential_id}, "
                f"model={model}, messages_count={len(messages)}"
            )
            
            if not credential_id:
                logger.warning(f"credential_id is None for {review_type}, this may cause LLM call to fail")
            
            response = await self.llm_client.chat(
                credential_id=credential_id,
                **chat_kwargs
            )
            
            logger.info(f"LLM call completed for {review_type}, response length={len(response.content) if response.content else 0}")
            
            llm_response_text = response.content
            llm_tokens = response.usage.get("total_tokens", 0) if response.usage else 0
            llm_cost = self._estimate_cost(llm_tokens, model)
            
            # 4. 解析 LLM 响应
            # 尝试提取 JSON（可能被包装在代码块中）
            json_text = llm_response_text.strip()
            # 去除代码块标记 ```json 和 ```
            if json_text.startswith("```json"):
                json_text = json_text[7:]  # 移除 ```json
            elif json_text.startswith("```"):
                json_text = json_text[3:]  # 移除 ```
            if json_text.endswith("```"):
                json_text = json_text[:-3]  # 移除结尾的 ```
            json_text = json_text.strip()
            
            try:
                review_data = json.loads(json_text)
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse LLM response as JSON: {e}")
                logger.error(f"LLM response (first 500 chars): {llm_response_text[:500]}")
                logger.error(f"Extracted JSON (first 500 chars): {json_text[:500]}")
                raise ValueError(f"LLM 返回的不是有效的 JSON 格式: {str(e)}")
            
            # 5. 构建审查结果
            review_time_ms = int((time.time() - start_time) * 1000)
            
            result = {
                "summary": review_data.get("summary", {}),
                "issues": review_data.get("issues", []),
                "suggestions": review_data.get("suggestions", []),
                "release_decision": review_data.get("release_decision"),  # 仅 release_review
                "llm_metadata": {
                    "model": model,
                    "tokens_used": llm_tokens,
                    "cost_usd": llm_cost,
                    "latency_ms": review_time_ms,
                },
                "llm_prompt": user_content,
                "llm_response": llm_response_text,
            }
            
            return result
            
        except Exception as e:
            logger.error(f"Review failed: {e}", exc_info=True)
            raise

    async def get_prompt_config(self, db: Session, stage: str):
        """获取 Prompt 配置"""
        prompt_config = (
            db.query(models.PlatformLLMEngineConfig)
            .filter(
                models.PlatformLLMEngineConfig.engine_type == "meta_agent",
                models.PlatformLLMEngineConfig.stage == stage,
                models.PlatformLLMEngineConfig.is_active == True
            )
            .first()
        )
        return prompt_config

    def _estimate_cost(self, tokens: int, model: str) -> float:
        """估算成本（简化版）"""
        # 根据模型估算成本
        cost_per_1k_tokens = {
            "gpt-4": 0.03,
            "gpt-4o": 0.015,
            "gpt-4o-mini": 0.0015,
            "qwen3-coder": 0.0,  # 本地模型，成本为 0
        }
        
        for model_key, cost in cost_per_1k_tokens.items():
            if model_key in model.lower():
                return (tokens / 1000) * cost
        
        return 0.0  # 默认成本为 0

    def can_release(self, review_summary: Dict[str, Any]) -> tuple[bool, str]:
        """
        判断是否允许发布
        
        Args:
            review_summary: 审查摘要
        
        Returns:
            (是否允许, 原因)
        """
        blocking_count = review_summary.get("blocking_issues_count", 0)
        completeness_score = review_summary.get("completeness_score", 0.0)
        warning_count = review_summary.get("warning_issues_count", 0)
        
        # 规则 1: 无阻塞性问题
        if blocking_count > 0:
            return False, f"存在 {blocking_count} 个阻塞性问题，请修复后重试"
        
        # 规则 2: 完整度评分 >= 0.6
        min_score = getattr(settings, 'META_AGENT_REVIEW_MIN_SCORE', 0.6)
        if completeness_score < min_score:
            return False, f"代码完整度不足 ({completeness_score:.2f} < {min_score})，请完善后重试"
        
        # 规则 3: 警告数量 <= 5（可配置）
        max_warnings = getattr(settings, 'META_AGENT_REVIEW_MAX_WARNINGS', 5)
        if warning_count > max_warnings:
            return False, f"警告过多 ({warning_count} > {max_warnings})，请处理部分警告后重试"
        
        return True, "审查通过，允许发布"

