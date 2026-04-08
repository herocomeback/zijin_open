"""
Agent 注册辅助函数：解析 graph_definition，创建节点配置和 Prompt 绑定
内置 Agent 同步服务：从 YAML 配置文件同步到数据库
"""
import logging
import yaml
from pathlib import Path
from typing import Dict, Any, List, Optional
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.db import models

logger = logging.getLogger(__name__)


def parse_graph_definition_and_create_configs(
    db: Session,
    agent: models.Agent,
    graph_definition: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    解析 graph_definition，创建节点配置和 Prompt 绑定

    支持两种格式：
    1. Mermaid 格式：`{format: "mermaid", content: "..."}` - 仅用于可视化，不解析节点配置
    2. LangGraph 格式：`{format: "langgraph", nodes: [...], edges: [...]}` - 解析节点配置

    Args:
        db: 数据库会话
        agent: Agent 模型实例
        graph_definition: graph_definition JSON 对象

    Returns:
        Dict 包含统计信息：{"node_configs_created": int}
    """
    if not graph_definition:
        return {"node_configs_created": 0}

    # 检查格式：如果是 Mermaid，不解析节点配置（仅用于可视化）
    graph_format = graph_definition.get("format", "langgraph")
    if graph_format == "mermaid":
        logger.debug(f"Agent {agent.id} graph_definition is Mermaid format, skipping node config parsing")
        return {"node_configs_created": 0}

    stats = {"node_configs_created": 0, "bindings_created": 0}
    node_configs_summary = {}

    # 解析 nodes（LangGraph 格式）
    nodes = graph_definition.get("nodes", [])
    if not nodes:
        logger.warning(f"Agent {agent.id} graph_definition has no nodes")
        return stats

    for node_def in nodes:
        node_id = node_def.get("id")
        if not node_id:
            logger.warning(f"Agent {agent.id} graph_definition node missing 'id' field")
            continue

        # 提取节点配置
        llm_route = node_def.get("llm_route") or node_def.get("llm_model")  # 兼容旧字段名
        llm_temperature = node_def.get("llm_temperature")
        llm_max_tokens = node_def.get("llm_max_tokens")
        llm_provider = node_def.get("llm_provider")
        metadata = node_def.get("metadata") or {}
        slot_name = metadata.get("slot") or node_def.get("slot")
        prompt_name = (
            node_def.get("prompt_name")
            or metadata.get("prompt_ref")
            or node_def.get("prompt_ref")
        )
        prompt_version = (
            node_def.get("prompt_version")
            or metadata.get("prompt_version")
        )

        # 创建节点配置
        node_config = models.AgentNodeConfig(
            agent_id=agent.id,
            node_id=node_id,
            llm_route=llm_route,
            llm_temperature=llm_temperature,
            llm_max_tokens=llm_max_tokens,
            llm_provider=llm_provider,
            prompt_id=None,
            prompt_version=None,
            config=node_def.get("config"),
        )
        db.add(node_config)
        stats["node_configs_created"] += 1

        # 更新摘要
        node_configs_summary[node_id] = {
            "llm_route": llm_route,
            "slot": slot_name,
        }

        # Prompt 绑定（如果节点声明了 prompt_name/prompt_version）
        if prompt_name and prompt_version:
            prompt_obj = db.query(models.Prompt).filter(
                models.Prompt.name == prompt_name,
                models.Prompt.version == prompt_version,
            ).first()
            if prompt_obj:
                binding = models.AgentPromptBinding(
                    agent_id=agent.id,
                    agent_version=agent.version,
                    node_id=node_id,
                    prompt_id=prompt_obj.id,
                    prompt_version=prompt_version,
                    binding_type="active",
                )
                db.add(binding)
                stats["bindings_created"] += 1
            else:
                logger.warning(
                    "Prompt asset not found for binding: agent=%s node=%s prompt=%s v%s",
                    agent.id,
                    node_id,
                    prompt_name,
                    prompt_version,
                )

    # 更新 Agent 的 node_configs_summary
    agent.node_configs_summary = node_configs_summary

    return stats


def update_graph_definition_and_configs(
    db: Session,
    agent: models.Agent,
    graph_definition: Optional[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    更新 graph_definition 并重新解析节点配置和 Prompt 绑定
    
    与 parse_graph_definition_and_create_configs 的区别：
    - 先删除旧的节点配置和 Prompt 绑定
    - 然后重新创建
    
    Args:
        db: 数据库会话
        agent: Agent 模型实例
        graph_definition: graph_definition JSON 对象
    
    Returns:
        Dict 包含统计信息：{"node_configs_created": int, "bindings_created": int, "node_configs_deleted": int, "bindings_deleted": int}
    """
    # 删除旧的节点配置
    deleted_configs = db.query(models.AgentNodeConfig).filter(
        models.AgentNodeConfig.agent_id == agent.id
    ).delete()
    
    # 删除旧的 Prompt 绑定
    deleted_bindings = db.query(models.AgentPromptBinding).filter(
        models.AgentPromptBinding.agent_id == agent.id
    ).delete()
    
    logger.info(
        f"Deleted {deleted_configs} node configs and {deleted_bindings} prompt bindings "
        f"for agent {agent.id} before updating graph_definition"
    )
    
    # 重新解析并创建节点配置和 Prompt 绑定
    stats = parse_graph_definition_and_create_configs(db, agent, graph_definition)
    stats["node_configs_deleted"] = deleted_configs
    stats["bindings_deleted"] = deleted_bindings
    
    return stats


def sync_internal_agents(db: Session, config_dir: Optional[Path] = None) -> Dict[str, int]:
    """
    同步内置 Agent 到数据库
    
    从 YAML 配置文件读取内置 Agent 的 Manifest，同步到数据库。
    如果 Agent 已存在（相同 module, agent_id, version），则更新；否则创建新记录。
    
    Args:
        db: 数据库会话
        config_dir: 配置文件目录，默认为 `config/agents/internal/`
    
    Returns:
        Dict 包含统计信息：{"created": int, "updated": int, "skipped": int, "errors": int}
    """
    if config_dir is None:
        # 默认配置文件目录（相对于项目根目录）
        config_dir = Path(__file__).parent.parent.parent / "config" / "agents" / "internal"
    
    if not config_dir.exists():
        logger.warning(f"Internal agents config directory not found: {config_dir}")
        return {"created": 0, "updated": 0, "skipped": 0, "errors": 0}
    
    stats = {"created": 0, "updated": 0, "skipped": 0, "errors": 0}
    
    # 遍历所有 YAML 文件
    for yaml_file in config_dir.glob("*.yaml"):
        try:
            with open(yaml_file, 'r', encoding='utf-8') as f:
                manifest = yaml.safe_load(f)
            
            if not manifest:
                logger.warning(f"Empty manifest in {yaml_file}")
                continue
            
            # 验证必需字段
            required_fields = ['module', 'agent_id', 'version', 'entry_point']
            missing_fields = [f for f in required_fields if f not in manifest]
            if missing_fields:
                logger.error(f"Manifest {yaml_file} missing required fields: {missing_fields}")
                stats["errors"] += 1
                continue
            
            # 查询现有 Agent
            existing = db.query(models.Agent).filter(
                models.Agent.module == manifest['module'],
                models.Agent.agent_id == manifest['agent_id'],
                models.Agent.version == manifest['version'],
            ).first()
            
            # 准备 Agent 数据
            agent_data = {
                'module': manifest['module'],
                'agent_id': manifest['agent_id'],
                'version': manifest['version'],
                'source': 'internal',
                'status': manifest.get('status', 'beta'),
                'name': manifest.get('name'),
                'description': manifest.get('description'),
                'capabilities': manifest.get('capabilities'),
                'dependencies': manifest.get('dependencies'),
                'entry_point': manifest['entry_point'],
                'input_schema': manifest.get('input_schema'),
                'output_schema': manifest.get('output_schema'),
                'cost_tier': manifest.get('cost_tier'),
                'llm_config': manifest.get('llm_config'),
                'prompt_templates': manifest.get('prompt_templates'),
                'graph_definition': manifest.get('graph_definition'),
                'examples': manifest.get('examples'),
                'docs_url': manifest.get('docs_url'),
                'meta': manifest.get('meta'),
                'llm_slots': manifest.get('llm_slots'),
            }
            
            if existing:
                # 更新现有记录
                needs_update = False
                for key, value in agent_data.items():
                    if key == 'source':  # source 字段不应更新
                        continue
                    if getattr(existing, key) != value:
                        setattr(existing, key, value)
                        needs_update = True
                
                if needs_update:
                    db.add(existing)
                    db.flush()  # 获取 ID 用于后续解析
                    # 如果 graph_definition 存在，解析并创建节点配置
                    if manifest.get('graph_definition'):
                        try:
                            parse_graph_definition_and_create_configs(db, existing, manifest['graph_definition'])
                        except Exception as e:
                            logger.error(f"Failed to parse graph_definition for {yaml_file}: {e}")
                    stats["updated"] += 1
                    logger.info(f"Updated internal agent: {manifest['module']}/{manifest['agent_id']}:{manifest['version']}")
                else:
                    stats["skipped"] += 1
            else:
                # 创建新记录
                new_agent = models.Agent(**agent_data)
                db.add(new_agent)
                db.flush()  # 获取 ID 用于后续解析
                
                # 如果 graph_definition 存在，解析并创建节点配置
                if manifest.get('graph_definition'):
                    try:
                        parse_graph_definition_and_create_configs(db, new_agent, manifest['graph_definition'])
                    except Exception as e:
                        logger.error(f"Failed to parse graph_definition for {yaml_file}: {e}")
                
                stats["created"] += 1
                logger.info(f"Created internal agent: {manifest['module']}/{manifest['agent_id']}:{manifest['version']}")
            
        except yaml.YAMLError as e:
            logger.error(f"Failed to parse YAML file {yaml_file}: {e}")
            stats["errors"] += 1
        except IntegrityError as e:
            logger.error(f"Database integrity error for {yaml_file}: {e}")
            db.rollback()
            stats["errors"] += 1
        except Exception as e:
            logger.exception(f"Unexpected error processing {yaml_file}: {e}")
            stats["errors"] += 1
    
    # 提交所有更改
    try:
        db.commit()
        logger.info(f"Internal agents sync completed: {stats}")
    except Exception as e:
        logger.exception(f"Failed to commit internal agents sync: {e}")
        db.rollback()
        stats["errors"] += 1
    
    return stats
