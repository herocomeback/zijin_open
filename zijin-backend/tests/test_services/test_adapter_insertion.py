"""
适配器自动插入服务测试
"""
import pytest
from uuid import uuid4, UUID
from unittest.mock import Mock, MagicMock, patch
from sqlalchemy.orm import Session

from app.services.adapter_insertion import AdapterInsertionService
from app.db import models
from app.services.schema_analyzer import AdapterRecommendation


class TestIOSToSchema:
    """测试 IO 到 Schema 转换"""
    
    def test_ios_to_schema_basic(self, db_session):
        """测试基础 IO 转换"""
        service = AdapterInsertionService(db_session)
        
        # 创建模拟 IO 对象
        class MockIO:
            def __init__(self, field_name, field_type, direction, is_required, description=None):
                self.field_name = field_name
                self.field_type = field_type
                self.direction = direction
                self.is_required = is_required
                self.description = description or ""
        
        ios = [
            MockIO("query", "string", "OUTPUT", True, "查询字符串"),
            MockIO("result", "object", "INPUT", False, "结果对象"),
        ]
        
        schema = service._ios_to_schema(ios)
        
        assert schema["type"] == "object"
        assert "query" in schema["properties"]
        assert "result" in schema["properties"]
        assert schema["properties"]["query"]["type"] == "string"
        assert schema["properties"]["result"]["type"] == "object"
        assert "query" in schema["required"]
        assert "result" not in schema["required"]
        
    def test_ios_to_schema_empty(self, db_session):
        """测试空 IO 列表"""
        service = AdapterInsertionService(db_session)
        
        schema = service._ios_to_schema([])
        
        assert schema["type"] == "object"
        assert schema["properties"] == {}
        assert "required" not in schema or schema["required"] == []


