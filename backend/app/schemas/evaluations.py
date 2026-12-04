from __future__ import annotations

from datetime import datetime
from typing import Literal
from pydantic import BaseModel, Field


class EvaluationRunCreateRequest(BaseModel):
    llm_model: str | None = Field(default=None, max_length=64)
    prompt_version: str | None = Field(default=None, max_length=32)
    mode: Literal["live", "mock", "replay"] = "mock"


ReviewRole = Literal["domain_reviewer", "product_reviewer"]
ReviewVerdict = Literal["pass", "fail", "needs_revision"]
SeverityFlag = Literal["none", "high_risk", "critical_blocker"]
ReleaseGateStatus = Literal["pass", "blocked"]


class HumanReviewSchema(BaseModel):
    id: str
    evaluation_case_result_id: str
    reviewer_role: ReviewRole
    reviewer_name: str
    verdict: ReviewVerdict
    rationale: str
    created_at: datetime


class HumanReviewCreateRequest(BaseModel):
    reviewer_role: ReviewRole
    reviewer_name: str = Field(min_length=1, max_length=64)
    verdict: ReviewVerdict
    rationale: str = Field(min_length=5, max_length=1000)


class ReviewAdjudicationSchema(BaseModel):
    id: str
    evaluation_case_result_id: str
    has_disagreement: bool
    domain_verdict: str
    product_verdict: str
    final_verdict: ReviewVerdict
    adjudicator: str
    adjudication_reason: str
    decided_at: datetime


class ReviewAdjudicationRequest(BaseModel):
    final_verdict: ReviewVerdict
    adjudicator: str = Field(min_length=1, max_length=64)
    adjudication_reason: str = Field(min_length=5, max_length=1000)


class EvaluationCaseResultItemSchema(BaseModel):
    id: str
    case_id: str
    investigation_run_id: str | None = None
    auto_numeric_match: bool
    auto_evidence_valid: bool
    auto_refusal_correct: bool
    severity_flag: SeverityFlag
    error_category: str | None = None
    auto_notes: str | None = None
    human_reviews: list[HumanReviewSchema] = Field(default_factory=list)
    adjudication: ReviewAdjudicationSchema | None = None


class EvaluationRunSummarySchema(BaseModel):
    id: str
    dataset_version: str
    llm_model: str
    prompt_version: str
    metric_version: str
    total_cases: int
    auto_pass_count: int
    blocking_failure_count: int
    release_gate_status: ReleaseGateStatus
    proves_summary: str
    does_not_prove_summary: str
    created_at: datetime


class EvaluationRunListResponse(BaseModel):
    items: list[EvaluationRunSummarySchema]
    total: int


class EvaluationRunDetailSchema(EvaluationRunSummarySchema):
    case_results: list[EvaluationCaseResultItemSchema]
