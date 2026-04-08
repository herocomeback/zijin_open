"""
适配器自动插入服务
"""
import logging
from typing import Dict, List, Optional, Any
from uuid import UUID
from sqlalchemy.orm import Session

from app.db import models
from app.services.schema_analyzer import (
    analyze_schema_difference,
    recommend_adapters_enhanced,
    AdapterRecommendation,
)

logger = logging.getLogger(__name__)


class AdapterInsertionService:
    """适配器自动插入服务"""
    
    def __init__(self, db: Session):
        self.db = db
    
    def analyze_and_insert(
        self,
        version_id: UUID,
        auto_insert: bool = False,
        min_fitness_score: float = 0.7,
    ) -> Dict[str, Any]:
        """
        分析 Agent 版本的节点连接，推荐/插入适配器
        
        Args:
            version_id: Agent 版本 ID
            auto_insert: 是否自动插入（False 则只返回推荐）
            min_fitness_score: 最小适配度阈值
        
        Returns:
            {
                "analysis": [...],  # 每条边的分析结果
                "recommendations": [...],  # 推荐的适配器
                "inserted": [...],  # 已插入的适配器（auto_insert=True 时）
            }
        """
        # 获取版本的所有边
        edges = self.db.query(models.AtomicAgentEdge).filter(
            models.AtomicAgentEdge.version_id == version_id
        ).all()
        
        # 获取所有节点
        nodes = self.db.query(models.AtomicAgentNode).filter(
            models.AtomicAgentNode.version_id == version_id
        ).all()
        node_map = {n.node_key: n for n in nodes}
        
        # 获取可用适配器
        adapters = self.db.query(models.AdapterNode).filter(
            models.AdapterNode.is_active == True
        ).all()
        
        analysis = []
        recommendations = []
        inserted = []
        
        for edge in edges:
            source_node = node_map.get(edge.source_node)
            target_node = node_map.get(edge.target_node)
            
            if not source_node or not target_node:
                continue
            
            # 获取输出/输入 schema
            source_outputs = self._get_node_outputs(source_node.id)
            target_inputs = self._get_node_inputs(target_node.id)
            
            if not source_outputs or not target_inputs:
                continue
            
            # 分析 schema 差异
            source_schema = self._ios_to_schema(source_outputs)
            target_schema = self._ios_to_schema(target_inputs)
            
            diff = analyze_schema_difference(source_schema, target_schema)
            
            edge_analysis = {
                "edge": f"{edge.source_node} -> {edge.target_node}",
                "compatibility": diff["compatibility"],
                "conversion_cost": diff["conversion_cost"],
                "missing_fields": diff["missing_fields"],
                "type_mismatches": diff["type_mismatches"],
            }
            analysis.append(edge_analysis)
            
            # 如果不兼容，推荐适配器
            if diff["compatibility"] != "compatible":
                recs = recommend_adapters_enhanced(
                    source_schema=source_schema,
                    target_schema=target_schema,
                    available_adapters=adapters,
                    strategy="balanced",
                    top_k=3,
                )
                
                for rec in recs:
                    if rec.fitness_score >= min_fitness_score:
                        recommendations.append({
                            "edge": edge_analysis["edge"],
                            "adapter_key": rec.adapter_key,
                            "adapter_name": rec.adapter_name,
                            "fitness_score": rec.fitness_score,
                            "reason": rec.recommendation_reason,
                        })
                        
                        # 自动插入
                        if auto_insert and rec.fitness_score >= min_fitness_score:
                            inserted_adapter = self._insert_adapter(
                                version_id=version_id,
                                edge=edge,
                                adapter_id=UUID(rec.adapter_id),
                                source_node=source_node,
                                target_node=target_node,
                            )
                            if inserted_adapter:
                                inserted.append(inserted_adapter)
                            break  # 只插入最佳适配器
        
        return {
            "analysis": analysis,
            "recommendations": recommendations,
            "inserted": inserted,
        }
    
    def _get_node_outputs(self, node_id: UUID) -> List[models.AtomicAgentNodeIO]:
        """获取节点的输出 IO"""
        return self.db.query(models.AtomicAgentNodeIO).filter(
            models.AtomicAgentNodeIO.node_id == node_id,
            models.AtomicAgentNodeIO.direction == "OUTPUT",
        ).all()
    
    def _get_node_inputs(self, node_id: UUID) -> List[models.AtomicAgentNodeIO]:
        """获取节点的输入 IO"""
        return self.db.query(models.AtomicAgentNodeIO).filter(
            models.AtomicAgentNodeIO.node_id == node_id,
            models.AtomicAgentNodeIO.direction == "INPUT",
        ).all()
    
    def _ios_to_schema(self, ios: List[models.AtomicAgentNodeIO]) -> Dict[str, Any]:
        """将 NodeIO 列表转换为 JSON Schema"""
        properties = {}
        required = []
        for io in ios:
            properties[io.field_name] = {
                "type": io.field_type,
                "description": io.description or "",
            }
            if io.is_required:
                required.append(io.field_name)
        
        schema = {"type": "object", "properties": properties}
        if required:
            schema["required"] = required
        return schema
    
    def _insert_adapter(
        self,
        version_id: UUID,
        edge: models.AtomicAgentEdge,
        adapter_id: UUID,
        source_node: models.AtomicAgentNode,
        target_node: models.AtomicAgentNode,
    ) -> Optional[Dict[str, Any]]:
        """
        在两个节点之间插入适配器
        
        原始: A -> B
        插入后: A -> Adapter -> B
        """
        try:
            adapter = self.db.query(models.AdapterNode).filter(
                models.AdapterNode.id == adapter_id
            ).first()
            
            if not adapter:
                return None
            
            # 创建适配器节点
            adapter_node_key = f"adapter_{adapter.key}_{source_node.node_key}_{target_node.node_key}"
            adapter_node = models.AtomicAgentNode(
                version_id=version_id,
                node_key=adapter_node_key,
                node_type="ADAPTER",
                name=f"Adapter: {adapter.name}",
                description=f"Auto-inserted adapter between {source_node.node_key} and {target_node.node_key}",
                position_x=(source_node.position_x + target_node.position_x) / 2 if source_node.position_x and target_node.position_x else 0,
                position_y=(source_node.position_y + target_node.position_y) / 2 if source_node.position_y and target_node.position_y else 0,
            )
            self.db.add(adapter_node)
            self.db.flush()
            
            # 更新边：原边指向适配器
            edge.target_node = adapter_node_key
            
            # 创建新边：适配器指向原目标
            new_edge = models.AtomicAgentEdge(
                version_id=version_id,
                source_node=adapter_node_key,
                target_node=target_node.node_key,
                edge_type="normal",
            )
            self.db.add(new_edge)
            
            self.db.commit()
            
            return {
                "adapter_key": adapter.key,
                "adapter_node_key": adapter_node_key,
                "original_edge": f"{source_node.node_key} -> {target_node.node_key}",
                "new_edges": [
                    f"{source_node.node_key} -> {adapter_node_key}",
                    f"{adapter_node_key} -> {target_node.node_key}",
                ],
            }
        except Exception as e:
            logger.error(f"Failed to insert adapter: {e}")
            self.db.rollback()
            return None

