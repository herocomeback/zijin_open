import pytest

from app.services.plan_validator import (
    PlanValidationError,
    validate_plan_definition,
    format_plan_definition,
)


def test_validate_plan_definition_accepts_yaml():
    raw_definition = """name: plan_example
version: "1.0.0"
steps:
  - "scribe_writer:1.0.0"
"""
    plan_def = validate_plan_definition(raw_definition)
    assert plan_def.name == "plan_example"
    assert plan_def.steps[0] == "scribe_writer:1.0.0"

    normalized = format_plan_definition(plan_def)
    assert '"name": "plan_example"' in normalized
    assert '"steps": [' in normalized


def test_validate_plan_definition_requires_steps():
    raw_definition = """name: plan_empty
version: "1.0.0"
steps: []
"""
    with pytest.raises(PlanValidationError) as exc:
        validate_plan_definition(raw_definition)
    assert "steps" in str(exc.value)


def test_validate_plan_definition_rejects_parallel_fields():
    raw_definition = """name: plan_condition
version: "1.0.0"
steps:
  - agent: scribe_writer
    parallel_group: media
"""
    with pytest.raises(PlanValidationError) as exc:
        validate_plan_definition(raw_definition)
    assert "extra fields" in str(exc.value).lower()


def test_validate_plan_definition_rejects_parallel_groups_key():
    raw_definition = """name: plan_condition
version: "1.0.0"
parallel_groups:
  - [a, b]
steps:
  - agent: scribe_writer
"""
    with pytest.raises(PlanValidationError) as exc:
        validate_plan_definition(raw_definition)
    assert "extra fields" in str(exc.value).lower()
