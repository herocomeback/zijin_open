"""
Plan 相关路由端点（Legacy），已被 /registry/site-plans 取代。
保留校验/生成接口，其余读写建议使用新端点。
"""
from typing import Any, Optional
from uuid import UUID
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.api.v1.deps import get_db_session, require_admin
from app.schemas.plan_definition import PlanDefinition
from app.core.pangu import PanguPlanner
from app.services.llm_client import LLMClient
from app.services.plan_validator import (
    PlanValidationError,
    validate_plan_definition,
    format_plan_definition,
)


router = APIRouter()


class PlanValidationRequest(BaseModel):
    """Plan DSL 校验请求"""

    definition: str = Field(..., min_length=1, description="Plan DSL in YAML/JSON format")


class PlanValidationResponse(BaseModel):
    """Plan DSL 校验响应"""

    valid: bool
    normalized: Optional[str] = None
    plan: Optional[PlanDefinition] = None
    errors: Optional[list[str]] = None


class PlanGenerateRequest(BaseModel):
    """Plan DSL 生成请求"""

    prompt: str = Field(..., min_length=3, max_length=200)
    topic: Optional[str] = Field(default=None, max_length=120)
    tone: Optional[str] = Field(default=None, max_length=50)
    include_images: bool = False


class PlanGenerateResponse(BaseModel):
    """Plan DSL 生成响应"""

    definition: str
    summary: str
    plan: PlanDefinition


@router.post("/validate", response_model=PlanValidationResponse, tags=["registry:plans"])
def validate_plan_definition_endpoint(
    payload: PlanValidationRequest,
    _: Any = Depends(require_admin),
):
    """校验 Plan DSL，并返回标准化后的 JSON 字符串。"""
    try:
        plan_def = validate_plan_definition(payload.definition)
    except PlanValidationError as exc:
        return PlanValidationResponse(valid=False, errors=[str(exc)])

    normalized = format_plan_definition(plan_def)
    return PlanValidationResponse(valid=True, normalized=normalized, plan=plan_def)


@router.post("/generate", response_model=PlanGenerateResponse, tags=["registry:plans"])
async def generate_plan_endpoint(
    payload: PlanGenerateRequest,
    mode: str = Query("template", pattern="^(template|intelligent)$"),
    db: Session = Depends(get_db_session),
    _: Any = Depends(require_admin),
):
    """
    根据 prompt 生成 Plan DSL

    - mode=template: 使用硬编码模板（快速，无需 LLM）
    - mode=intelligent: 使用 Pangu 智能编排（调用 LLM 分析需求、检索 Agent、构建依赖图）
    """
    planner = PanguPlanner(db=db, llm_client=LLMClient())

    if mode == "intelligent":
        try:
            definition = await planner.generate_plan_intelligent(
                prompt=payload.prompt,
                # 暂不支持从 API 传入 constitution，后续可扩展
            )
        except Exception as e:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=f"Intelligent planning failed: {str(e)}"
            )
    else:
        definition = planner.generate_plan(
            prompt=payload.prompt,
            topic=payload.topic,
            tone=payload.tone,
            include_images=payload.include_images,
        )

    plan_def = validate_plan_definition(definition)
    summary = f"{plan_def.name} · {len(plan_def.steps)} steps · {mode}"
    return PlanGenerateResponse(definition=definition, summary=summary, plan=plan_def)


def _normalize_definition_or_422(definition_raw: str) -> str:
    try:
        plan_def = validate_plan_definition(definition_raw)
    except PlanValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail={"code": "PLAN_DEFINITION_INVALID", "message": str(exc)},
        ) from exc
    return format_plan_definition(plan_def)
