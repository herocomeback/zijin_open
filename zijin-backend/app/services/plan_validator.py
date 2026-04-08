"""
Helpers for validating Plan DSL definitions (YAML/JSON string -> PlanDefinition model)
"""
from __future__ import annotations

import json
from typing import Any

import yaml
from pydantic import ValidationError

from app.schemas.plan_definition import PlanDefinition


class PlanValidationError(Exception):
    """Raised when Plan DSL definition fails parsing or schema validation."""

    def __init__(self, message: str):
        super().__init__(message)


def _load_definition(definition_raw: str) -> Any:
    try:
        data = yaml.safe_load(definition_raw)
    except yaml.YAMLError as exc:
        raise PlanValidationError(f"Plan definition is not valid YAML/JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise PlanValidationError("Plan definition must be a YAML/JSON object")
    return data


def validate_plan_definition(definition_raw: str) -> PlanDefinition:
    """
    Parse the DSL string (YAML/JSON) and validate it via PlanDefinition schema.

    Returns the parsed PlanDefinition; callers may ignore the return value if only validation is needed.
    """
    payload = _load_definition(definition_raw)
    try:
        return PlanDefinition.model_validate(payload)
    except ValidationError as exc:
        messages = []
        for error in exc.errors():
            path = "/".join(str(loc) for loc in error["loc"])
            messages.append(f"{path}: {error['msg']}")
        raise PlanValidationError("; ".join(messages)) from exc


def format_plan_definition(definition: PlanDefinition) -> str:
    """Render PlanDefinition as canonical JSON string (indent=2)."""
    return json.dumps(definition.model_dump(mode="json"), ensure_ascii=False, indent=2)
