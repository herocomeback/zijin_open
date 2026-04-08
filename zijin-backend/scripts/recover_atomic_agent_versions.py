#!/usr/bin/env python3
"""
恢复 Atomic Agent 版本的拓扑数据

从 MetaAgentSnapshot 中读取版本信息，重新从 Git 仓库解析代码，
创建对应的 AtomicAgentVersion 记录（包含 nodes 和 edges）
"""
import sys
import os
from pathlib import Path
from typing import Dict, Any, List, Optional
from uuid import UUID

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from sqlalchemy.orm import Session
from app.db.base import SessionLocal
from app.db.models import AtomicAgent, AtomicAgentVersion, AtomicAgentNode, AtomicAgentEdge, MetaAgentSnapshot
from app.services.meta_agent_version_service import MetaAgentVersionService
from app.api.v1.endpoints.meta_agent import create_release_version
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def recover_version_from_snapshot(
    db: Session,
    agent_key: str,
    snapshot: MetaAgentSnapshot,
    version_service: MetaAgentVersionService
) -> Optional[AtomicAgentVersion]:
    """
    从快照恢复 AtomicAgentVersion
    
    Args:
        db: 数据库会话
        agent_key: Agent key
        snapshot: MetaAgentSnapshot 记录
        
    Returns:
        创建的 AtomicAgentVersion 记录，如果失败返回 None
    """
    agent = db.query(AtomicAgent).filter(AtomicAgent.key == agent_key).first()
    if not agent:
        logger.error(f"Agent {agent_key} not found")
        return None
    
    # 检查是否已存在
    existing = (
        db.query(AtomicAgentVersion)
        .filter(
            AtomicAgentVersion.agent_id == agent.id,
            AtomicAgentVersion.version == snapshot.version
        )
        .first()
    )
    if existing:
        logger.info(f"Version {snapshot.version} already exists, skipping")
        return existing
    
    if not agent.repo_url:
        logger.warning(f"Agent {agent_key} has no repo_url, cannot recover from Git")
        return None
    
    if not snapshot.git_commit_sha:
        logger.warning(f"Snapshot {snapshot.version} has no commit SHA")
        return None
    
    logger.info(f"Recovering version {snapshot.version} from commit {snapshot.git_commit_sha}")
    
    try:
        # 重新解析代码
        parsed = version_service._parse_code_at_commit(
            agent.repo_url,
            snapshot.git_commit_sha
        )
        
        topology = parsed.get("topology", {})
        topology_nodes = topology.get("nodes", [])
        topology_edges = topology.get("edges", [])
        
        logger.info(f"Parsed topology: {len(topology_nodes)} nodes, {len(topology_edges)} edges")
        
        # 创建 AtomicAgentVersion
        atomic_version = AtomicAgentVersion(
            agent_id=agent.id,
            version=snapshot.version,
            commit_hash=snapshot.git_commit_sha,
            status="published" if snapshot.snapshot_type == "release" else "draft",
            is_latest=False,  # 不自动设置为 latest
            global_input_schema=parsed.get("input_schema") or snapshot.input_schema,
            global_output_schema=parsed.get("output_schema") or snapshot.output_schema,
            topology_json=topology,
            fingerprint=None,
        )
        db.add(atomic_version)
        db.flush()
        
        # 创建 AtomicAgentNode 记录
        node_key_to_id: Dict[str, UUID] = {}
        for node_data in topology_nodes:
            node_key = node_data.get("id") or node_data.get("node_key") or str(node_data.get("key", ""))
            if not node_key:
                logger.warning(f"Skipping node without id/key: {node_data}")
                continue
            
            db_node = AtomicAgentNode(
                version_id=atomic_version.id,
                node_key=node_key,
                node_type=node_data.get("type") or node_data.get("node_type") or "unknown",
                name=node_data.get("name"),
                description=node_data.get("description"),
                position_x=node_data.get("position", {}).get("x") if isinstance(node_data.get("position"), dict) else node_data.get("position_x"),
                position_y=node_data.get("position", {}).get("y") if isinstance(node_data.get("position"), dict) else node_data.get("position_y"),
            )
            db.add(db_node)
            db.flush()
            node_key_to_id[node_key] = db_node.id
            
            # 创建节点的 IO（如果有）
            inputs = node_data.get("inputs") or node_data.get("input_schema", {}).get("properties", {})
            if isinstance(inputs, dict):
                for field_name, field_schema in inputs.items():
                    if isinstance(field_schema, dict):
                        from app.db.models import AtomicAgentNodeIO
                        db.add(
                            AtomicAgentNodeIO(
                                node_id=db_node.id,
                                field_name=field_name,
                                field_type=str(field_schema.get("type", "string")),
                                direction="INPUT",
                                is_required=field_name in (field_schema.get("required", []) or []),
                                default_value=field_schema.get("default"),
                                description=field_schema.get("description"),
                                examples=field_schema.get("examples"),
                            )
                        )
            
            outputs = node_data.get("outputs") or node_data.get("output_schema", {}).get("properties", {})
            if isinstance(outputs, dict):
                for field_name, field_schema in outputs.items():
                    if isinstance(field_schema, dict):
                        from app.db.models import AtomicAgentNodeIO
                        db.add(
                            AtomicAgentNodeIO(
                                node_id=db_node.id,
                                field_name=field_name,
                                field_type=str(field_schema.get("type", "string")),
                                direction="OUTPUT",
                                is_required=field_name in (field_schema.get("required", []) or []),
                                default_value=field_schema.get("default"),
                                description=field_schema.get("description"),
                                examples=field_schema.get("examples"),
                            )
                        )
        
        # 创建 AtomicAgentEdge 记录
        for edge_data in topology_edges:
            source_node = edge_data.get("from") or edge_data.get("source") or edge_data.get("source_node")
            target_node = edge_data.get("to") or edge_data.get("target") or edge_data.get("target_node")
            
            if not source_node or not target_node:
                logger.warning(f"Skipping edge without source/target: {edge_data}")
                continue
            
            # 如果 source_node 或 target_node 不在 node_key_to_id 中，跳过
            if source_node not in node_key_to_id or target_node not in node_key_to_id:
                logger.warning(f"Skipping edge with unknown nodes: {source_node} -> {target_node}")
                continue
            
            db.add(
                AtomicAgentEdge(
                    version_id=atomic_version.id,
                    source_node=source_node,
                    target_node=target_node,
                    condition_expr=edge_data.get("condition") or edge_data.get("condition_expr"),
                    edge_type=edge_data.get("type") or edge_data.get("edge_type") or "default",
                )
            )
        
        db.commit()
        db.refresh(atomic_version)
        
        logger.info(f"✅ Successfully recovered version {snapshot.version} with {len(node_key_to_id)} nodes and {len(topology_edges)} edges")
        return atomic_version
        
    except Exception as e:
        db.rollback()
        logger.error(f"❌ Failed to recover version {snapshot.version}: {e}", exc_info=True)
        return None


