"""
v1 版本 API 聚合路由
"""
from fastapi import APIRouter

from .endpoints import (
    runs,
    plans,
    agents,
    auth,
    gateway_admin,
    sites,
    insights,
    scheduler,
    metrics,
    assets,
    content_templates,
    knowledge,
    approvals,
    sensitive_words,
    site_groups,
    compliance,
    prompts,
    traces,
    atomic_agents,
    atomic_ingest,
    site_plans,
    site_plan_versions,
    meta_agent,
    plan_architect,
    plan_runs,
    plan_run_events,
    plan_impact,
    plan_stats,
    architect_prompts,
    platform_engine_configs,
    code_generation,
    health,
    search,
)


router = APIRouter()

# /auth 下挂载认证相关
auth_router = APIRouter()
auth_router.include_router(auth.router, prefix="/auth", tags=["auth"])

# /admin/gateway 下挂载 Gateway 代理相关
gateway_admin_router = APIRouter()
gateway_admin_router.include_router(
    gateway_admin.router, prefix="/admin/gateway", tags=["gateway-admin"]
)

# /engine 下挂载运行相关
engine_router = APIRouter()
engine_router.include_router(runs.router, prefix="/runs", tags=["engine:runs"])
engine_router.include_router(approvals.router, prefix="/approvals", tags=["engine:approvals"])

# /agents 下挂载 Agent 相关（统一路径，前端和外部 Agent 都用这个）
agents_router = APIRouter()
agents_router.include_router(agents.router, tags=["registry:agents"])

# /registry 下挂载其他名录与治理相关（旧架构兼容）
registry_router = APIRouter()
registry_router.include_router(plans.router, prefix="/plans", tags=["registry:plans"])
registry_router.include_router(sites.router, prefix="/sites", tags=["registry:sites"])
registry_router.include_router(atomic_agents.router, prefix="/atomic-agents", tags=["registry:atomic-agents"])  # 兼容旧路径
registry_router.include_router(atomic_ingest.router, prefix="/atomic-agents", tags=["registry:atomic-agents"])  # 兼容旧路径
registry_router.include_router(site_plans.router, tags=["registry:site-plans"])  # 兼容旧路径
registry_router.include_router(site_plan_versions.router, tags=["registry:site-plans"])  # 兼容旧路径
registry_router.include_router(site_groups.router, prefix="/site-groups", tags=["registry:site-groups"])
registry_router.include_router(sensitive_words.router, prefix="/sensitive-words", tags=["registry:compliance"])
registry_router.include_router(compliance.router, prefix="/compliance", tags=["registry:compliance"])
registry_router.include_router(prompts.router, prefix="/prompts", tags=["registry:prompts"])

# 白皮书新架构路径（符合文档要求）
router.include_router(atomic_agents.router, prefix="/atomic-agents", tags=["atomic-agents"])
router.include_router(atomic_ingest.router, prefix="/atomic-agents", tags=["atomic-agents"])
router.include_router(site_plans.router, prefix="/site-plans", tags=["site-plans"])
router.include_router(site_plan_versions.router, prefix="/site-plans", tags=["site-plans"])

# /meta-agent /plan-architect 下挂载生成与编排辅助
meta_agent_router = APIRouter()
meta_agent_router.include_router(meta_agent.router, tags=["meta-agent"])

plan_architect_router = APIRouter()
plan_architect_router.include_router(plan_architect.router, tags=["plan-architect"])

# /architect-prompts 下挂载 Prompt 配置（兼容旧路径）
router.include_router(architect_prompts.router, prefix="/architect-prompts", tags=["architect-prompts"])

# /platform-engine-configs 下挂载平台引擎配置（新路径）
router.include_router(platform_engine_configs.router, tags=["platform-engine-configs"])

router.include_router(auth_router)
router.include_router(gateway_admin_router)
router.include_router(engine_router, prefix="/engine")
router.include_router(agents_router, prefix="/agents")  # 统一路径：/api/v1/agents/*
router.include_router(registry_router, prefix="/registry")
router.include_router(meta_agent_router, prefix="/meta-agent")
router.include_router(plan_architect_router, prefix="/plan-architect")
router.include_router(plan_runs.router, prefix="/plan-runs", tags=["plan-runs"])
router.include_router(plan_run_events.router, tags=["plan-run-events"])
router.include_router(plan_impact.router, tags=["plan-impact"])
router.include_router(plan_stats.router, tags=["plan-stats"])
router.include_router(insights.router, prefix="/insights", tags=["insights"])
router.include_router(scheduler.router, prefix="/scheduler", tags=["scheduler"])
router.include_router(metrics.router, prefix="/metrics", tags=["metrics"])
router.include_router(assets.router, prefix="/assets", tags=["assets"])
router.include_router(content_templates.router, prefix="/templates", tags=["templates"])
router.include_router(knowledge.router, prefix="/knowledge-bases", tags=["knowledge"])
router.include_router(traces.router, prefix="/traces", tags=["traces"])
router.include_router(code_generation.router, tags=["code-generation"])
router.include_router(health.router, tags=["health"])
router.include_router(search.router, tags=["search"])
