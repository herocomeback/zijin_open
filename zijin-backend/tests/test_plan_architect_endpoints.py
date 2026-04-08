"""
Plan Architect API 端点测试
测试 confirm、update-stage、plan 创建等关键功能
"""
import pytest
from unittest.mock import Mock, AsyncMock, patch, MagicMock
from uuid import UUID, uuid4
from fastapi import HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.api.v1.endpoints.plan_architect import confirm_session, update_stage
from app.db import models
from app.schemas.plan_architect import (
    PlanArchitectSessionConfirmRequest,
    PlanArchitectStageUpdateRequest,
)


class TestConfirmSession:
    """测试 confirm_session 端点"""
    
    @pytest.mark.asyncio
    async def test_confirm_accept_happy_path(self):
        """测试 accept 的 happy path"""
        # 准备测试数据
        session_id = uuid4()
        session = Mock(spec=models.PlanArchitectSession)
        session.id = session_id
        session.status = "proposed"
        session.assembled_plan = {
            "plan_dsl": {
                "name": "test_plan",
                "version": "1.0.0",
                "steps": [
                    {
                        "id": "step_1",
                        "agent": "test_agent:v1.0"
                    }
                ]
            }
        }
        session.created_plan_id = None
        session.was_accepted = None
        session.completed_at = None
        
        # Mock 数据库查询
        db = Mock(spec=Session)
        db.query.return_value.filter.return_value.first.return_value = session
        
        # Mock create_plan_from_session
        created_plan = Mock()
        created_plan.id = uuid4()
        
        # Mock 用户信息
        request = Mock()
        
        with patch('app.api.v1.endpoints.plan_architect.get_current_user_from_request', new_callable=AsyncMock) as mock_user:
            mock_user.return_value = {"email": "test@example.com"}
            
            with patch('app.api.v1.endpoints.plan_architect.create_plan_from_session') as mock_create:
                # 使用 side_effect 在返回 plan 前设置 session 字段（模拟真实行为）
                def mock_create_side_effect(*args, **kwargs):
                    # create_plan_from_session 会设置这些字段
                    session.status = "accepted"
                    session.was_accepted = True
                    session.created_plan_id = created_plan.id
                    return created_plan
                
                mock_create.side_effect = mock_create_side_effect
                
                with patch('app.api.v1.endpoints.plan_architect.datetime') as mock_datetime:
                    from datetime import datetime
                    mock_datetime.now.return_value = datetime(2025, 1, 1, 12, 0, 0)
                    
                    # 调用端点
                    payload = PlanArchitectSessionConfirmRequest(
                        action="accept",
                        plan_name="Test Plan",
                        plan_key="test_plan_key",
                        plan_version="1.0.0",
                        plan_description="Test description"
                    )
                    
                    result = await confirm_session(
                        session_id=session_id,
                        payload=payload,
                        request=request,
                        db=db
                    )
                    
                    # 验证结果
                    assert result == session
                    assert session.status == "accepted"
                    assert session.was_accepted is True
                    assert session.created_plan_id == created_plan.id
                    assert session.completed_at is not None
                    
                    # 验证 create_plan_from_session 被调用
                    mock_create.assert_called_once()
                    call_args = mock_create.call_args
                    assert call_args.kwargs['plan_name'] == "Test Plan"
                    assert call_args.kwargs['plan_key'] == "test_plan_key"
                    
                    # 验证 history 被记录
                    db.add.assert_called()
                    db.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_confirm_reject_happy_path(self):
        """测试 reject 的 happy path"""
        # 准备测试数据
        session_id = uuid4()
        session = Mock(spec=models.PlanArchitectSession)
        session.id = session_id
        session.status = "proposed"
        session.was_accepted = None
        session.rejection_reason = None
        session.completed_at = None
        
        # Mock 数据库查询
        db = Mock(spec=Session)
        db.query.return_value.filter.return_value.first.return_value = session
        
        # Mock 用户信息
        request = Mock()
        
        with patch('app.api.v1.endpoints.plan_architect.get_current_user_from_request', new_callable=AsyncMock) as mock_user:
            mock_user.return_value = {"email": "test@example.com"}
            
            with patch('app.api.v1.endpoints.plan_architect.datetime') as mock_datetime:
                from datetime import datetime
                mock_datetime.now.return_value = datetime(2025, 1, 1, 12, 0, 0)
                
                # 调用端点
                payload = PlanArchitectSessionConfirmRequest(
                    action="reject",
                    rejection_reason="Not suitable"
                )
                
                result = await confirm_session(
                    session_id=session_id,
                    payload=payload,
                    request=request,
                    db=db
                )
                
                # 验证结果
                assert result == session
                assert session.status == "rejected"
                assert session.was_accepted is False
                assert session.rejection_reason == "Not suitable"
                assert session.completed_at is not None
                
                # 验证 history 被记录
                db.add.assert_called()
                db.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_confirm_accept_plan_key_conflict_409(self):
        """测试 accept 时 plan_key 冲突返回 409"""
        # 准备测试数据
        session_id = uuid4()
        session = Mock(spec=models.PlanArchitectSession)
        session.id = session_id
        session.status = "proposed"
        session.assembled_plan = {
            "plan_dsl": {
                "name": "test_plan",
                "version": "1.0.0",
                "steps": []
            }
        }
        
        # Mock 数据库查询
        db = Mock(spec=Session)
        db.query.return_value.filter.return_value.first.return_value = session
        
        # Mock create_plan_from_session 抛出 IntegrityError
        integrity_error = IntegrityError("statement", "params", "orig")
        integrity_error.orig = Exception("duplicate key value violates unique constraint \"uq_site_plans_key\"")
        
        # Mock 用户信息
        request = Mock()
        
        with patch('app.api.v1.endpoints.plan_architect.get_current_user_from_request', new_callable=AsyncMock) as mock_user:
            mock_user.return_value = {"email": "test@example.com"}
            
            with patch('app.api.v1.endpoints.plan_architect.create_plan_from_session') as mock_create:
                mock_create.side_effect = integrity_error
                
                # 调用端点
                payload = PlanArchitectSessionConfirmRequest(
                    action="accept",
                    plan_name="Test Plan",
                    plan_key="duplicate_key",
                    plan_version="1.0.0"
                )
                
                # 验证抛出 409 异常
                with pytest.raises(HTTPException) as exc_info:
                    await confirm_session(
                        session_id=session_id,
                        payload=payload,
                        request=request,
                        db=db
                    )
                
                assert exc_info.value.status_code == 409
                assert "duplicate_key" in exc_info.value.detail
                assert "already exists" in exc_info.value.detail
                
                # 验证 rollback 被调用
                db.rollback.assert_called()