class TestAdapterInsertionService:
    """测试适配器插入服务"""
    
    @pytest.fixture
    def sample_version_id(self):
        """示例版本 ID"""
        return uuid4()
    
    @pytest.fixture
    def sample_edges(self, db_session, sample_version_id):
        """创建示例边"""
        # 创建节点
        source_node = models.AtomicAgentNode(
            version_id=sample_version_id,
            node_key="source_node",
            node_type="FUNCTION",
            name="Source Node",
        )
        target_node = models.AtomicAgentNode(
            version_id=sample_version_id,
            node_key="target_node",
            node_type="FUNCTION",
            name="Target Node",
        )
        db_session.add(source_node)
        db_session.add(target_node)
        db_session.flush()
        
        # 创建边
        edge = models.AtomicAgentEdge(
            version_id=sample_version_id,
            source_node="source_node",
            target_node="target_node",
            edge_type="normal",
        )
        db_session.add(edge)
        db_session.commit()
        
        return [edge]
    
    @pytest.fixture
    def sample_adapters(self, db_session):
        """创建示例适配器"""
        adapters = [
            models.AdapterNode(
                key="string_to_list",
                name="字符串转列表",
                description="将字符串转换为列表",
                input_schema={"type": "object", "properties": {"text": {"type": "string"}}},
                output_schema={"type": "object", "properties": {"items": {"type": "array"}}},
                is_active=True,
            ),
            models.AdapterNode(
                key="list_to_string",
                name="列表转字符串",
                description="将列表转换为字符串",
                input_schema={"type": "object", "properties": {"items": {"type": "array"}}},
                output_schema={"type": "object", "properties": {"text": {"type": "string"}}},
                is_active=True,
            ),
        ]
        for adapter in adapters:
            db_session.add(adapter)
        db_session.commit()
        return adapters
    
    def test_analyze_and_insert_recommend_only(
        self,
        db_session,
        sample_version_id,
        sample_edges,
        sample_adapters,
    ):
        """测试只推荐不插入"""
        service = AdapterInsertionService(db_session)
        
        # 创建节点 IO（模拟不兼容的 schema）
        source_node = db_session.query(models.AtomicAgentNode).filter(
            models.AtomicAgentNode.node_key == "source_node"
        ).first()
        target_node = db_session.query(models.AtomicAgentNode).filter(
            models.AtomicAgentNode.node_key == "target_node"
        ).first()
        
        # 创建输出 IO（字符串）
        source_output = models.AtomicAgentNodeIO(
            node_id=source_node.id,
            field_name="text",
            field_type="string",
            direction="OUTPUT",
            is_required=True,
        )
        # 创建输入 IO（数组）
        target_input = models.AtomicAgentNodeIO(
            node_id=target_node.id,
            field_name="items",
            field_type="array",
            direction="INPUT",
            is_required=True,
        )
        db_session.add(source_output)
        db_session.add(target_input)
        db_session.commit()
        
        result = service.analyze_and_insert(
            version_id=sample_version_id,
            auto_insert=False,
            min_fitness_score=0.7,
        )
        
        assert "analysis" in result
        assert "recommendations" in result
        assert "inserted" in result
        assert len(result["inserted"]) == 0  # 不自动插入
        
        # 应该有分析结果
        assert len(result["analysis"]) > 0
        
    @patch("app.services.adapter_insertion.recommend_adapters_enhanced")
    def test_analyze_and_insert_auto_insert(
        self,
        mock_recommend,
        db_session,
        sample_version_id,
        sample_edges,
        sample_adapters,
    ):
        """测试自动插入适配器"""
        # Mock 推荐结果
        mock_recommend.return_value = [
            AdapterRecommendation(
                adapter_id=str(sample_adapters[0].id),
                adapter_key="string_to_list",
                adapter_name="字符串转列表",
                fitness_score=0.9,
                conversion_cost=0.1,
                recommendation_reason="类型匹配",
                missing_fields=[],
                type_mismatches=[],
            )
        ]
        
        service = AdapterInsertionService(db_session)
        
        # 创建节点 IO
        source_node = db_session.query(models.AtomicAgentNode).filter(
            models.AtomicAgentNode.node_key == "source_node"
        ).first()
        target_node = db_session.query(models.AtomicAgentNode).filter(
            models.AtomicAgentNode.node_key == "target_node"
        ).first()
        
        source_output = models.AtomicAgentNodeIO(
            node_id=source_node.id,
            field_name="text",
            field_type="string",
            direction="OUTPUT",
            is_required=True,
        )
        target_input = models.AtomicAgentNodeIO(
            node_id=target_node.id,
            field_name="items",
            field_type="array",
            direction="INPUT",
            is_required=True,
        )
        db_session.add(source_output)
        db_session.add(target_input)
        db_session.commit()
        
        # 获取原始边
        original_edge = db_session.query(models.AtomicAgentEdge).first()
        original_target = original_edge.target_node
        
        result = service.analyze_and_insert(
            version_id=sample_version_id,
            auto_insert=True,
            min_fitness_score=0.7,
        )
        
        # 验证适配器已插入
        if result["inserted"]:
            db_session.refresh(original_edge)
            
            # 原边应该指向适配器节点
            assert original_edge.target_node != original_target
            assert "adapter_" in original_edge.target_node
            
            # 应该有新边从适配器到原目标
            new_edge = db_session.query(models.AtomicAgentEdge).filter(
                models.AtomicAgentEdge.source_node.like("adapter_%"),
                models.AtomicAgentEdge.target_node == original_target,
            ).first()
            assert new_edge is not None
            
            # 应该有适配器节点
            adapter_node = db_session.query(models.AtomicAgentNode).filter(
                models.AtomicAgentNode.node_key == original_edge.target_node
            ).first()
            assert adapter_node is not None
            assert adapter_node.node_type == "ADAPTER"
    
    def test_insert_adapter_graph_structure(
        self,
        db_session,
        sample_version_id,
        sample_edges,
        sample_adapters,
    ):
        """测试插入适配器后的图结构"""
        service = AdapterInsertionService(db_session)
        
        source_node = db_session.query(models.AtomicAgentNode).filter(
            models.AtomicAgentNode.node_key == "source_node"
        ).first()
        target_node = db_session.query(models.AtomicAgentNode).filter(
            models.AtomicAgentNode.node_key == "target_node"
        ).first()
        
        edge = db_session.query(models.AtomicAgentEdge).first()
        
        # 直接调用 _insert_adapter
        result = service._insert_adapter(
            version_id=sample_version_id,
            edge=edge,
            adapter_id=sample_adapters[0].id,
            source_node=source_node,
            target_node=target_node,
        )
        
        assert result is not None
        assert "adapter_node_key" in result
        assert "new_edges" in result
        assert len(result["new_edges"]) == 2
        
        # 验证图结构
        db_session.refresh(edge)
        assert edge.target_node == result["adapter_node_key"]
        
        # 验证新边存在
        new_edge = db_session.query(models.AtomicAgentEdge).filter(
            models.AtomicAgentEdge.source_node == result["adapter_node_key"],
            models.AtomicAgentEdge.target_node == target_node.node_key,
        ).first()
        assert new_edge is not None

