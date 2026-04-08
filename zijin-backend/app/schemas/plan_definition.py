"""
Pydantic models for validating Plan DSL definitions.

The models mirror docs/spec/plan-dsl.schema.json so backend + docs stay aligned.
"""
from __future__ import annotations

from typing import Annotated, Any, Dict, List, Optional, Union, Literal

from pydantic import BaseModel, Field, ConfigDict


AgentRef = Annotated[str, Field(pattern=r"^[a-z0-9_]+(:[0-9]+\.[0-9]+\.[0-9]+)?$")]


class RetryPolicy(BaseModel):
    max_attempts: Optional[int] = Field(default=0, ge=0)
    backoff: Optional[str] = None


class StepObject(BaseModel):
    model_config = ConfigDict(extra="forbid")

    agent: Optional[AgentRef] = None # Optional because approval node doesn't have agent
    type: Optional[Literal["approval"]] = None # New: node type
    
    id: Optional[str] = Field(default=None, min_length=1)
    params: Optional[Dict[str, Any]] = None
    inputs: Optional[Dict[str, Any]] = None
    outputs: Optional[Dict[str, str]] = None
    timeout_sec: Optional[int] = Field(default=None, ge=0)
    retries: Optional[RetryPolicy] = None
    on_error: Optional[Literal["fail", "skip", "continue"]] = None
    
    # Approval specific fields
    title: Optional[str] = None
    description: Optional[str] = None
    reviewers: Optional[List[str]] = None
    timeout_hours: Optional[int] = None
    timeout_action: Optional[Literal["auto_approve", "reject", "escalate"]] = None
    
    llm_policy: Optional[str] = None


class ParallelBlock(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parallel: List[StepObject]
    id: Optional[str] = Field(default=None, min_length=1)
    on_error: Optional[Literal["fail_fast", "continue", "collect"]] = "fail_fast"


Step = Union[AgentRef, StepObject, ParallelBlock]


class Finalize(BaseModel):
    output: Optional[Dict[str, Any]] = None
    post: Optional[List[Dict[str, Any]]] = None


class BudgetPolicy(BaseModel):
    max_cost_usd: Optional[float] = Field(default=None, ge=0)
    max_latency_ms: Optional[int] = Field(default=None, ge=0)


class TelemetryPolicy(BaseModel):
    capture_fields: Optional[List[str]] = None


class Policies(BaseModel):
    budget: Optional[BudgetPolicy] = None
    telemetry: Optional[TelemetryPolicy] = None


class LLMPolicies(BaseModel):
    default: str = Field(..., min_length=1)
    overrides: Dict[str, str] = Field(default_factory=dict)


class PlanDefinition(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=255)
    version: str = Field(..., min_length=1, max_length=50)
    description: Optional[str] = None
    tags: Optional[List[str]] = None
    steps: List[Step] = Field(..., min_length=1)
    finalize: Optional[Finalize] = None
    policies: Optional[Policies] = None
    llm_policies: Optional[LLMPolicies] = None
