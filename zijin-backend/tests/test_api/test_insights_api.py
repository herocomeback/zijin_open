"""
API tests for /api/v1/insights
"""
from __future__ import annotations

import httpx

from app.db.base import SessionLocal
from app.db import models
from uuid import uuid4


BASE_URL = "http://localhost:8000/api/v1/insights"


def _ensure_site(session) -> models.Site:
    site = session.query(models.Site).first()
    if site:
        return site
    site = models.Site(name="Insights Site", url="https://insights.local")
    session.add(site)
    session.commit()
    session.refresh(site)
    return site


def _create_plan(session) -> models.Plan:
    plan = models.Plan(
        name=f"insights_plan_{uuid4().hex[:6]}",
        version="1.0.0",
        definition="{}",
        status="active",
    )
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def test_insights_api_filters_by_severity():
    session = SessionLocal()
    site = _ensure_site(session)
    plan = _create_plan(session)

    insight_critical = models.Insight(
        site_id=site.id,
        plan_id=plan.id,
        title="critical insight",
        description="failure detected",
        severity="critical",
        status="open",
        tags=["runtime"],
    )
    insight_warning = models.Insight(
        site_id=site.id,
        plan_id=plan.id,
        title="warning insight",
        description="slow run",
        severity="warning",
        status="open",
        tags=["latency"],
    )
    session.add_all([insight_critical, insight_warning])
    session.commit()
    session.refresh(insight_critical)
    session.refresh(insight_warning)

    resp = httpx.get(BASE_URL, params={"severity": "critical", "limit": 5})
    data = resp.json()
    assert resp.status_code == 200
    assert data
    assert all(item["severity"] == "critical" for item in data)

    session.query(models.Insight).filter(models.Insight.id.in_([insight_critical.id, insight_warning.id])).delete(synchronize_session=False)
    session.delete(plan)
    session.commit()
    session.close()
