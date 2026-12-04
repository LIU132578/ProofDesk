from datetime import date, datetime
from typing import Any, Literal
from pydantic import BaseModel, Field


class ErrorResponse(BaseModel):
    code: str
    message: str
    detail: dict[str, Any] | None = None


class TimeWindow(BaseModel):
    start_date: date
    end_date: date


class MetricMetadataResponse(BaseModel):
    time_window: TimeWindow
    data_freshness: datetime
    metric_version: str


IssueStatusType = Literal["open", "investigating", "needs_more_evidence", "mitigated", "resolved"]
SeverityType = Literal["critical", "high", "medium", "low"]
EvidenceStatusType = Literal["sufficient", "partial", "insufficient"]
EvidenceType = Literal["ticket", "telemetry", "firmware_diff", "kb_article", "lab_repro"]
CustomerTierType = Literal["enterprise", "mid_market", "smb"]
ReleaseStatusType = Literal["stable", "degraded", "canary", "deprecated"]
RiskLevelType = Literal["low", "medium", "high"]


class IssueMetricsSchema(BaseModel):
    affected_customers: int = Field(ge=0)
    total_active_customers: int = Field(ge=0)
    affected_devices: int = Field(ge=0)
    total_deployed_devices: int = Field(ge=0)
    reconnect_rate: float | None
    firmware_issue_rate: float | None
    evidence_coverage: float = Field(ge=0, le=1)
    low_sample_warning: bool = False
    metric_version: str


class IssueSummarySchema(BaseModel):
    id: str
    title: str
    status: IssueStatusType
    severity: SeverityType
    primary_symptom: str
    suspected_firmware_version: str | None
    hardware_model_code: str
    evidence_status: EvidenceStatusType
    metrics: IssueMetricsSchema
    first_seen_at: datetime
    last_seen_at: datetime


class IssueListResponse(MetricMetadataResponse):
    items: list[IssueSummarySchema]
    total: int


class IssueEvidenceSchema(BaseModel):
    id: str
    issue_id: str
    evidence_type: EvidenceType
    source_ref: str
    title: str
    excerpt: str
    strength: Literal["strong", "moderate", "weak"]
    verified_at: datetime
    metadata_json: dict[str, Any]


class ActionRecommendationSchema(BaseModel):
    id: str
    issue_id: str
    action_type: Literal[
        "escalate_rd",
        "notify_customers",
        "request_lab_repro",
        "collect_more_logs",
        "recommend_rollback_plan",
    ]
    title: str
    description: str
    risk_level: RiskLevelType
    status: Literal["proposed", "accepted", "rejected", "needs_more_evidence"]
    required_evidence_ids: list[str]
    draft_summary: str | None = None
    decided_by: str | None = None
    decided_at: datetime | None = None
    decision_reason: str | None = None
    second_confirmed: bool = False


class EvidenceListResponse(BaseModel):
    issue_id: str
    evidence_coverage: float = Field(ge=0, le=1)
    evidence_status: EvidenceStatusType
    missing_dimensions: list[str]
    items: list[IssueEvidenceSchema]


class ActionListResponse(BaseModel):
    issue_id: str
    items: list[ActionRecommendationSchema]


class ActionDecisionRequest(BaseModel):
    decision: Literal["accepted", "rejected", "needs_more_evidence"]
    actor: str = Field(min_length=1, max_length=64)
    reason: str = Field(min_length=5, max_length=1000)
    second_confirmed: bool = False


class SummaryDraftResponse(BaseModel):
    issue_id: str
    draft_text: str
    cited_source_refs: list[str]
    auto_submitted: Literal[False] = False
    generated_at: datetime


class IssueDetailResponse(MetricMetadataResponse):
    issue: IssueSummarySchema
    summary: str
    evidences: list[IssueEvidenceSchema]
    actions: list[ActionRecommendationSchema]


class CustomerImpactItemSchema(BaseModel):
    id: str
    customer_code: str
    name: str
    tier: CustomerTierType
    region: str
    active_device_count: int
    affected_devices: int
    deduplicated_ticket_count: int
    reconnect_rate: float | None


class CustomerListResponse(MetricMetadataResponse):
    items: list[CustomerImpactItemSchema]
    total: int


class ReleaseMetricItemSchema(BaseModel):
    id: str
    version: str
    hardware_model_code: str
    release_date: date
    status: ReleaseStatusType
    changelog_summary: str
    deployed_device_count: int
    affected_devices: int
    firmware_issue_rate: float | None
    reconnect_rate: float | None
    low_sample_warning: bool


class ReleaseListResponse(MetricMetadataResponse):
    items: list[ReleaseMetricItemSchema]
    total: int
