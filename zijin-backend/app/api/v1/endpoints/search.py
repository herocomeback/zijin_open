"""
统一搜索 API 端点
"""
from typing import List, Optional, Literal
from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session
from app.db import models
from app.services.embedding_service import (
    hybrid_search,
    search_agents_by_embedding,
    search_tools_by_embedding,
    search_templates_by_pgvector,
)

router = APIRouter(prefix="/search", tags=["Search"])


class SearchResult(BaseModel):
    """搜索结果"""
    id: str
    key: str
    name: Optional[str] = None
    description: Optional[str] = None
    score: float
    type: str  # agent, tool, adapter, template


class HybridSearchRequest(BaseModel):
    """混合搜索请求"""
    query: str
    types: List[Literal["agent", "tool", "adapter", "template"]] = ["agent", "tool"]
    top_k: int = Field(default=10, ge=1, le=50)
    semantic_weight: float = Field(default=0.7, ge=0.0, le=1.0)
    keyword_weight: float = Field(default=0.3, ge=0.0, le=1.0)


class HybridSearchResponse(BaseModel):
    """混合搜索响应"""
    results: List[SearchResult]
    total: int


@router.post("/hybrid", response_model=HybridSearchResponse)
def hybrid_search_endpoint(
    request: HybridSearchRequest,
    db: Session = Depends(get_db_session),
):
    """
    混合搜索（语义 + 关键字）
    
    支持搜索：Agent、Tool、Adapter、Template
    """
    all_results = []
    
    # 根据类型搜索
    type_to_table = {
        "agent": "atomic_agents",
        "tool": "standard_tools",
        "adapter": "adapter_nodes",
        "template": "atomic_agent_templates",
    }
    
    for search_type in request.types:
        table_name = type_to_table.get(search_type)
        if not table_name:
            continue
        
        try:
            results = hybrid_search(
                table_name=table_name,
                query_text=request.query,
                top_k=request.top_k,
                semantic_weight=request.semantic_weight,
                keyword_weight=request.keyword_weight,
                db=db,
            )
            
            # 获取详细信息
            for r in results:
                result_id = r.get("id") or r.get("tool_id") or r.get("agent_id", "")
                result_key = r.get("key") or r.get("tool_key") or r.get("agent_key", "")
                
                # 从数据库获取详细信息
                if search_type == "agent":
                    agent = db.query(models.AtomicAgent).filter(
                        models.AtomicAgent.id == result_id
                    ).first()
                    if agent:
                        all_results.append(SearchResult(
                            id=result_id,
                            key=result_key,
                            name=agent.name,
                            description=agent.description,
                            score=r.get("score", 0.0),
                            type=search_type,
                        ))
                elif search_type == "tool":
                    tool = db.query(models.StandardTool).filter(
                        models.StandardTool.id == result_id
                    ).first()
                    if tool:
                        all_results.append(SearchResult(
                            id=result_id,
                            key=result_key,
                            name=tool.name,
                            description=tool.description,
                            score=r.get("score", 0.0),
                            type=search_type,
                        ))
                elif search_type == "adapter":
                    adapter = db.query(models.AdapterNode).filter(
                        models.AdapterNode.id == result_id
                    ).first()
                    if adapter:
                        all_results.append(SearchResult(
                            id=result_id,
                            key=result_key,
                            name=adapter.name,
                            description=adapter.description,
                            score=r.get("score", 0.0),
                            type=search_type,
                        ))
                elif search_type == "template":
                    template = db.query(models.AtomicAgentTemplate).filter(
                        models.AtomicAgentTemplate.id == result_id
                    ).first()
                    if template:
                        all_results.append(SearchResult(
                            id=result_id,
                            key=result_key,
                            name=template.name,
                            description=template.description,
                            score=r.get("score", 0.0),
                            type=search_type,
                        ))
        except Exception as e:
            # 单个类型搜索失败不影响其他类型
            continue
    
    # 按分数排序
    all_results.sort(key=lambda x: x.score, reverse=True)
    
    return HybridSearchResponse(
        results=all_results[:request.top_k],
        total=len(all_results),
    )


@router.get("/agents")
def search_agents(
    q: str = Query(..., description="搜索查询"),
    top_k: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db_session),
):
    """搜索 Agent（向量检索）"""
    results = search_agents_by_embedding(query_text=q, top_k=top_k, use_hybrid=True, db=db)
    
    # 转换为统一格式
    agent_results = []
    for r in results:
        agent_id = r.get("agent_id", "")
        agent = db.query(models.AtomicAgent).filter(
            models.AtomicAgent.id == agent_id
        ).first()
        if agent:
            agent_results.append({
                "id": agent_id,
                "key": r.get("agent_key", ""),
                "name": agent.name,
                "description": agent.description,
                "score": r.get("score", 0.0),
            })
    
    return {"results": agent_results, "total": len(agent_results)}


@router.get("/tools")
def search_tools(
    q: str = Query(..., description="搜索查询"),
    top_k: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db_session),
):
    """搜索 Tool（混合检索）"""
    results = search_tools_by_embedding(query_text=q, top_k=top_k, use_hybrid=True, db=db)
    
    # 转换为统一格式
    tool_results = []
    for r in results:
        tool_id = r.get("tool_id", "")
        tool = db.query(models.StandardTool).filter(
            models.StandardTool.id == tool_id
        ).first()
        if tool:
            tool_results.append({
                "id": tool_id,
                "key": r.get("tool_key", ""),
                "name": tool.name,
                "description": tool.description,
                "score": r.get("score", 0.0),
            })
    
    return {"results": tool_results, "total": len(tool_results)}


@router.get("/templates")
def search_templates(
    q: str = Query(..., description="搜索查询"),
    top_k: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db_session),
):
    """搜索 Agent Template（向量检索）"""
    results = search_templates_by_pgvector(query_text=q, top_k=top_k)
    
    # 转换为统一格式
    template_results = []
    for r in results:
        template_id = r.get("id", "")
        template = db.query(models.AtomicAgentTemplate).filter(
            models.AtomicAgentTemplate.id == template_id
        ).first()
        if template:
            template_results.append({
                "id": template_id,
                "key": r.get("key", ""),
                "name": template.name,
                "description": template.description,
                "score": r.get("score", 0.0),
            })
    
    return {"results": template_results, "total": len(template_results)}

