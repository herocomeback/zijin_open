"""
平台 LLM 引擎配置 API
"""
import logging
from typing import Optional, List, Dict, Any
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from sqlalchemy import func
from pydantic import BaseModel, Field

from app.api.v1.deps import get_db_session, require_admin
from app.db import models
from app.schemas.platform_engine_config import (
    PlatformEngineConfigRead,
    PlatformEngineConfigUpdate,
    PlatformEngineConfigCreate,
    PlatformEngineConfigList,
)
from app.services.llm_client import LLMClient

logger = logging.getLogger(__name__)
llm_client = LLMClient()

router = APIRouter(prefix="/platform-engine-configs", tags=["Platform Engine Configs"])


# ========== 默认模板 ==========

DEFAULT_TEMPLATES: Dict[str, Dict[str, Any]] = {
    "meta_agent_generate": {
        "engine_type": "meta_agent",
        "stage": "generate",
        "name": "Agent 生成",
        "description": "根据用户需求，生成符合规范的 Agent 配置和代码",
        "system_prompt": """你是一个 AI Agent 代码生成专家。你的任务是分析用户需求，生成符合 Zijin 平台规范的 Agent 配置和代码。

要求：
1. 理解用户需求，识别 Agent 的核心功能
2. 选择合适的模板和工具
3. 生成符合规范的 JSON 配置
4. 提供清晰的代码结构建议

输出格式：JSON 对象，包含 template、tools、confidence 等字段。""",
        "user_prompt_template": "用户需求：{user_request}\n\n上下文：{conversation_context}\n\n偏好模板：{template_reference}",
        "model_alias": "gpt-4o-mini",
        "temperature": 0.7,
        "max_tokens": 2000,
        "top_p": 1.0,
        "timeout_ms": 30000,
        "variables": {
            "user_request": "用户需求描述",
            "conversation_context": "对话上下文（可选）",
            "template_reference": "偏好模板或工具（可选）"
        }
    },
    "plan_architect_decompose": {
        "engine_type": "plan_architect",
        "stage": "decompose",
        "name": "计划分解",
        "description": "将用户需求分解为可执行的步骤",
        "system_prompt": """你是一个计划分解专家。你的任务是将用户需求分解为可执行的步骤序列。

要求：
1. 理解用户需求的核心目标
2. 识别所需的 Agent 和工具
3. 确定步骤之间的依赖关系
4. 生成符合 Plan DSL 规范的步骤列表

输出格式：JSON 对象，包含 steps、dependencies 等字段。""",
        "user_prompt_template": "用户需求：{user_request}\n\n站点宪法：{site_constitution}",
        "model_alias": "gpt-4o-mini",
        "temperature": 0.7,
        "max_tokens": 3000,
        "top_p": 1.0,
        "timeout_ms": 30000,
        "variables": {
            "user_request": "用户需求描述",
            "site_constitution": "站点宪法配置（可选）"
        }
    },
    "plan_architect_assemble": {
        "engine_type": "plan_architect",
        "stage": "assemble",
        "name": "计划组装",
        "description": "将分解的步骤组装成完整的 Plan DSL",
        "system_prompt": """你是一个计划组装专家。你的任务是将分解的步骤组装成符合 Plan DSL 规范的完整计划。

要求：
1. 验证步骤的完整性和正确性
2. 处理步骤之间的依赖关系
3. 生成符合 Plan DSL 规范的 YAML/JSON
4. 确保计划的执行逻辑正确

输出格式：Plan DSL YAML 格式。""",
        "user_prompt_template": "分解步骤：{decomposed_tasks}\n\n兼容性检查结果：{compatibility_issues}",
        "model_alias": "gpt-4o-mini",
        "temperature": 0.5,
        "max_tokens": 4000,
        "top_p": 1.0,
        "timeout_ms": 30000,
        "variables": {
            "decomposed_tasks": "分解后的任务列表",
            "compatibility_issues": "兼容性检查结果（可选）"
        }
    },
    "pangu_planning": {
        "engine_type": "pangu",
        "stage": "planning",
        "name": "任务规划",
        "description": "智能任务规划和流程编排",
        "system_prompt": """你是一个智能规划助手。你的任务是根据用户需求，规划执行方案和流程。

要求：
1. 理解用户需求的核心目标
2. 识别所需的资源和能力
3. 规划执行步骤和流程
4. 考虑依赖关系和约束条件

输出格式：JSON 对象，包含 plan、steps、resources 等字段。""",
        "user_prompt_template": "请根据以下需求规划执行方案：{user_request}",
        "model_alias": "gpt-4o-mini",
        "temperature": 0.7,
        "max_tokens": 2000,
        "top_p": 1.0,
        "timeout_ms": 30000,
        "variables": {
            "user_request": "用户需求"
        }
    },
    "hongjun_analysis": {
        "engine_type": "hongjun",
        "stage": "analysis",
        "name": "数据分析",
        "description": "智能数据分析和模式识别",
        "system_prompt": """你是一个数据分析专家。你的任务是对数据进行深入分析，识别模式和趋势。

要求：
1. 理解数据的结构和含义
2. 识别关键指标和模式
3. 提供数据洞察和建议
4. 生成分析报告

输出格式：JSON 对象，包含 insights、patterns、recommendations 等字段。""",
        "user_prompt_template": "请分析以下数据：{data}\n\n分析目标：{analysis_goal}",
        "model_alias": "gpt-4o-mini",
        "temperature": 0.3,
        "max_tokens": 2000,
        "top_p": 1.0,
        "timeout_ms": 30000,
        "variables": {
            "data": "待分析的数据",
            "analysis_goal": "分析目标（可选）"
        }
    },
    "shangshu_format": {
        "engine_type": "shangshu",
        "stage": "format",
        "name": "格式转换",
        "description": "智能格式转换和内容生成",
        "system_prompt": """你是一个格式转换专家。你的任务是将内容转换为指定的格式。

要求：
1. 理解源格式和目标格式
2. 保持内容的语义完整性
3. 遵循目标格式的规范
4. 处理格式转换中的特殊情况

输出格式：转换后的内容。""",
        "user_prompt_template": "请将以下内容转换为 {target_format} 格式：\n\n{content}",
        "model_alias": "gpt-4o-mini",
        "temperature": 0.5,
        "max_tokens": 2000,
        "top_p": 1.0,
        "timeout_ms": 30000,
        "variables": {
            "target_format": "目标格式",
            "content": "待转换的内容"
        }
    },
    "luban_delivery": {
        "engine_type": "luban",
        "stage": "delivery",
        "name": "智能投递",
        "description": "智能路由决策和内容投递",
        "system_prompt": """你是一个智能投递助手。你的任务是根据内容和目标，做出最佳的路由决策。

要求：
1. 理解内容的特点和目标
2. 评估不同的投递选项
3. 选择最优的投递策略
4. 考虑成本和效果

输出格式：JSON 对象，包含 route、strategy、targets 等字段。""",
        "user_prompt_template": "请为以下内容选择最佳投递策略：\n\n内容：{content}\n\n目标：{targets}",
        "model_alias": "gpt-4o-mini",
        "temperature": 0.5,
        "max_tokens": 1500,
        "top_p": 1.0,
        "timeout_ms": 30000,
        "variables": {
            "content": "待投递的内容",
            "targets": "投递目标"
        }
    },
    "rag_retrieval": {
        "engine_type": "rag",
        "stage": "retrieval",
        "name": "检索增强",
        "description": "基于检索结果增强生成",
        "system_prompt": """你是一个知识检索助手。你的任务是基于检索结果回答问题。

要求：
1. 理解用户问题
2. 结合检索结果生成答案
3. 确保答案的准确性和相关性
4. 引用检索结果的来源

输出格式：包含答案和引用的 JSON 对象。""",
        "user_prompt_template": "根据以下检索结果回答问题：\n\n检索结果：{context}\n\n问题：{query}",
        "model_alias": "gpt-4o-mini",
        "temperature": 0.3,
        "max_tokens": 1500,
        "top_p": 1.0,
        "timeout_ms": 30000,
        "variables": {
            "context": "检索上下文",
            "query": "用户问题"
        }
    },
    "compliance_check": {
        "engine_type": "compliance",
        "stage": "check",
        "name": "合规检查",
        "description": "智能合规检查和风险评估",
        "system_prompt": """你是一个合规检查专家。你的任务是对内容进行合规性检查。

要求：
1. 理解合规规则和标准
2. 识别潜在的风险点
3. 提供合规建议
4. 生成合规报告

输出格式：JSON 对象，包含 is_compliant、risks、recommendations 等字段。""",
        "user_prompt_template": "请检查以下内容的合规性：\n\n{content}\n\n合规标准：{compliance_standards}",
        "model_alias": "gpt-4o-mini",
        "temperature": 0.1,
        "max_tokens": 1000,
        "top_p": 1.0,
        "timeout_ms": 30000,
        "variables": {
            "content": "待检查内容",
            "compliance_standards": "合规标准（可选）"
        }
    },
}


