"""
Engine Retry Logic Tests (T38)
"""
import pytest
from unittest.mock import MagicMock, patch
from uuid import uuid4

from app.graph.runtime import Engine
from app.graph.state import MasterState
from app.db import models

@pytest.fixture
def mock_db_session():
    return MagicMock()

@pytest.fixture
def mock_checkpoint_store():
    with patch("app.graph.runtime.checkpoint_store") as mock:
        yield mock

@pytest.fixture
def mock_invoker():
    return MagicMock()

def test_hydrate_from_parent_rollback(mock_db_session, mock_checkpoint_store, mock_invoker):
    """T37: 验证 retry_from_node 能正确回滚状态"""
    
    # 1. 准备父 Run 的状态 (A -> B -> C)
    parent_run_id = uuid4()
    parent_state = MasterState(
        input={"query": "hello"},
        ctx={"run_id": str(parent_run_id)}
    )
    parent_state.completed_steps = ["step_A", "step_B", "step_C"]
    for step_id in ["step_A", "step_B", "step_C"]:
        parent_state.get_module_store(step_id)["output"] = f"out_{step_id.split('_')[-1]}"
    
    # Mock checkpoint load
    mock_checkpoint_store.load.return_value = parent_state.snapshot()
    
    # 2. 准备当前 Run (Retry from B)
    run_id = uuid4()
    run = models.Run(
        id=run_id,
        site_id=uuid4(),
        plan_id=uuid4(),
        parent_run_id=parent_run_id,
        retry_from_node="step_B",
        initial_input={"query": "hello"}
    )
    
    plan = models.Plan(
        id=run.plan_id,
        name="Test Plan",
        version="1.0",
        definition={"name": "Test", "version": "1.0", "steps": []} # Mock definition
    )
    
    # Mock validate_plan_definition to pass
    with patch("app.graph.runtime.validate_plan_definition") as mock_val, \
         patch("app.graph.runtime.PanguPlanner") as mock_planner:
        
        mock_val.return_value = MagicMock()
        mock_planner.return_value.compile_plan.return_value = MagicMock()
        
        # 3. 初始化 Engine
        engine = Engine(db=mock_db_session, run=run, plan=plan, invoker=mock_invoker)
        
        # 4. 断言
        # 应该加载了父状态
        assert engine.state.input == {"query": "hello"}
        
        # 应该回滚了步骤：step_B 和 step_C 应该被移除，只剩 step_A
        assert "step_A" in engine.state.completed_steps
        assert "step_B" not in engine.state.completed_steps
        assert "step_C" not in engine.state.completed_steps
        assert len(engine.state.completed_steps) == 1
        
        # Context 应该更新为新 Run ID
        assert engine.state.ctx["run_id"] == str(run_id)
        assert engine.state.ctx["parent_run_id"] == str(parent_run_id)
        
        # Checkpoint 应该被保存
        mock_checkpoint_store.save.assert_called()
