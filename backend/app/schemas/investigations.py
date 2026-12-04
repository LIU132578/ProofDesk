from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class InvestigationCreateRequest(BaseModel):
    issue_id: str | None = Field(default=None, max_length=32)
    question: str = Field(min_length=2, max_length=1000)


InvestigationStepStatus = Literal[
    "success",
    "error",
    "blocked_duplicate",
    "blocked_unregistered",
    "timeout",
]

InvestigationRunStatus = Literal[
    "completed",
    "refused_insufficient_evidence",
    "stopped_max_steps",
    "stopped_tool_error",
    "blocked_policy",
]


class InvestigationStepItem(BaseModel):
    step_no: int = Field(ge=1, le=5)
    tool_name: str
    tool_input_json: dict[str, Any]
    tool_output_json: dict[str, Any] | None = None
    status: InvestigationStepStatus
    latency_ms: int = Field(ge=0)


class CitedFact(BaseModel):
    statement: str = Field(min_length=1)
    source_refs: list[str] = Field(min_length=1)


class AgentStructuredAnswer(BaseModel):
    facts: list[CitedFact] = Field(default_factory=list)
    inference: list[str] = Field(default_factory=list)
    recommendation: list[str] = Field(default_factory=list)
    refusal_triggered: bool = False
    refusal_reason: str | None = None


class InvestigationRunResponse(BaseModel):
    id: str
    issue_id: str | None = None
    question: str
    status: InvestigationRunStatus
    stop_reason: str
    step_count: int = Field(ge=0, le=5)
    facts: list[CitedFact]
    inference: list[str]
    recommendation: list[str]
    cited_evidence_ids: list[str]
    steps: list[InvestigationStepItem]
    llm_provider: str
    llm_model: str
    prompt_version: str
    metric_version: str
    total_tokens: int = 0
    latency_ms: int = 0
    created_at: datetime
