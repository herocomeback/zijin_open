from app.core.pangu import PanguPlanner, PlanCompilationError
from app.schemas.plan_definition import PlanDefinition


def test_compile_plan_preserves_order_and_metadata():
    planner = PanguPlanner()
    plan = PlanDefinition.model_validate(
        {
            "name": "demo",
            "version": "1.0.0",
            "steps": [
                {"agent": "oracle_validator", "id": "validate", "timeout_sec": 30},
                {"agent": "scribe_writer:1.0.0", "id": "draft", "on_error": "continue"},
                {"agent": "xihe_polisher", "id": "polish"},
            ],
        }
    )

    workflow = planner.compile_plan(plan)
    step_ids = [step.id for step in workflow.steps]
    assert step_ids == ["validate", "draft", "polish"]
    assert workflow.steps[0].module == "oracle"
    assert workflow.steps[0].agent_id == "validator"
    assert workflow.steps[1].module == "scribe"
    assert workflow.steps[1].agent_id == "writer"
    assert workflow.steps[0].timeout_sec == 30
    assert workflow.steps[1].on_error == "continue"


def test_compile_plan_generates_unique_ids_for_string_steps():
    planner = PanguPlanner()
    plan = PlanDefinition.model_validate(
        {
            "name": "demo",
            "version": "1.0.0",
            "steps": [
                "scribe_writer",
                "scribe_writer",
                "danqing_painter",
            ],
        }
    )

    workflow = planner.compile_plan(plan)
    assert [step.id for step in workflow.steps] == [
        "scribe_writer",
        "scribe_writer_2",
        "danqing_painter",
    ]


def test_compile_plan_raises_on_duplicate_explicit_ids():
    planner = PanguPlanner()
    plan = PlanDefinition.model_validate(
        {
            "name": "demo",
            "version": "1.0.0",
            "steps": [
                {"agent": "scribe_writer", "id": "draft"},
                {"agent": "danqing_painter", "id": "draft"},
            ],
        }
    )

    try:
        planner.compile_plan(plan)
    except PlanCompilationError as exc:
        assert "Duplicate step id" in str(exc)
    else:
        raise AssertionError("PlanCompilationError not raised for duplicate ids")
