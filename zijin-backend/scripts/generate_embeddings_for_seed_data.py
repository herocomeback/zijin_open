#!/usr/bin/env python3
"""
批量生成种子数据的 embedding 向量

为以下表的种子数据生成 embedding：
- atomic_agent_templates (6 条)
- standard_tools (10 条)
- adapter_nodes (10 条)
- atomic_agents (如果有数据)

使用方法：
    python scripts/generate_embeddings_for_seed_data.py
"""
import sys
import os
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from app.db.base import SessionLocal
from app.db import models
from app.services.embedding_service import (
    generate_embedding,
    batch_generate_embeddings,
    store_embedding_to_pg,
    generate_embedding_text_for_tool,
    generate_embedding_text_for_agent,
)
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def generate_template_embeddings(db):
    """为 atomic_agent_templates 生成 embedding"""
    templates = db.query(models.AtomicAgentTemplate).filter(
        models.AtomicAgentTemplate.is_builtin == True
    ).all()
    
    logger.info(f"Found {len(templates)} templates to process")
    
    texts = []
    template_ids = []
    
    for template in templates:
        # 组合模板信息生成 embedding 文本
        text_parts = [
            f"Template key: {template.key}",
            f"Name: {template.name}",
        ]
        if template.description:
            text_parts.append(f"Description: {template.description}")
        if template.category:
            text_parts.append(f"Category: {template.category}")
        # 注意：AtomicAgentTemplate 没有 embedding_text 字段
        
        text = "\n".join(text_parts)
        texts.append(text)
        template_ids.append(template.id)
    
    if not texts:
        logger.info("No templates to process")
        return 0
    
    # 批量生成 embedding
    logger.info(f"Generating embeddings for {len(texts)} templates...")
    embeddings = batch_generate_embeddings(texts)
    
    # 存储到数据库
    success_count = 0
    for template_id, embedding in zip(template_ids, embeddings):
        if store_embedding_to_pg("atomic_agent_templates", template_id, embedding, db):
            success_count += 1
    
    logger.info(f"✅ Successfully generated embeddings for {success_count}/{len(templates)} templates")
    return success_count


def generate_tool_embeddings(db):
    """为 standard_tools 生成 embedding"""
    tools = db.query(models.StandardTool).filter(
        models.StandardTool.is_active == True
    ).all()
    
    logger.info(f"Found {len(tools)} tools to process")
    
    texts = []
    tool_ids = []
    
    for tool in tools:
        # 使用现有的 embedding_text 或生成
        if tool.embedding_text:
            text = tool.embedding_text
        else:
            text = generate_embedding_text_for_tool(
                key=tool.key,
                name=tool.name,
                description=tool.description,
                category=tool.category,
                tags=tool.tags if tool.tags else None,
            )
        
        texts.append(text)
        tool_ids.append(tool.id)
    
    if not texts:
        logger.info("No tools to process")
        return 0
    
    # 批量生成 embedding
    logger.info(f"Generating embeddings for {len(texts)} tools...")
    embeddings = batch_generate_embeddings(texts)
    
    # 存储到数据库
    success_count = 0
    for tool_id, embedding in zip(tool_ids, embeddings):
        if store_embedding_to_pg("standard_tools", tool_id, embedding, db):
            success_count += 1
    
    logger.info(f"✅ Successfully generated embeddings for {success_count}/{len(tools)} tools")
    return success_count


def generate_adapter_embeddings(db):
    """为 adapter_nodes 生成 embedding"""
    adapters = db.query(models.AdapterNode).filter(
        models.AdapterNode.is_active == True
    ).all()
    
    logger.info(f"Found {len(adapters)} adapters to process")
    
    texts = []
    adapter_ids = []
    
    for adapter in adapters:
        # 组合适配器信息生成 embedding 文本
        text_parts = [
            f"Adapter key: {adapter.key}",
            f"Name: {adapter.name}",
        ]
        if adapter.description:
            text_parts.append(f"Description: {adapter.description}")
        if adapter.adapter_type:
            text_parts.append(f"Type: {adapter.adapter_type}")
        if adapter.embedding_text:
            text_parts.append(adapter.embedding_text)
        
        text = "\n".join(text_parts)
        texts.append(text)
        adapter_ids.append(adapter.id)
    
    if not texts:
        logger.info("No adapters to process")
        return 0
    
    # 批量生成 embedding
    logger.info(f"Generating embeddings for {len(texts)} adapters...")
    embeddings = batch_generate_embeddings(texts)
    
    # 存储到数据库
    success_count = 0
    for adapter_id, embedding in zip(adapter_ids, embeddings):
        if store_embedding_to_pg("adapter_nodes", adapter_id, embedding, db):
            success_count += 1
    
    logger.info(f"✅ Successfully generated embeddings for {success_count}/{len(adapters)} adapters")
    return success_count


def generate_agent_embeddings(db):
    """为 atomic_agents 生成 embedding（如果有数据）"""
    agents = db.query(models.AtomicAgent).all()
    
    logger.info(f"Found {len(agents)} agents to process")
    
    if not agents:
        logger.info("No agents to process")
        return 0
    
    texts = []
    agent_ids = []
    
    for agent in agents:
        text = generate_embedding_text_for_agent(
            key=agent.key,
            name=agent.name,
            description=agent.description,
            module=agent.module,
        )
        texts.append(text)
        agent_ids.append(agent.id)
    
    # 批量生成 embedding
    logger.info(f"Generating embeddings for {len(texts)} agents...")
    embeddings = batch_generate_embeddings(texts)
    
    # 存储到数据库
    success_count = 0
    for agent_id, embedding in zip(agent_ids, embeddings):
        if store_embedding_to_pg("atomic_agents", agent_id, embedding, db):
            success_count += 1
    
    logger.info(f"✅ Successfully generated embeddings for {success_count}/{len(agents)} agents")
    return success_count


def main():
    """主函数"""
    db = SessionLocal()
    
    try:
        logger.info("=" * 60)
        logger.info("开始生成种子数据的 embedding 向量")
        logger.info("=" * 60)
        
        total_count = 0
        
        # 1. 模板
        logger.info("\n[1/4] 处理 atomic_agent_templates...")
        count = generate_template_embeddings(db)
        total_count += count
        
        # 2. 工具
        logger.info("\n[2/4] 处理 standard_tools...")
        count = generate_tool_embeddings(db)
        total_count += count
        
        # 3. 适配器
        logger.info("\n[3/4] 处理 adapter_nodes...")
        count = generate_adapter_embeddings(db)
        total_count += count
        
        # 4. Agent（可选）
        logger.info("\n[4/4] 处理 atomic_agents...")
        count = generate_agent_embeddings(db)
        total_count += count
        
        logger.info("\n" + "=" * 60)
        logger.info(f"✅ 完成！共生成 {total_count} 条 embedding")
        logger.info("=" * 60)
        
    except Exception as e:
        logger.error(f"❌ 生成 embedding 失败: {e}", exc_info=True)
        db.rollback()
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()

