"""
模块调用器：统一负责内部函数调用与外部 Agent 请求
"""
import json
import logging
from typing import Any, Dict, Optional
from uuid import UUID

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.core.errors import AgentInvocationError

logger = logging.getLogger(__name__)


class AgentContext:
    """Agent 运行上下文"""
    def __init__(
        self,
        run_id: UUID,
        site_id: UUID,
        agent_id: str,
        db: Session = None,
    ):
        self.run_id = run_id
        self.site_id = site_id
        self.agent_id = agent_id
        self.db = db


class BaseAgent:
    """内部 Agent 基类"""
    async def run(self, context: AgentContext, inputs: Dict[str, Any]) -> Dict[str, Any]:
        raise NotImplementedError


class LLMGatewayInvoker:
    """LLM Gateway 调用封装"""
    
    def invoke_embedding(self, model: str, texts: list[str]) -> Any:
        # Mock implementation for now or real call
        # In production this calls the LLM Gateway /v1/embeddings
        # Here we just return dummy or call via httpx if service is up
        url = f"{settings.LLM_GATEWAY_URL}/v1/embeddings"
        headers = {
            "Authorization": f"Bearer {settings.LLM_GATEWAY_API_KEY}",
            "Content-Type": "application/json"
        }
        try:
            with httpx.Client() as client:
                resp = client.post(url, json={"model": model, "input": texts}, headers=headers)
                resp.raise_for_status()
                return type('EmbeddingResponse', (), {'embeddings': [d['embedding'] for d in resp.json()['data']]})()
        except Exception as e:
            logger.warning(f"LLM Gateway embedding failed: {e}, returning mock")
            # Mock return for dev environment without real LLM Gateway
            return type('EmbeddingResponse', (), {'embeddings': [[0.1] * 1536 for _ in texts]})()


class ModuleInvoker:
    """
    统一调用入口
    
    支持：
    1. 内部 Python 函数/类 (Internal Agents)
    2. 外部 HTTP 服务 (External Agents)
    """

    def __init__(self, db: Optional[Session] = None):
        self.db = db
        self._internal_agents: Dict[str, BaseAgent] = {}
        self._register_internal_agents()

    def _register_internal_agents(self):
        """注册内部 Agent"""
        # 这里可以动态扫描或者手动注册
        # 示例：注册合规检查 Agent
        if self.db:
            from app.core.compliance import ComplianceChecker  # Avoid circular import
            self._internal_agents["compliance_checker"] = ComplianceChecker(self.db)

    async def invoke(
        self,
        entry_point: str,
        payload: Dict[str, Any],
        *,
        run_id: UUID,
        site_id: UUID,
        agent_id: str,
        timeout: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        执行调用
        
        Args:
            entry_point: "internal:compliance_checker" or "http://external-service..."
            payload: 传递给 Agent 的完整数据
            timeout: 超时时间 (秒)
        """
        
        if entry_point.startswith("internal:"):
            agent_name = entry_point.split(":", 1)[1]
            agent = self._internal_agents.get(agent_name)
            if not agent:
                raise AgentInvocationError(f"Internal agent '{agent_name}' not found")
            
            context = AgentContext(run_id=run_id, site_id=site_id, agent_id=agent_id, db=self.db)
            # Extract inputs from payload if structured, or pass whole payload
            inputs = payload.get("inputs", payload) 
            
            try:
                return await agent.run(context, inputs)
            except AgentInvocationError:
                # 重新抛出 AgentInvocationError，保持原有错误信息
                raise
            except (ValueError, TypeError, KeyError) as e:
                # 输入验证错误
                logger.error(f"Internal agent input validation failed: {e}")
                raise AgentInvocationError(f"Agent input validation failed: {str(e)}")
            except Exception as e:
                # 其他未预期的错误
                logger.error(f"Internal agent execution failed: {e}", exc_info=True)
                raise AgentInvocationError(f"Agent execution failed: {str(e)}")

        else:
            # External HTTP Agent
            headers = {
                "Content-Type": "application/json",
                "User-Agent": "Zijin-Engine/1.0",
            }
            
            # E3-05: 注入共享令牌用于鉴权
            if settings.AGENT_SHARED_TOKEN:
                headers["X-Zijin-Token"] = settings.AGENT_SHARED_TOKEN

            timeout_sec = timeout or 30
            
            async with httpx.AsyncClient() as client:
                try:
                    response = await client.post(
                        entry_point,
                        json=payload,
                        headers=headers,
                        timeout=timeout_sec,
                    )
                    response.raise_for_status()
                    return response.json()
                except httpx.TimeoutException:
                    raise AgentInvocationError(f"Agent invocation timed out after {timeout_sec}s")
                except httpx.HTTPStatusError as e:
                    raise AgentInvocationError(f"Agent returned error {e.response.status_code}: {e.response.text}")
                except Exception as e:
                    raise AgentInvocationError(f"Network error invoking agent: {str(e)}")