def recover_agent_versions(agent_key: str, dry_run: bool = False):
    """恢复指定 Agent 的所有缺失版本"""
    db = SessionLocal()
    version_service = MetaAgentVersionService()
    
    try:
        agent = db.query(AtomicAgent).filter(AtomicAgent.key == agent_key).first()
        if not agent:
            logger.error(f"Agent {agent_key} not found")
            return
        
        logger.info(f"Recovering versions for agent: {agent_key}")
        
        # 查找所有 release 类型的快照
        snapshots = (
            db.query(MetaAgentSnapshot)
            .filter(
                MetaAgentSnapshot.agent_id == agent.id,
                MetaAgentSnapshot.snapshot_type == "release"
            )
            .order_by(MetaAgentSnapshot.created_at.asc())
            .all()
        )
        
        logger.info(f"Found {len(snapshots)} release snapshots")
        
        for snapshot in snapshots:
            # 检查是否已存在 AtomicAgentVersion
            existing = (
                db.query(AtomicAgentVersion)
                .filter(
                    AtomicAgentVersion.agent_id == agent.id,
                    AtomicAgentVersion.version == snapshot.version
                )
                .first()
            )
            
            if existing:
                logger.info(f"⏭️  Version {snapshot.version} already exists, skipping")
                continue
            
            if dry_run:
                logger.info(f"🔍 [DRY RUN] Would recover version {snapshot.version} from commit {snapshot.git_commit_sha}")
            else:
                recover_version_from_snapshot(db, agent_key, snapshot, version_service)
        
        logger.info("✅ Recovery completed")
        
    finally:
        db.close()


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="Recover Atomic Agent versions from Git repository")
    parser.add_argument("agent_key", help="Agent key (e.g., 'scribe')")
    parser.add_argument("--dry-run", action="store_true", help="Dry run mode (don't actually create records)")
    
    args = parser.parse_args()
    
    recover_agent_versions(args.agent_key, dry_run=args.dry_run)

