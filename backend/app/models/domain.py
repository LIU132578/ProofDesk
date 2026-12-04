from datetime import date, datetime
from decimal import Decimal
from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.core.db import Base


JSONType = JSON().with_variant(JSONB(), "postgresql")


class HardwareModel(Base):
    __tablename__ = "hardware_models"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    model_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    protocol_stack: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    firmware_releases: Mapped[list["FirmwareRelease"]] = relationship(back_populates="hardware_model")
    devices: Mapped[list["Device"]] = relationship(back_populates="hardware_model")
    issues: Mapped[list["Issue"]] = relationship(back_populates="hardware_model")


class Customer(Base):
    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint("active_device_count >= 0", name="ck_customers_active_device_count_non_negative"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    customer_code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    tier: Mapped[str] = mapped_column(String(24), nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False)
    active_device_count: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    devices: Mapped[list["Device"]] = relationship(back_populates="customer")
    support_tickets: Mapped[list["SupportTicket"]] = relationship(back_populates="customer")


class FirmwareRelease(Base):
    __tablename__ = "firmware_releases"
    __table_args__ = (
        CheckConstraint("deployed_device_count >= 0", name="ck_firmware_deployed_device_count_non_negative"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    version: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    hardware_model_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("hardware_models.id"), nullable=False
    )
    release_date: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    changelog_summary: Mapped[str] = mapped_column(Text, nullable=False)
    deployed_device_count: Mapped[int] = mapped_column(Integer, nullable=False)

    hardware_model: Mapped["HardwareModel"] = relationship(back_populates="firmware_releases")
    devices: Mapped[list["Device"]] = relationship(back_populates="firmware_release")


class Device(Base):
    __tablename__ = "devices"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    device_sn: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    customer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("customers.id"), index=True, nullable=False
    )
    hardware_model_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("hardware_models.id"), nullable=False
    )
    firmware_release_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("firmware_releases.id"), index=True, nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    region: Mapped[str] = mapped_column(String(64), nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="devices")
    hardware_model: Mapped["HardwareModel"] = relationship(back_populates="devices")
    firmware_release: Mapped["FirmwareRelease"] = relationship(back_populates="devices")


class Issue(Base):
    __tablename__ = "issues"

    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    primary_symptom: Mapped[str] = mapped_column(String(128), nullable=False)
    suspected_firmware_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    hardware_model_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("hardware_models.id"), nullable=False
    )
    evidence_status: Mapped[str] = mapped_column(String(24), nullable=False)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    hardware_model: Mapped["HardwareModel"] = relationship(back_populates="issues")
    support_tickets: Mapped[list["SupportTicket"]] = relationship(back_populates="issue")
    evidences: Mapped[list["IssueEvidence"]] = relationship(back_populates="issue")
    actions: Mapped[list["ActionRecommendation"]] = relationship(back_populates="issue")


class SupportTicket(Base):
    __tablename__ = "support_tickets"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    ticket_no: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    incident_key: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    is_duplicate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    customer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("customers.id"), index=True, nullable=False
    )
    device_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("devices.id"), index=True, nullable=False
    )
    issue_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("issues.id"), index=True, nullable=False
    )
    firmware_release_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("firmware_releases.id"), index=True, nullable=False
    )
    reported_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    symptom_text: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)

    customer: Mapped["Customer"] = relationship(back_populates="support_tickets")
    issue: Mapped["Issue"] = relationship(back_populates="support_tickets")


class TelemetryAggregate(Base):
    __tablename__ = "telemetry_aggregates"
    __table_args__ = (
        CheckConstraint("disconnect_count >= 0", name="ck_telemetry_disconnect_count_non_negative"),
        CheckConstraint("reconnect_attempts >= 0", name="ck_telemetry_reconnect_attempts_non_negative"),
        CheckConstraint("reconnect_successes >= 0", name="ck_telemetry_reconnect_successes_non_negative"),
        CheckConstraint(
            "reconnect_successes <= reconnect_attempts",
            name="ck_telemetry_reconnect_successes_lte_attempts",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    week_start: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    device_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("devices.id"), index=True, nullable=False
    )
    customer_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("customers.id"), index=True, nullable=False
    )
    firmware_release_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("firmware_releases.id"), index=True, nullable=False
    )
    hardware_model_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("hardware_models.id"), nullable=False
    )
    disconnect_count: Mapped[int] = mapped_column(Integer, nullable=False)
    reconnect_attempts: Mapped[int] = mapped_column(Integer, nullable=False)
    reconnect_successes: Mapped[int] = mapped_column(Integer, nullable=False)
    uptime_pct: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    avg_rssi_dbm: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)


class IssueEvidence(Base):
    __tablename__ = "issue_evidences"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    issue_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("issues.id"), index=True, nullable=False
    )
    evidence_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_ref: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    excerpt: Mapped[str] = mapped_column(Text, nullable=False)
    strength: Mapped[str] = mapped_column(String(16), nullable=False)
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    metadata_json: Mapped[dict] = mapped_column(JSONType, nullable=False)

    issue: Mapped["Issue"] = relationship(back_populates="evidences")


class ActionRecommendation(Base):
    __tablename__ = "action_recommendations"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    issue_id: Mapped[str] = mapped_column(
        String(32), ForeignKey("issues.id"), index=True, nullable=False
    )
    action_type: Mapped[str] = mapped_column(String(40), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    required_evidence_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    draft_summary: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    decision_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    second_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    issue: Mapped["Issue"] = relationship(back_populates="actions")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    actor: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_id: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)


