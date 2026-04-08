"""
Plan Runs API 测试（包含 metrics 字段验证）
"""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from uuid import uuid4

from app.main import app
from app.db import models


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def sample_plan_version(db_session: Session):
    """创建测试用的 SitePlan 和 SitePlanVersion"""
    plan = models.SitePlan(
        key="test_plan",
        name="Test Plan",
        status="active",
    )
    db_session.add(plan)
    db_session.commit()
    db_session.refresh(plan)
    
    version = models.SitePlanVersion(
        plan_id=plan.id,
        version="v1.0.0",
        status="active",
        is_latest=True,
        definition='{"steps": []}',
    )
    db_session.add(version)
    db_session.commit()
    db_session.refresh(version)
    return version


def test_create_plan_run(client: TestClient, db_session: Session, sample_plan_version):
    """测试创建 Plan Run"""
    payload = {
        "plan_version_id": str(sample_plan_version.id),
        "input_data": {"test": "data"},
    }
    response = client.post("/api/v1/plan-runs", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["status"] == "pending"
    assert data["plan_version_id"] == str(sample_plan_version.id)


def test_get_plan_run_with_metrics(client: TestClient, db_session: Session, sample_plan_version):
    """测试获取 Plan Run 时包含 metrics 字段"""
    # 创建一个带 metrics 的 run
    run = models.PlanRun(
        plan_version_id=sample_plan_version.id,
        thread_id=str(uuid4()),
        status="completed",
        metrics={
            "total_cost_usd": 0.1234,
            "total_tokens": 1000,
            "duration_ms": 5000,
        },
        total_cost_usd=0.1234,
        total_tokens=1000,
        duration_ms=5000,
    )
    db_session.add(run)
    db_session.commit()
    db_session.refresh(run)
    
    response = client.get(f"/api/v1/plan-runs/{run.id}")
    assert response.status_code == 200
    data = response.json()
    
    # 验证 metrics 字段存在
    assert "metrics" in data
    assert data["metrics"] is not None
    assert data["metrics"]["total_cost_usd"] == 0.1234
    assert data["metrics"]["total_tokens"] == 1000
    assert data["metrics"]["duration_ms"] == 5000
    
    # 验证其他字段也存在
    assert "total_cost_usd" in data
    assert "total_tokens" in data
    assert "duration_ms" in data


def test_list_plan_runs_includes_metrics(client: TestClient, db_session: Session, sample_plan_version):
    """测试列表 Plan Runs 时包含 metrics 字段"""
    # 创建多个带 metrics 的 run
    for i in range(3):
        run = models.PlanRun(
            plan_version_id=sample_plan_version.id,
            thread_id=str(uuid4()),
            status="completed",
            metrics={
                "total_cost_usd": 0.1 * (i + 1),
                "total_tokens": 100 * (i + 1),
            },
            total_cost_usd=0.1 * (i + 1),
            total_tokens=100 * (i + 1),
        )
        db_session.add(run)
    db_session.commit()
    
    response = client.get("/api/v1/plan-runs")
    assert response.status_code == 200
    data = response.json()
    
    # 验证所有返回的 run 都包含 metrics 字段
    assert len(data) >= 3
    for run in data:
        assert "metrics" in run
        # metrics 可能为 null（对于没有 metrics 的 run），但字段必须存在