class DefaultTemplateResponse(BaseModel):
    """默认模板响应"""
    templates: Dict[str, Dict[str, Any]]


@router.get("/default-templates", response_model=DefaultTemplateResponse)
def get_default_templates(
    engine_type: Optional[str] = Query(None, description="过滤引擎类型"),
    _: dict = Depends(require_admin),
):
    """获取默认模板列表"""
    if engine_type:
        filtered = {
            k: v for k, v in DEFAULT_TEMPLATES.items()
            if v.get("engine_type") == engine_type
        }
        return DefaultTemplateResponse(templates=filtered)
    return DefaultTemplateResponse(templates=DEFAULT_TEMPLATES)


@router.post("/default-templates/{template_key}/create")
def create_from_template(
    template_key: str,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """从默认模板创建配置"""
    if template_key not in DEFAULT_TEMPLATES:
        raise HTTPException(status_code=404, detail=f"模板 {template_key} 不存在")
    
    template = DEFAULT_TEMPLATES[template_key]
    
    # 检查是否已存在
    key = f"{template['engine_type']}_{template['stage']}"
    existing = db.query(models.PlatformLLMEngineConfig).filter(
        models.PlatformLLMEngineConfig.key == key
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"配置 {key} 已存在")
    
    # 创建配置
    config = models.PlatformLLMEngineConfig(
        key=key,
        engine_type=template["engine_type"],
        stage=template["stage"],
        name=template["name"],
        description=template["description"],
        system_prompt=template["system_prompt"],
        user_prompt_template=template.get("user_prompt_template"),
        model_alias=template["model_alias"],
        temperature=template["temperature"],
        max_tokens=template["max_tokens"],
        top_p=template.get("top_p", 1.0),
        timeout_ms=template.get("timeout_ms", 30000),
        variables=template.get("variables"),
        is_active=False,  # 默认禁用，需要手动启用
        updated_by=admin_user.get("email") or admin_user.get("name") or "admin"
    )
    
    db.add(config)
    db.commit()
    db.refresh(config)
    
    logger.info(
        f"Created config from template: {template_key} -> {key}",
        extra={"template_key": template_key, "key": key}
    )
    
    return config


@router.get("", response_model=PlatformEngineConfigList)
def list_engine_configs(
    engine_type: Optional[str] = Query(None, description="过滤引擎类型"),
    is_active: Optional[bool] = Query(None, description="过滤启用状态"),
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_admin),
):
    """获取引擎配置列表"""
    query = db.query(models.PlatformLLMEngineConfig)

    if engine_type:
        query = query.filter(models.PlatformLLMEngineConfig.engine_type == engine_type)
    if is_active is not None:
        query = query.filter(models.PlatformLLMEngineConfig.is_active == is_active)

    configs = query.order_by(
        models.PlatformLLMEngineConfig.engine_type,
        models.PlatformLLMEngineConfig.stage
    ).all()

    return PlatformEngineConfigList(items=configs, total=len(configs))