class TestUpdateStage:
    """测试 update_stage 端点"""
    
    @pytest.mark.asyncio
    async def test_update_stage_deep_merge(self):
        """测试 update-stage 的深度合并"""
        # 准备测试数据
        session_id = uuid4()
        session = Mock(spec=models.PlanArchitectSession)
        session.id = session_id
        session.status = "decomposed"
        session.decomposed_tasks = {
            "tasks": [
                {"id": "task_1", "description": "Original task 1"},
                {"id": "task_2", "description": "Original task 2"}
            ],
            "metadata": {
                "count": 2,
                "source": "llm"
            }
        }
        session.user_modifications = {}
        session.select_result = None
        session.validate_result = None
        session.assembled_plan = None
        
        # Mock 数据库查询
        db = Mock(spec=Session)
        db.query.return_value.filter.return_value.first.return_value = session
        
        # Mock 用户信息
        request = Mock()
        
        with patch('app.api.v1.endpoints.plan_architect.get_current_user_from_request', new_callable=AsyncMock) as mock_user:
            mock_user.return_value = {"email": "test@example.com"}
            
            # 调用端点 - 只更新部分字段
            payload = PlanArchitectStageUpdateRequest(
                stage="decompose",
                overrides={
                    "tasks": [
                        {"id": "task_1", "description": "Updated task 1"},
                        {"id": "task_2", "description": "Original task 2"},
                        {"id": "task_3", "description": "New task 3"}
                    ],
                    "metadata": {
                        "count": 3  # 只更新 count，保留 source
                    }
                }
            )
            
            result = await update_stage(
                session_id=session_id,
                stage="decompose",
                payload=payload,
                request=request,
                db=db
            )
            
            # 验证结果
            assert result == session
            
            # 验证深度合并：metadata 应该保留 source，只更新 count
            assert session.decomposed_tasks["metadata"]["count"] == 3
            assert session.decomposed_tasks["metadata"]["source"] == "llm"
            
            # 验证 tasks 被更新
            assert len(session.decomposed_tasks["tasks"]) == 3
            assert session.decomposed_tasks["tasks"][0]["description"] == "Updated task 1"
            assert session.decomposed_tasks["tasks"][2]["description"] == "New task 3"
            
            # 验证 user_modifications 被更新
            assert "decompose" in session.user_modifications
            assert "updated_at" in session.user_modifications["decompose"]
            assert "updated_by" in session.user_modifications["decompose"]
            
            db.commit.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_update_stage_downstream_reset(self):
        """测试修改早期阶段时下游结果被重置"""
        # 准备测试数据 - session 在 validated 状态
        session_id = uuid4()
        session = Mock(spec=models.PlanArchitectSession)
        session.id = session_id
        session.status = "validated"
        session.decomposed_tasks = {"tasks": [{"id": "task_1"}]}
        session.select_result = {"selections": [{"task_id": "task_1"}]}
        session.validate_result = {"is_compatible": True}
        session.assembled_plan = {"plan_dsl": {"name": "test"}}
        session.user_modifications = {}
        
        # Mock 数据库查询
        db = Mock(spec=Session)
        db.query.return_value.filter.return_value.first.return_value = session
        
        # Mock 用户信息
        request = Mock()
        
        with patch('app.api.v1.endpoints.plan_architect.get_current_user_from_request', new_callable=AsyncMock) as mock_user:
            mock_user.return_value = {"email": "test@example.com"}
            
            # 调用端点 - 修改 decompose 阶段
            payload = PlanArchitectStageUpdateRequest(
                stage="decompose",
                overrides={
                    "tasks": [{"id": "task_1", "description": "Updated"}]
                }
            )
            
            result = await update_stage(
                session_id=session_id,
                stage="decompose",
                payload=payload,
                request=request,
                db=db
            )
            
            # 验证结果
            assert result == session
            
            # 验证下游结果被清空
            assert session.select_result is None
            assert session.validate_result is None
            assert session.assembled_plan is None
            
            # 验证状态回退到 decomposed
            assert session.status == "decomposed"
            
            db.commit.assert_called_once()


