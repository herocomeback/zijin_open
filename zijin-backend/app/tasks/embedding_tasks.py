"""
Embedding 异步生成任务
"""
import logging
from typing import Optional
from uuid import UUID

from app.celery_app import celery_app
from app.services.embedding_service import (
    generate_embedding,
    store_embedding_to_pg,
    generate_embedding_text_for_agent,
    generate_embedding_text_for_tool,
    generate_embedding_text_for_agent_template,
)
from app.db.base import SessionLocal

logger = logging.getLogger(__name__)


@celery_app.task(bind=True, queue="embedding", max_retries=3)
def update_embedding_async(
    self,
    table_name: str,
    record_id: str,
    text: str,
    model: str = "text-embedding-3-small",
):
    """
    异步更新 embedding 的 Celery 任务
    
    Args:
        table_name: 表名（atomic_agents, standard_tools, adapter_nodes, atomic_agent_templates）
        record_id: 记录 ID（UUID 字符串）
        text: 要嵌入的文本
        model: embedding 模型名称
    
    Returns:
        是否成功
    """
    try:
        # 生成 embedding
        embedding = generate_embedding(text, model=model)
        
        # 存储到 PostgreSQL
        db = SessionLocal()
        try:
            success = store_embedding_to_pg(
                table_name=table_name,
                record_id=UUID(record_id),
                embedding=embedding,
                db=db,
            )
            if success:
                logger.info(f"Successfully updated embedding for {table_name}:{record_id}")
            else:
                logger.warning(f"Failed to store embedding for {table_name}:{record_id}")
            return success
        finally:
            db.close()
    except Exception as e:
        logger.error(f"Failed to update embedding for {table_name}:{record_id}: {e}")
        # 重试
        raise self.retry(exc=e, countdown=60)  # 60 秒后重试


@celery_app.task(bind=True, queue="embedding", max_retries=3)
def update_agent_embedding(
    self,
    agent_id: str,
    key: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    module: Optional[str] = None,
):
    """
    为 Agent 生成并更新 embedding
    
    Args:
        agent_id: Agent ID（UUID 字符串）
        key: Agent key
        name: Agent 名称
        description: Agent 描述
        module: Agent 模块
    """
    try:
        text = generate_embedding_text_for_agent(
            key=key,
            name=name,
            description=description,
            module=module,
        )
        return update_embedding_async.delay(
            table_name="atomic_agents",
            record_id=agent_id,
            text=text,
        )
    except Exception as e:
        logger.error(f"Failed to generate embedding text for agent {key}: {e}")
        raise self.retry(exc=e, countdown=60)


@celery_app.task(bind=True, queue="embedding", max_retries=3)
def update_tool_embedding(
    self,
    tool_id: str,
    key: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    category: Optional[str] = None,
    tags: Optional[list] = None,
):
    """
    为 Tool 生成并更新 embedding
    
    Args:
        tool_id: Tool ID（UUID 字符串）
        key: Tool key
        name: Tool 名称
        description: Tool 描述
        category: Tool 类别
        tags: Tool 标签列表
    """
    try:
        text = generate_embedding_text_for_tool(
            key=key,
            name=name,
            description=description,
            category=category,
            tags=tags,
        )
        return update_embedding_async.delay(
            table_name="standard_tools",
            record_id=tool_id,
            text=text,
        )
    except Exception as e:
        logger.error(f"Failed to generate embedding text for tool {key}: {e}")
        raise self.retry(exc=e, countdown=60)


@celery_app.task(bind=True, queue="embedding", max_retries=3)
def update_template_embedding(
    self,
    template_id: str,
    key: str,
    name: Optional[str] = None,
    description: Optional[str] = None,
    template_content: Optional[dict] = None,
    category: Optional[str] = None,
):
    """
    为 Agent Template 生成并更新 embedding
    
    Args:
        template_id: Template ID（UUID 字符串）
        key: Template key
        name: Template 名称
        description: Template 描述
        template_content: Template 内容（JSON）
        category: Template 类别
    """
    try:
        text = generate_embedding_text_for_agent_template(
            key=key,
            name=name,
            description=description,
            template_content=template_content,
            category=category,
        )
        return update_embedding_async.delay(
            table_name="atomic_agent_templates",
            record_id=template_id,
            text=text,
        )
    except Exception as e:
        logger.error(f"Failed to generate embedding text for template {key}: {e}")
        raise self.retry(exc=e, countdown=60)