@router.get("/{key}", response_model=PlatformEngineConfigRead)
def get_engine_config(
    key: str,
    db: Session = Depends(get_db_session),
    _: dict = Depends(require_admin),
):
    """获取单个引擎配置"""
    config = db.query(models.PlatformLLMEngineConfig).filter(
        models.PlatformLLMEngineConfig.key == key
    ).first()

    if not config:
        raise HTTPException(status_code=404, detail=f"配置 {key} 不存在")

    return config


@router.post("", response_model=PlatformEngineConfigRead, status_code=status.HTTP_201_CREATED)
def create_engine_config(
    data: PlatformEngineConfigCreate,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """创建引擎配置"""
    # 生成 key（如果未提供）
    key = data.key or f"{data.engine_type}_{data.stage}"
    
    # 检查是否已存在
    existing = db.query(models.PlatformLLMEngineConfig).filter(
        models.PlatformLLMEngineConfig.key == key
    ).first()
    if existing:
        raise HTTPException(status_code=409, detail=f"配置 {key} 已存在")
    
    # 检查 engine_type + stage 唯一性
    existing_by_type_stage = db.query(models.PlatformLLMEngineConfig).filter(
        models.PlatformLLMEngineConfig.engine_type == data.engine_type,
        models.PlatformLLMEngineConfig.stage == data.stage
    ).first()
    if existing_by_type_stage:
        raise HTTPException(
            status_code=409,
            detail=f"引擎 {data.engine_type} 的阶段 {data.stage} 已存在配置"
        )
    
    # 创建配置
    config_data = data.model_dump(exclude={'key'})
    config = models.PlatformLLMEngineConfig(
        key=key,
        **config_data,
        updated_by=admin_user.get("email") or admin_user.get("name") or "admin"
    )
    
    db.add(config)
    db.commit()
    db.refresh(config)
    
    logger.info(
        f"Created platform engine config: {key}",
        extra={"key": key, "engine_type": config.engine_type, "stage": config.stage}
    )
    
    return config


@router.patch("/{key}", response_model=PlatformEngineConfigRead)
def patch_engine_config(
    key: str,
    data: PlatformEngineConfigUpdate,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """部分更新引擎配置（PATCH）"""
    config = db.query(models.PlatformLLMEngineConfig).filter(
        models.PlatformLLMEngineConfig.key == key
    ).first()

    if not config:
        raise HTTPException(status_code=404, detail=f"配置 {key} 不存在")

    # 更新字段
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(config, field, value)

    # 更新 updated_at 和 updated_by
    config.updated_at = func.now()
    config.updated_by = admin_user.get("email") or admin_user.get("name") or "admin"

    db.commit()
    db.refresh(config)

    logger.info(
        f"Patched platform engine config: {key}",
        extra={"key": key, "engine_type": config.engine_type, "stage": config.stage}
    )

    return config


@router.put("/{key}", response_model=PlatformEngineConfigRead)
def update_engine_config(
    key: str,
    data: PlatformEngineConfigUpdate,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """更新引擎配置（PUT，全量更新）"""
    config = db.query(models.PlatformLLMEngineConfig).filter(
        models.PlatformLLMEngineConfig.key == key
    ).first()

    if not config:
        raise HTTPException(status_code=404, detail=f"配置 {key} 不存在")

    # 更新字段
    update_data = data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(config, field, value)

    # 更新 updated_at 和 updated_by
    config.updated_at = func.now()
    config.updated_by = admin_user.get("email") or admin_user.get("name") or "admin"

    db.commit()
    db.refresh(config)

    logger.info(
        f"Updated platform engine config: {key}",
        extra={"key": key, "engine_type": config.engine_type, "stage": config.stage}
    )

    return config


@router.delete("/{key}", status_code=status.HTTP_204_NO_CONTENT)
def delete_engine_config(
    key: str,
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """删除引擎配置"""
    config = db.query(models.PlatformLLMEngineConfig).filter(
        models.PlatformLLMEngineConfig.key == key
    ).first()

    if not config:
        raise HTTPException(status_code=404, detail=f"配置 {key} 不存在")

    db.delete(config)
    db.commit()

    logger.info(
        f"Deleted platform engine config: {key}",
        extra={"key": key, "engine_type": config.engine_type, "stage": config.stage}
    )


# ========== 测试功能 ==========

class TestConfigRequest(BaseModel):
    """测试配置请求"""
    test_input: Optional[Dict[str, Any]] = Field(None, description="测试输入数据（用于填充 user_prompt_template 变量）")
    dry_run: bool = Field(True, description="是否为 dry-run 模式（不写库）")


class TestConfigResponse(BaseModel):
    """测试配置响应"""
    success: bool
    response: Optional[str] = None
    error: Optional[str] = None
    usage: Optional[Dict[str, Any]] = None
    latency_ms: Optional[int] = None


@router.post("/{key}/test", response_model=TestConfigResponse)
async def test_engine_config(
    key: str,
    test_request: TestConfigRequest = TestConfigRequest(),
    db: Session = Depends(get_db_session),
    admin_user: dict = Depends(require_admin),
):
    """
    测试引擎配置
    
    调用 LLM Gateway 测试配置的 Prompt 和参数，不写入数据库（dry-run 模式）
    """
    config = db.query(models.PlatformLLMEngineConfig).filter(
        models.PlatformLLMEngineConfig.key == key
    ).first()

    if not config:
        raise HTTPException(status_code=404, detail=f"配置 {key} 不存在")

    import time
    start_time = time.time()

    try:
        # 构建消息
        messages = []
        if config.system_prompt:
            messages.append({"role": "system", "content": config.system_prompt})
        
        # 处理 user_prompt_template
        user_content = config.user_prompt_template or ""
        if test_request.test_input and config.variables:
            # 替换模板变量
            for var_name, var_value in test_request.test_input.items():
                user_content = user_content.replace(f"{{{var_name}}}", str(var_value))
        messages.append({"role": "user", "content": user_content})

        # 调用 LLM Gateway
        response = await llm_client.chat(
            model=config.model_alias,
            messages=messages,
            temperature=config.temperature,
            max_tokens=config.max_tokens,
            top_p=config.top_p,
            timeout_ms=config.timeout_ms,
            credential_id=config.credential_id,
        )

        latency_ms = int((time.time() - start_time) * 1000)

        # 更新 last_tested_at（测试成功时更新，无论是否 dry_run）
        config.last_tested_at = func.now()
        db.commit()

        return TestConfigResponse(
            success=True,
            response=response.content,
            usage=response.usage,
            latency_ms=latency_ms,
        )

    except Exception as e:
        logger.error(f"Test engine config failed: {key}, error: {e}", exc_info=True)
        latency_ms = int((time.time() - start_time) * 1000)
        return TestConfigResponse(
            success=False,
            error=str(e),
            latency_ms=latency_ms,
        )
