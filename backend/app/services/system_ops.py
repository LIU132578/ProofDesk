from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.security import DEMO_ROLE_PROFILES, sanitize_payload, sanitize_text
from app.models import AuditLog, EvaluationRun, InvestigationRun, InvestigationStep
from app.schemas.system import (
    AuditLogItemSchema,
    AuditLogListResponse,
    DemoRoleProfileSchema,
    DemoSessionResponse,
    EvaluationAuditMetrics,
    InvestigationUsageMetrics,
    SecurityGovernancePolicy,
    SystemUsageSummaryResponse,
    ToolAuditMetrics,
)
from app.services.agent_orchestrator import MAX_INVESTIGATION_STEPS


class SystemOpsService:
    """M7a governance service: lightweight role session, sanitized audit trail, and token/cost telemetry."""

    @staticmethod
    def get_demo_session(active_role: str, active_actor: str) -> DemoSessionResponse:
        profile = DEMO_ROLE_PROFILES[active_role]
        available = [
            DemoRoleProfileSchema(**p)  # type: ignore[arg-type]
            for p in DEMO_ROLE_PROFILES.values()
        ]
        return DemoSessionResponse(
            active_role=active_role,  # type: ignore[arg-type]
            active_actor=sanitize_text(active_actor),
            permissions=list(profile["permissions"]),
            available_roles=available,
        )

    @staticmethod
    def list_audit_logs(
        db: Session,
        *,
        event_type: str | None = None,
        resource_type: str | None = None,
        actor_role: str | None = None,
        limit: int = 50,
    ) -> AuditLogListResponse:
        bounded_limit = max(1, min(limit, 100))
        base_stmt = select(AuditLog)
        count_stmt = select(func.count(AuditLog.id))

        if event_type and event_type.strip():
            et = event_type.strip()
            base_stmt = base_stmt.where(AuditLog.event_type == et)
            count_stmt = count_stmt.where(AuditLog.event_type == et)
        if resource_type and resource_type.strip():
            rt = resource_type.strip()
            base_stmt = base_stmt.where(AuditLog.resource_type == rt)
            count_stmt = count_stmt.where(AuditLog.resource_type == rt)
        if actor_role and actor_role.strip():
            ar = actor_role.strip().lower()
            base_stmt = base_stmt.where(AuditLog.actor_role == ar)
            count_stmt = count_stmt.where(AuditLog.actor_role == ar)

        total = int(db.execute(count_stmt).scalar_one() or 0)
        rows = (
            db.execute(
                base_stmt.order_by(AuditLog.created_at.desc(), AuditLog.id.desc()).limit(
                    bounded_limit
                )
            )
            .scalars()
            .all()
        )

        items = [
            AuditLogItemSchema(
                id=row.id,
                actor=sanitize_text(row.actor),
                actor_role=row.actor_role,
                event_type=row.event_type,
                resource_type=row.resource_type,
                resource_id=row.resource_id,
                payload_json=sanitize_payload(row.payload_json or {}),
                created_at=row.created_at,
            )
            for row in rows
        ]
        return AuditLogListResponse(items=items, total=total)

    @staticmethod
    def get_usage_summary(
        db: Session,
        settings: Settings | None = None,
    ) -> SystemUsageSummaryResponse:
        cfg = settings or get_settings()
        runs = db.execute(select(InvestigationRun)).scalars().all()

        total_runs = len(runs)
        live_runs = 0
        mock_runs = 0
        completed_runs = 0
        refused_runs = 0
        blocked_or_stopped_runs = 0
        total_tokens = 0
        live_tokens = 0
        mock_tokens = 0
        total_latency = 0

        for r in runs:
            is_mock = "(mock)" in (r.llm_model or "").lower()
            tokens = int(r.total_tokens or 0)
            total_tokens += tokens
            total_latency += int(r.latency_ms or 0)
            if is_mock:
                mock_runs += 1
                mock_tokens += tokens
            else:
                live_runs += 1
                live_tokens += tokens

            if r.status == "completed":
                completed_runs += 1
            elif r.status == "refused_insufficient_evidence":
                refused_runs += 1
            else:
                blocked_or_stopped_runs += 1

        avg_run_latency = round(total_latency / total_runs, 1) if total_runs > 0 else 0.0
        estimated_live_cost = round(
            (live_tokens / 1_000_000.0) * cfg.llm_cost_per_1m_tokens_usd, 6
        )

        steps = db.execute(select(InvestigationStep)).scalars().all()
        total_steps = len(steps)
        success_steps = sum(1 for s in steps if s.status == "success")
        timeout_steps = sum(1 for s in steps if s.status == "timeout")
        blocked_dup = sum(1 for s in steps if s.status == "blocked_duplicate")
        blocked_unreg = sum(1 for s in steps if s.status == "blocked_unregistered")
        error_steps = sum(1 for s in steps if s.status == "error")
        avg_step_latency = (
            round(sum(int(s.latency_ms or 0) for s in steps) / total_steps, 1)
            if total_steps > 0
            else 0.0
        )

        eval_rows = db.execute(select(EvaluationRun)).scalars().all()
        eval_total = len(eval_rows)
        eval_pass = sum(1 for e in eval_rows if e.release_gate_status == "pass")
        eval_blocked = sum(1 for e in eval_rows if e.release_gate_status != "pass")

        audit_total = int(db.execute(select(func.count(AuditLog.id))).scalar_one() or 0)

        key_raw = (cfg.llm_api_key or "").strip()
        api_key_configured = bool(
            key_raw and not key_raw.startswith("replace_with_")
        )

        return SystemUsageSummaryResponse(
            generated_at=datetime.now(timezone.utc),
            investigations=InvestigationUsageMetrics(
                total_runs=total_runs,
                live_runs=live_runs,
                mock_runs=mock_runs,
                completed_runs=completed_runs,
                refused_runs=refused_runs,
                blocked_or_stopped_runs=blocked_or_stopped_runs,
                total_tokens=total_tokens,
                live_tokens=live_tokens,
                mock_tokens=mock_tokens,
                estimated_live_cost_usd=estimated_live_cost,
                cost_per_1m_tokens_usd=cfg.llm_cost_per_1m_tokens_usd,
                avg_latency_ms=avg_run_latency,
            ),
            tools=ToolAuditMetrics(
                total_steps=total_steps,
                success_steps=success_steps,
                timeout_steps=timeout_steps,
                blocked_duplicate_steps=blocked_dup,
                blocked_unregistered_steps=blocked_unreg,
                error_steps=error_steps,
                avg_latency_ms=avg_step_latency,
            ),
            evaluations=EvaluationAuditMetrics(
                total_runs=eval_total,
                pass_runs=eval_pass,
                blocked_runs=eval_blocked,
            ),
            audit_log_total=audit_total,
            security_policy=SecurityGovernancePolicy(
                llm_mode=cfg.llm_mode,
                llm_provider=cfg.llm_provider,
                llm_model=cfg.llm_model,
                api_key_configured=api_key_configured,
                tool_timeout_seconds=cfg.tool_timeout_seconds,
                max_investigation_steps=MAX_INVESTIGATION_STEPS,
                max_request_body_bytes=cfg.max_request_body_bytes,
                rate_limit_enabled=cfg.rate_limit_enabled,
                rate_limit_read_per_minute=cfg.rate_limit_read_per_minute,
                rate_limit_write_per_minute=cfg.rate_limit_write_per_minute,
                rate_limit_agent_per_minute=cfg.rate_limit_agent_per_minute,
            ),
        )