class TestPlanCreatorAgentRef:
    """测试 plan creator 对 agent_ref 两种格式的依赖提取"""
    
    def test_extract_dependencies_string_format(self):
        """测试字符串格式的 agent 引用"""
        from app.services.plan_architect_plan_creator import extract_dependencies_from_plan_dsl
        
        plan_dsl = {
            "steps": [
                {
                    "id": "step_1",
                    "agent": "test_agent:v1.0"
                }
            ]
        }
        
        dependencies = extract_dependencies_from_plan_dsl(plan_dsl)
        
        assert len(dependencies) == 1
        assert dependencies[0].agent_key == "test_agent"
        assert dependencies[0].agent_version_tag == "v1.0"
        assert dependencies[0].step_id == "step_1"
    
    def test_extract_dependencies_object_format(self):
        """测试对象格式的 agent 引用"""
        from app.services.plan_architect_plan_creator import extract_dependencies_from_plan_dsl
        
        plan_dsl = {
            "steps": [
                {
                    "id": "step_1",
                    "agent": {
                        "key": "test_agent",
                        "version": "v1.0"
                    }
                }
            ]
        }
        
        dependencies = extract_dependencies_from_plan_dsl(plan_dsl)
        
        assert len(dependencies) == 1
        assert dependencies[0].agent_key == "test_agent"
        assert dependencies[0].agent_version_tag == "v1.0"
        assert dependencies[0].step_id == "step_1"
    
    def test_extract_dependencies_mixed_formats(self):
        """测试混合格式的 agent 引用"""
        from app.services.plan_architect_plan_creator import extract_dependencies_from_plan_dsl
        
        plan_dsl = {
            "steps": [
                {
                    "id": "step_1",
                    "agent": "test_agent_1:v1.0"  # 字符串格式
                },
                {
                    "id": "step_2",
                    "agent": {  # 对象格式
                        "key": "test_agent_2",
                        "version": "v2.0"
                    }
                }
            ]
        }
        
        dependencies = extract_dependencies_from_plan_dsl(plan_dsl)
        
        assert len(dependencies) == 2
        assert dependencies[0].agent_key == "test_agent_1"
        assert dependencies[0].agent_version_tag == "v1.0"
        assert dependencies[1].agent_key == "test_agent_2"
        assert dependencies[1].agent_version_tag == "v2.0"
    
    def test_extract_dependencies_agent_key_variant(self):
        """测试对象格式中使用 agent_key 字段名"""
        from app.services.plan_architect_plan_creator import extract_dependencies_from_plan_dsl
        
        plan_dsl = {
            "steps": [
                {
                    "id": "step_1",
                    "agent": {
                        "agent_key": "test_agent",  # 使用 agent_key 而不是 key
                        "version": "v1.0"
                    }
                }
            ]
        }
        
        dependencies = extract_dependencies_from_plan_dsl(plan_dsl)
        
        assert len(dependencies) == 1
        assert dependencies[0].agent_key == "test_agent"
        assert dependencies[0].agent_version_tag == "v1.0"
