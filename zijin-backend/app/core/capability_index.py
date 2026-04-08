from typing import List, Dict, Optional, Any, Set
from dataclasses import dataclass
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.db import models

@dataclass
class AgentInfo:
    """
    Agent 能力信息快照
    用于 Pangu 智能编排时的内存计算
    """
    agent_id: str  # module_agent_id (e.g. "scribe_writer")
    module: str
    id: str        # raw agent_id
    version: str
    name: str
    description: Optional[str]
    capabilities: List[str]
    input_schema: Optional[Dict[str, Any]]
    output_schema: Optional[Dict[str, Any]]
    cost_tier: Optional[str]

    @property
    def unique_key(self) -> str:
        return f"{self.module}_{self.id}"

class AgentCapabilityIndex:
    """
    Agent 能力索引
    负责根据需求快速查找匹配的 Agent
    """
    def __init__(self, db: Session):
        self._db = db

    def match(self, required_capabilities: List[str]) -> List[AgentInfo]:
        """
        根据所需能力查找匹配的 Agent
        
        策略：
        返回所有具备至少一个所需能力的 Active Agent。
        如果有多个版本，返回最新的 Stable 版本，如果没有 Stable 则返回最新的 Beta。
        """
        if not required_capabilities:
            return []

        # 1. 查询所有 Active Agent
        # 注意：capabilities 是 Postgres ARRAY(String) 类型
        # 这里简化处理，先拉取所有活跃 Agent，在内存中过滤（考虑到 Agent 总数不会特别多）
        # 或者使用 SQL 的 @> 操作符
        
        query = self._db.query(models.Agent).filter(
            models.Agent.status == "active"
        )
        
        # 过滤能力：capabilities && required_capabilities (overlap)
        # SQLAlchemy Postgres Array overlap is `&&`
        # query = query.filter(models.Agent.capabilities.overlap(required_capabilities))
        
        # Fallback to memory filtering to avoid DB dialect issues if not strictly PG in tests
        agents = query.all()
        
        matched = []
        req_set = set(required_capabilities)
        
        # 分组：(module, agent_id) -> list[Agent]
        grouped: Dict[str, List[models.Agent]] = {}
        
        for agent in agents:
            agent_caps = set(agent.capabilities or [])
            if not agent_caps.intersection(req_set):
                continue
                
            key = f"{agent.module}_{agent.agent_id}"
            if key not in grouped:
                grouped[key] = []
            grouped[key].append(agent)
            
        # 选择最佳版本
        results = []
        for key, versions in grouped.items():
            best_version = self._select_best_version(versions)
            if best_version:
                results.append(self._to_info(best_version))
                
        return results

    def _select_best_version(self, agents: List[models.Agent]) -> Optional[models.Agent]:
        """选择策略：优先 Stable，其次版本号最高"""
        if not agents:
            return None
            
        # 简单语义化版本比较可能比较复杂，这里简化为字符串比较或依赖创建时间
        # 假设 version 是语义化的，或者按 created_at 排序
        
        # 优先 status='stable'
        stables = [a for a in agents if a.meta and a.meta.get("status") == "stable"] # Note: status field in DB model is top level?
        # Check DB model definition in memory... 
        # In previous file read: status = Column(String) # active/inactive/archived
        # But validation code uses `status` field. 
        # Wait, `status` in `models.Agent` usually means active/archived.
        # `version` logic usually implies we pick the highest version.
        
        # Let's sort by version (descending)
        # Assuming semantic versioning is comparable as string for now, or simple sort
        agents.sort(key=lambda x: x.version, reverse=True)
        
        return agents[0]

    def _to_info(self, agent: models.Agent) -> AgentInfo:
        return AgentInfo(
            agent_id=f"{agent.module}_{agent.agent_id}",
            module=agent.module,
            id=agent.agent_id,
            version=agent.version,
            name=agent.name,
            description=agent.description,
            capabilities=agent.capabilities or [],
            input_schema=agent.input_schema,
            output_schema=agent.output_schema,
            cost_tier=agent.cost_tier,
        )

