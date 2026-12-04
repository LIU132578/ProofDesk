from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field

DemoRoleType = Literal["support_engineer", "product_manager", "reviewer"]


class DemoRoleProfileSchema(BaseModel):
    role: DemoRoleType
    label: str
    default_actor: str
    description: str
    permissions: list[str]


class DemoSessionResponse(BaseModel):
    active_role: DemoRoleType
    active_actor: str
    permissions: list[str]
    available_roles: list[DemoRoleProfileSchema]


class AuditLogItemSchema(BaseModel):
    id: str
    actor: str
    actor_role: str
    event_type: str
    resource_type: str
    resource_id: str
    payload_json: dict[str, Any]
    created_at: datetime


class AuditLogListResponse(BaseModel):
    items: list[AuditLogItemSchema]
    total: int


class InvestigationUsageMetrics(BaseModel):
    total_runs: int = Field(ge=0)
    live_runs: int = Field(ge=0)
    mock_runs: int = Field(ge=0)
    completed_runs: int = Field(ge=0)
    refused_runs: int = Field(ge=0)
    blocked_or_stopped_runs: int = Field(ge=0)
    total_tokens: int = Field(ge=0)
    live_tokens: int = Field(ge=0)
    mock_tokens: int = Field(ge=0)
    estimated_live_cost_usd: float = Field(ge=0.0)
    cost_per_1m_tokens_usd: float = Field(ge=0.0)
    avg_latency_ms: float = Field(ge=0.0)


class ToolAuditMetrics(BaseModel):
    total_steps: int = Field(ge=0)
    success_steps: int = Field(ge=0)
    timeout_steps: int = Field(ge=0)
    blocked_duplicate_steps: int = Field(ge=0)
    blocked_unregistered_steps: int = Field(ge=0)
    error_steps: int = Field(ge=0)
    avg_latency_ms: float = Field(ge=0.0)


class EvaluationAuditMetrics(BaseModel):
    total_runs: int = Field(ge=0)
    pass_runs: int = Field(ge=0)
    blocked_runs: int = Field(ge=0)


class SecurityGovernancePolicy(BaseModel):
    llm_mode: str
    llm_provider: str
    llm_model: str
    api_key_configured: bool
    tool_timeout_seconds: float
    max_investigation_steps: int
    max_request_body_bytes: int
    rate_limit_enabled: bool
    rate_limit_read_per_minute: int
    rate_limit_write_per_minute: int
    rate_limit_agent_per_minute: int


class SystemUsageSummaryResponse(BaseModel):
    generated_at: datetime
    investigations: InvestigationUsageMetrics
    tools: ToolAuditMetrics
    evaluations: EvaluationAuditMetrics
    audit_log_total: int = Field(ge=0)
    security_policy: SecurityGovernancePolicy
