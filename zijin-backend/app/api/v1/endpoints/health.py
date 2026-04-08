"""
健康检查与监控端点
"""
import time
from typing import Dict
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.api.v1.deps import get_db_session
from app.config import settings
from app.db import models
from app.services.gitea_client import GiteaClient
from app.core.rag import rag_service
import redis
import httpx

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("/")
def health_check():
    """基础健康检查"""
    return {"status": "healthy"}


@router.get("/detailed")
def detailed_health_check(db: Session = Depends(get_db_session)):
    """详细健康检查"""
    checks = {
        "database": _check_database(db),
        "redis": _check_redis(),
        "llm_gateway": _check_llm_gateway(),
        "gitea": _check_gitea(),
        "chromadb": _check_chromadb()
    }
    
    overall = all(c["healthy"] for c in checks.values())
    
    return {
        "status": "healthy" if overall else "degraded",
        "checks": checks
    }


def _check_database(db: Session) -> Dict:
    """检查数据库连接"""
    try:
        start_time = time.time()
        db.execute(text("SELECT 1"))
        latency_ms = (time.time() - start_time) * 1000
        return {"healthy": True, "latency_ms": round(latency_ms, 2)}
    except Exception as e:
        return {"healthy": False, "error": str(e)}


def _check_redis() -> Dict:
    """检查 Redis 连接"""
    try:
        redis_client = redis.Redis.from_url(settings.REDIS_URL)
        start_time = time.time()
        redis_client.ping()
        latency_ms = (time.time() - start_time) * 1000
        return {"healthy": True, "latency_ms": round(latency_ms, 2)}
    except Exception as e:
        return {"healthy": False, "error": str(e)}


def _check_llm_gateway() -> Dict:
    """检查 LLM Gateway 连接"""
    try:
        base_url = settings.LLM_GATEWAY_BASE_URL
        if "/admin" in base_url:
            base_url = base_url.replace("/admin", "")
        health_url = f"{base_url.rstrip('/')}/health"
        
        start_time = time.time()
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(health_url)
            latency_ms = (time.time() - start_time) * 1000
            return {
                "healthy": resp.status_code == 200,
                "latency_ms": round(latency_ms, 2),
                "status_code": resp.status_code
            }
    except Exception as e:
        return {"healthy": False, "error": str(e)}


def _check_gitea() -> Dict:
    """检查 Gitea 连接"""
    try:
        gitea = GiteaClient()
        start_time = time.time()
        # 尝试访问 Gitea API
        import httpx
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(
                f"{gitea.base_url}/api/v1/version",
                headers=gitea._headers()
            )
            latency_ms = (time.time() - start_time) * 1000
            return {
                "healthy": resp.status_code == 200,
                "latency_ms": round(latency_ms, 2),
                "status_code": resp.status_code
            }
    except Exception as e:
        return {"healthy": False, "error": str(e)}


def _check_chromadb() -> Dict:
    """检查 ChromaDB 连接"""
    try:
        start_time = time.time()
        # 使用 ChromaDB 的 heartbeat 端点
        chroma_url = getattr(settings, "CHROMA_URL", "http://chroma:8001")
        health_url = f"{chroma_url.rstrip('/')}/api/v1/heartbeat"
        
        with httpx.Client(timeout=5.0) as client:
            resp = client.get(health_url)
            latency_ms = (time.time() - start_time) * 1000
            return {
                "healthy": resp.status_code == 200,
                "latency_ms": round(latency_ms, 2),
                "status_code": resp.status_code
            }
        return {"healthy": True, "latency_ms": round(latency_ms, 2)}
    except Exception as e:
        return {"healthy": False, "error": str(e)}


@router.get("/metrics")
def get_metrics(db: Session = Depends(get_db_session)):
    """Prometheus 格式指标"""
    metrics = []
    
    try:
        # Agent 数量
        agent_count = db.query(models.AtomicAgent).count()
        metrics.append(f"zijin_agents_total {agent_count}")
        
        # Prompt 数量
        prompt_count = db.query(models.Prompt).count()
        metrics.append(f"zijin_prompts_total {prompt_count}")
        
        # Tool 数量
        tool_count = db.query(models.StandardTool).count()
        metrics.append(f"zijin_tools_total {tool_count}")
        
        # Adapter 数量
        adapter_count = db.query(models.AdapterNode).count()
        metrics.append(f"zijin_adapters_total {adapter_count}")
    except Exception as e:
        metrics.append(f"# Error collecting metrics: {e}")
    
    return Response(
        content="\n".join(metrics),
        media_type="text/plain"
    )