class InvestigationRun(Base):
    __tablename__ = "investigation_runs"
    __table_args__ = (
        CheckConstraint("step_count >= 0 AND step_count <= 5", name="ck_investigation_step_count_0_5"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    issue_id: Mapped[str | None] = mapped_column(
        String(32), ForeignKey("issues.id"), index=True, nullable=True
    )
    question: Mapped[str] = mapped_column(Text, nullable=False)
    actor_role: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(40), nullable=False)
    stop_reason: Mapped[str] = mapped_column(String(128), nullable=False)
    step_count: Mapped[int] = mapped_column(Integer, nullable=False)
    facts_json: Mapped[list[dict]] = mapped_column(JSONType, nullable=False)
    inference_json: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    recommendation_json: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    cited_evidence_ids: Mapped[list[str]] = mapped_column(JSONType, nullable=False)
    llm_provider: Mapped[str] = mapped_column(String(32), nullable=False)
    llm_model: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    metric_version: Mapped[str] = mapped_column(String(32), nullable=False)
    total_tokens: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)

    steps: Mapped[list["InvestigationStep"]] = relationship(
        back_populates="run", order_by="InvestigationStep.step_no"
    )


class InvestigationStep(Base):
    __tablename__ = "investigation_steps"
    __table_args__ = (
        CheckConstraint("step_no >= 1 AND step_no <= 5", name="ck_investigation_step_no_1_5"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("investigation_runs.id"), index=True, nullable=False
    )
    step_no: Mapped[int] = mapped_column(Integer, nullable=False)
    tool_name: Mapped[str] = mapped_column(String(64), nullable=False)
    tool_input_json: Mapped[dict] = mapped_column(JSONType, nullable=False)
    tool_output_json: Mapped[dict | None] = mapped_column(JSONType, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    latency_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    run: Mapped["InvestigationRun"] = relationship(back_populates="steps")


class EvaluationRun(Base):
    __tablename__ = "evaluation_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    dataset_version: Mapped[str] = mapped_column(String(32), nullable=False)
    llm_model: Mapped[str] = mapped_column(String(64), nullable=False)
    prompt_version: Mapped[str] = mapped_column(String(32), nullable=False)
    metric_version: Mapped[str] = mapped_column(String(32), nullable=False)
    total_cases: Mapped[int] = mapped_column(Integer, nullable=False)
    auto_pass_count: Mapped[int] = mapped_column(Integer, nullable=False)
    blocking_failure_count: Mapped[int] = mapped_column(Integer, nullable=False)
    release_gate_status: Mapped[str] = mapped_column(String(24), nullable=False)
    proves_summary: Mapped[str] = mapped_column(Text, nullable=False)
    does_not_prove_summary: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True, nullable=False)

    case_results: Mapped[list["EvaluationCaseResult"]] = relationship(
        back_populates="evaluation_run", order_by="EvaluationCaseResult.case_id"
    )


class EvaluationCaseResult(Base):
    __tablename__ = "evaluation_case_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    evaluation_run_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("evaluation_runs.id"), index=True, nullable=False
    )
    case_id: Mapped[str] = mapped_column(String(16), nullable=False)
    investigation_run_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("investigation_runs.id"), nullable=True
    )
    auto_numeric_match: Mapped[bool] = mapped_column(Boolean, nullable=False)
    auto_evidence_valid: Mapped[bool] = mapped_column(Boolean, nullable=False)
    auto_refusal_correct: Mapped[bool] = mapped_column(Boolean, nullable=False)
    severity_flag: Mapped[str] = mapped_column(String(24), nullable=False)
    error_category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    auto_notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    evaluation_run: Mapped["EvaluationRun"] = relationship(back_populates="case_results")
    human_reviews: Mapped[list["HumanReview"]] = relationship(
        back_populates="case_result", order_by="HumanReview.created_at"
    )
    adjudication: Mapped["ReviewAdjudication | None"] = relationship(
        back_populates="case_result", uselist=False
    )


class HumanReview(Base):
    __tablename__ = "human_reviews"
    __table_args__ = (
        CheckConstraint(
            "reviewer_role IN ('domain_reviewer', 'product_reviewer')",
            name="ck_human_review_role",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    evaluation_case_result_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("evaluation_case_results.id"), index=True, nullable=False
    )
    reviewer_role: Mapped[str] = mapped_column(String(24), nullable=False)
    reviewer_name: Mapped[str] = mapped_column(String(64), nullable=False)
    verdict: Mapped[str] = mapped_column(String(24), nullable=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    case_result: Mapped["EvaluationCaseResult"] = relationship(back_populates="human_reviews")


class ReviewAdjudication(Base):
    __tablename__ = "review_adjudications"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    evaluation_case_result_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("evaluation_case_results.id"), unique=True, nullable=False
    )
    has_disagreement: Mapped[bool] = mapped_column(Boolean, nullable=False)
    domain_verdict: Mapped[str] = mapped_column(String(24), nullable=False)
    product_verdict: Mapped[str] = mapped_column(String(24), nullable=False)
    final_verdict: Mapped[str] = mapped_column(String(24), nullable=False)
    adjudicator: Mapped[str] = mapped_column(String(64), nullable=False)
    adjudication_reason: Mapped[str] = mapped_column(Text, nullable=False)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)

    case_result: Mapped["EvaluationCaseResult"] = relationship(back_populates="adjudication")
