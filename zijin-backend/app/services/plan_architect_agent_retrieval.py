"""
Plan Architect Agent 检索服务
根据任务的 required_capabilities 检索候选 Agent（非 LLM）
"""
import logging
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session
from sqlalchemy import and_, or_

from app.db import models

logger = logging.getLogger(__name__)


class PlanArchitectAgentRetrieval:
    """
    Agent 检索服务
    根据任务的 required_capabilities 检索候选 Agent
    支持向量检索和 SQL 降级
    """
    
    def __init__(self, db: Session):
        self.db = db
    
    def retrieve_candidates(
        self,
        required_capabilities: List[str],
        task_description: Optional[str] = None,
        limit: int = 5
    ) -> List[Dict[str, Any]]:
        """
        检索候选 Agent
        
        Args:
            required_capabilities: 所需能力列表（如 ["write", "translate"]）
            task_description: 任务描述（可选，用于未来向量检索）
            limit: 返回候选数量（默认 5）
        
        Returns:
            候选 Agent 列表，每个包含：
            {
                "agent_key": "scribe_writer",
                "name": "Writer",
                "description": "...",
                "capabilities": [...],
                "input_schema": {...},
                "output_schema": {...},
                "version": "v1.0.0",
                "status": "stable",
                "match_score": 0.8  # 匹配分数
            }
        """
        if not required_capabilities:
            return []
        
        # TODO: 未来支持向量检索（基于 task_description + capabilities 的语义搜索）
        # 当前版本：使用 SQL 降级策略（基于 capabilities 匹配）
        
        candidates = self._retrieve_by_capabilities(required_capabilities, limit)
        
        return candidates
    
    def _retrieve_by_capabilities(
        self,
        required_capabilities: List[str],
        limit: int
    ) -> List[Dict[str, Any]]:
        """
        基于 capabilities 的 SQL 检索（降级策略）
        """
        # 查询 atomic_agents 和对应的最新版本
        # 注意：这里使用 atomic_agent_versions 表获取版本信息
        
        # 1. 查询所有活跃的 atomic_agent_versions
        # 2. 通过 capabilities 字段匹配（JSONB 查询）
        # 3. 按匹配度排序
        
        # 简化版本：先获取所有 stable 版本，然后在内存中过滤和排序
        # 通过 join 获取 agent 信息
        query = (
            self.db.query(models.AtomicAgentVersion, models.AtomicAgent)
            .join(models.AtomicAgent, models.AtomicAgentVersion.agent_id == models.AtomicAgent.id)
            .filter(
                models.AtomicAgentVersion.status.in_(["stable", "beta"]),  # 只选择稳定版本
                models.AtomicAgentVersion.is_latest == True  # 只选择最新版本
            )
        )
        
        results = query.all()
        
        # 计算匹配分数
        scored = []
        req_caps_set = set(required_capabilities)
        
        for version, agent in results:
            # 从 agent 的 capabilities 获取（atomic_agent_versions 没有 capabilities 字段）
            capabilities = agent.capabilities if agent and agent.capabilities else []
            caps_set = set(capabilities) if isinstance(capabilities, list) else set()
            
            # 计算匹配分数：交集大小 / 所需能力总数
            intersection = caps_set.intersection(req_caps_set)
            if not intersection:
                continue
            
            match_score = len(intersection) / len(req_caps_set) if req_caps_set else 0
            
            scored.append({
                "agent_key": agent.key,
                "name": agent.name or agent.key,
                "description": agent.description or "",
                "capabilities": list(capabilities) if capabilities else [],
                "input_schema": version.global_input_schema or {},
                "output_schema": version.global_output_schema or {},
                "version": version.version,
                "status": version.status,
                "match_score": match_score,
                "agent_id": str(agent.id),
                "version_id": str(version.id),
            })
        
        # 按匹配分数降序排序，返回前 limit 个
        scored.sort(key=lambda x: x["match_score"], reverse=True)
        
        return scored[:limit]
    
    def retrieve_for_tasks(
        self,
        tasks: List[Dict[str, Any]],
        candidates_per_task: int = 5
    ) -> Dict[str, List[Dict[str, Any]]]:
        """
        为多个任务批量检索候选 Agent
        
        Args:
            tasks: 任务列表，每个任务包含 id 和 required_capabilities
            candidates_per_task: 每个任务的候选数量
        
        Returns:
            {
                "task_1": [候选 Agent 列表],
                "task_2": [候选 Agent 列表],
                ...
            }
        """
        result = {}
        
        for task in tasks:
            task_id = task.get("id")
            required_capabilities = task.get("required_capabilities", [])
            task_description = task.get("description", "")
            
            if not task_id:
                continue
            
            candidates = self.retrieve_candidates(
                required_capabilities=required_capabilities,
                task_description=task_description,
                limit=candidates_per_task
            )
            
            result[task_id] = candidates
        
        return result
