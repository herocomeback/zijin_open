"""
Atomic Invoker：调用 atomic_agents 域的 Agent。
当前实现直接读 atomic_agents/versions 表，尚未接入真实 HTTP/Gateway。
"""
from __future__ import annotations

import asyncio
import httpx
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.db import models
from app.config import settings


class AtomicInvokeError(Exception):
    pass


class AtomicInvoker:
    def __init__(self, db: Session):
        self.db = db
        self.default_timeout = settings.AGENT_INVOKE_TIMEOUT or 30.0
        self.default_max_attempts = settings.AGENT_INVOKE_MAX_ATTEMPTS or 3
        self.default_backoff_base = settings.AGENT_INVOKE_BACKOFF_BASE or 1.0
        self.client = httpx.AsyncClient(timeout=self.default_timeout)

    def _resolve_agent(self, agent_ref: str) -> models.AtomicAgentVersion:
        """
        agent_ref: 形如 key:version 或 key（未指定时取 is_latest=true）
        """
        if ":" in agent_ref:
            key, version = agent_ref.split(":", 1)
            agent = self.db.query(models.AtomicAgent).filter(models.AtomicAgent.key == key).first()
            if not agent:
                raise AtomicInvokeError(f"Agent {key} not found")
            ver = (
                self.db.query(models.AtomicAgentVersion)
                .filter(
                    models.AtomicAgentVersion.agent_id == agent.id,
                    models.AtomicAgentVersion.version == version,
                )
                .first()
            )
            if not ver:
                raise AtomicInvokeError(f"Agent version {agent_ref} not found")
            return ver
        else:
            agent = self.db.query(models.AtomicAgent).filter(models.AtomicAgent.key == agent_ref).first()
            if not agent:
                raise AtomicInvokeError(f"Agent {agent_ref} not found")
            ver = (
                self.db.query(models.AtomicAgentVersion)
                .filter(
                    models.AtomicAgentVersion.agent_id == agent.id,
                    models.AtomicAgentVersion.is_latest.is_(True),
                )
                .first()
            )
            if not ver:
                raise AtomicInvokeError(f"Latest version for {agent_ref} not found")
            return ver

    async def _invoke_http(
        self,
        endpoint: str,
        payload: Dict[str, Any],
        headers: Optional[Dict[str, str]] = None,
        timeout: Optional[float] = None,
    ) -> Dict[str, Any]:
        try:
            client = self.client
            if timeout:
                client = httpx.AsyncClient(timeout=timeout)
            resp = await client.post(endpoint, json=payload, headers=headers or {})
            resp.raise_for_status()
            return resp.json()
        except httpx.HTTPStatusError as exc:
            detail = exc.response.text
            raise AtomicInvokeError(f"HTTP {exc.response.status_code}: {detail}") from exc
        except Exception as exc:
            raise AtomicInvokeError(f"HTTP request failed: {exc}") from exc

    async def invoke(
        self,
        agent_ref: str,
        payload: Dict[str, Any],
        metadata: Dict[str, Any],
        *,
        endpoint: Optional[str] = None,
        timeout: Optional[float] = None,
        max_attempts: int = 1,
        backoff_base: float = 1.0,
    ) -> Dict[str, Any]:
        """
        真实调用入口（增强版）：
        1. 优先使用显式传入的 endpoint
        2. 从 version.topology_json.entry_point 获取
        3. 从 version.docker_image 推断（如果配置了 Docker 镜像）
        4. 从 agent.repo_url 推断（如果是 HTTP URL）
        5. 回退为 echo 占位（仅用于测试/开发）
        
        注意：Docker 镜像启动和 MinIO 快照拉取功能待实现（需要容器编排服务）。
        """
        import logging
        logger = logging.getLogger(__name__)
        
        version = self._resolve_agent(agent_ref)
        resolved_endpoint = endpoint
        agent = (
            self.db.query(models.AtomicAgent)
            .filter(models.AtomicAgent.id == version.agent_id)
            .first()
        )

        if not resolved_endpoint:
            # 1. 从 topology_json.entry_point 获取
            if version.topology_json and isinstance(version.topology_json, dict):
                resolved_endpoint = version.topology_json.get("entry_point")
            
            # 2. 如果配置了 docker_image，记录日志（待实现容器启动）
            if not resolved_endpoint and version.docker_image:
                logger.warning(
                    f"Agent {agent_ref} has docker_image={version.docker_image}, "
                    "but Docker container invocation is not yet implemented. "
                    "Falling back to echo mode."
                )
            
            # 3. 如果配置了 minio_snapshot_path，记录日志（待实现快照拉取）
            if not resolved_endpoint and version.minio_snapshot_path:
                logger.warning(
                    f"Agent {agent_ref} has minio_snapshot_path={version.minio_snapshot_path}, "
                    "but MinIO snapshot loading is not yet implemented. "
                    "Falling back to echo mode."
                )
            
            # 4. 从 agent.repo_url 推断（如果是 HTTP URL）
            if not resolved_endpoint and agent and agent.repo_url and agent.repo_url.startswith("http"):
                resolved_endpoint = agent.repo_url

        # HTTP 调用
        if resolved_endpoint and resolved_endpoint.startswith(("http://", "https://")):
            last_exc: Optional[Exception] = None
            attempts = max(1, max_attempts or self.default_max_attempts)
            backoff = backoff_base if backoff_base else self.default_backoff_base
            for i in range(attempts):
                try:
                    logger.debug(f"Invoking agent {agent_ref} at {resolved_endpoint} (attempt {i+1}/{attempts})")
                    result = await self._invoke_http(
                        resolved_endpoint,
                        {"payload": payload, "metadata": metadata},
                        timeout=timeout,
                    )
                    logger.info(f"Agent {agent_ref} invocation succeeded")
                    return {
                        "agent_key": agent_ref,
                        "agent_version_id": str(version.id),
                        "input": payload,
                        "metadata": metadata,
                        "output": result.get("output", result),
                        "metrics": result.get("metrics", {}),
                    }
                except Exception as exc:
                    last_exc = exc
                    logger.warning(f"Agent {agent_ref} invocation attempt {i+1} failed: {exc}")
                    if i < attempts - 1:
                        await asyncio.sleep(backoff * (2 ** i))
                        continue
                    logger.error(f"Agent {agent_ref} invocation failed after {attempts} attempts: {last_exc}")
                    raise AtomicInvokeError(f"Agent invocation failed: {last_exc}") from last_exc

        # 回退占位（仅用于测试/开发）
        logger.warning(
            f"Agent {agent_ref} has no valid endpoint configured. "
            "Using echo mode (input will be returned as output). "
            "This is a placeholder implementation for testing."
        )
        return {
            "agent_key": agent_ref,
            "agent_version_id": str(version.id),
            "input": payload,
            "metadata": metadata,
            "output": {"echo": payload},
            "metrics": {"note": "echo_mode", "cost_usd": 0.0, "tokens": 0},
        }

