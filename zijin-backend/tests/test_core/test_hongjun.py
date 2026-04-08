"""
Tests for HongjunLearner analysis and aggregation logic.
"""
from __future__ import annotations

from datetime import datetime, timedelta
from uuid import uuid4

import pytest

from app.core.hongjun import HongjunLearner
from app.db.base import SessionLocal
from app.db import models


def _create_site(session) -> models.Site:
    site = models.Site(name=f"Hongjun Site {uuid4().hex[:4]}", url=f"https://hongjun-{uuid4().hex[:4]}.local")
    session.add(site)
    session.commit()
    session.refresh(site)
    return site


def _create_plan(session) -> models.Plan:
    plan = models.Plan(
        name=f"hongjun_plan_{uuid4().hex[:6]}",
        version="1.0.0",
        definition="{}",
        status="active",
    )
    session.add(plan)
    session.commit()
    session.refresh(plan)
    return plan


def _cleanup(session, *models_to_delete) -> None:
    for obj in models_to_delete:
        session.delete(obj)
    session.commit()


def test_analyze_run_generates_failure_insight():
    session = SessionLocal()
    site = _create_site(session)
    plan = _create_plan(session)

    run = models.Run(
        site_id=site.id,
        plan_id=plan.id,
        status="failed",
        metrics={"total_cost_usd": 15.0},
        error={"message": "boom"},
    )
    session.add(run)
    session.commit()
    session.refresh(run)

    learner = HongjunLearner(session)
    learner.analyze_run(run.id)
    session.commit()

    insights = session.query(models.Insight).filter(models.Insight.run_id == run.id).all()
    assert insights, "analyze_run should create at least one insight"
    assert any(item.severity == "critical" for item in insights)

    session.query(models.Insight).filter(models.Insight.run_id == run.id).delete()
    session.delete(run)
    _cleanup(session, plan, site)
    session.close()


def test_aggregate_insights_detects_failure_trend():
    session = SessionLocal()
    site = _create_site(session)
    plan = _create_plan(session)

    runs = []
    now = datetime.utcnow()
    for idx in range(6):
        status = "failed" if idx < 3 else "completed"
        run = models.Run(
            site_id=site.id,
            plan_id=plan.id,
            status=status,
            created_at=now - timedelta(minutes=idx),
        )
        session.add(run)
        runs.append(run)
    session.commit()

    learner = HongjunLearner(session)
    learner.aggregate_insights(site.id)
    session.commit()

    fingerprint = f"site:{site.id}:failure_rate"
    insight = (
        session.query(models.Insight)
        .filter(models.Insight.fingerprint == fingerprint)
        .first()
    )
    assert insight is not None
    assert insight.status == "open"

    session.query(models.Insight).filter(models.Insight.fingerprint == fingerprint).delete()
    session.query(models.Run).filter(models.Run.plan_id == plan.id).delete()
    _cleanup(session, plan, site)
    session.close()
