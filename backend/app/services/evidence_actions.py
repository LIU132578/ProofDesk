from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import (
    ActionRecommendation,
    AuditLog,
    Customer,
    Device,
    FirmwareRelease,
    Issue,
    IssueEvidence,
    SupportTicket,
)
from app.schemas.insights import (
    ActionDecisionRequest,
    ActionListResponse,
    ActionRecommendationSchema,
    EvidenceListResponse,
    IssueEvidenceSchema,
    SummaryDraftResponse,
)
from app.core.exceptions import BusinessInvariantError, ResourceNotFoundError
from app.core.security import clean_input_text, sanitize_payload, sanitize_text
from app.services.metrics import MetricService

_VALID_REF_PREFIXES = {"ticket", "telemetry", "firmware", "kb", "lab"}
_EVIDENCE_GATED_ACTION_TYPES = {"escalate_rd", "notify_customers", "recommend_rollback_plan"}


def is_resolvable_source_ref(source_ref: str) -> bool:
    if ":" not in source_ref:
        return False
    prefix, target = source_ref.split(":", 1)
    return prefix in _VALID_REF_PREFIXES and bool(target.strip())


def resolve_evidence_source(db: Session, ev: IssueEvidence) -> dict[str, Any]:
    """Enrich evidence metadata_json with live-resolved source details from DB."""
    enriched = dict(ev.metadata_json or {})
    if not is_resolvable_source_ref(ev.source_ref):
        enriched["resolvable"] = False
        return enriched

    prefix, target = ev.source_ref.split(":", 1)
    resolved: dict[str, Any] = {"prefix": prefix, "target": target, "resolvable": True}

    if prefix == "ticket":
        row = db.execute(
            select(SupportTicket, Customer.customer_code, Customer.name, Device.device_sn)
            .join(Customer, SupportTicket.customer_id == Customer.id)
            .join(Device, SupportTicket.device_id == Device.id)
            .where(SupportTicket.ticket_no == target)
        ).one_or_none()
        if row is not None:
            tkt, cust_code, cust_name, dev_sn = row
            resolved.update(
                {
                    "ticket_no": tkt.ticket_no,
                    "incident_key": tkt.incident_key,
                    "customer_code": cust_code,
                    "customer_name": cust_name,
                    "device_sn": dev_sn,
                    "reported_at": tkt.reported_at.isoformat(),
                    "symptom_text": tkt.symptom_text,
                }
            )
        else:
            resolved["resolvable"] = False
    elif prefix == "firmware":
        version = target.split("#", 1)[0]
        rel = db.execute(
            select(FirmwareRelease).where(FirmwareRelease.version == version)
        ).scalar_one_or_none()
        if rel is not None:
            resolved.update(
                {
                    "version": rel.version,
                    "status": rel.status,
                    "release_date": rel.release_date.isoformat(),
                    "deployed_device_count": rel.deployed_device_count,
                    "changelog_summary": rel.changelog_summary,
                }
            )
    elif prefix == "telemetry":
        resolved["table"] = "telemetry_aggregates"
    elif prefix in ("kb", "lab"):
        resolved["archive_ref"] = target

    enriched["resolved_source"] = resolved
    return enriched


def to_evidence_schema(db: Session, ev: IssueEvidence) -> IssueEvidenceSchema:
    return IssueEvidenceSchema(
        id=ev.id,
        issue_id=ev.issue_id,
        evidence_type=ev.evidence_type,  # type: ignore[arg-type]
        source_ref=ev.source_ref,
        title=ev.title,
        excerpt=ev.excerpt,
        strength=ev.strength,  # type: ignore[arg-type]
        verified_at=ev.verified_at,
        metadata_json=resolve_evidence_source(db, ev),
    )


def to_action_schema(act: ActionRecommendation) -> ActionRecommendationSchema:
    return ActionRecommendationSchema(
        id=act.id,
        issue_id=act.issue_id,
        action_type=act.action_type,  # type: ignore[arg-type]
        title=act.title,
        description=act.description,
        risk_level=act.risk_level,  # type: ignore[arg-type]
        status=act.status,  # type: ignore[arg-type]
        required_evidence_ids=list(act.required_evidence_ids or []),
        draft_summary=act.draft_summary,
        decided_by=act.decided_by,
        decided_at=act.decided_at,
        decision_reason=act.decision_reason,
        second_confirmed=act.second_confirmed,
    )


class EvidenceActionService:
    """Deterministic M4 workflow: evidence verification, human action decision & draft summary."""

    @staticmethod
    def _ensure_issue(db: Session, issue_id: str) -> Issue:
        issue = db.execute(select(Issue).where(Issue.id == issue_id)).scalar_one_or_none()
        if issue is None:
            raise ResourceNotFoundError(f"Issue '{issue_id}' not found")
        return issue

    @classmethod
    def list_issue_evidence(
        cls,
        db: Session,
        issue_id: str,
        evidence_type: str | None = None,
    ) -> EvidenceListResponse:
        cls._ensure_issue(db, issue_id)
        cov = MetricService.evidence_coverage(db, issue_id=issue_id)

        stmt = (
            select(IssueEvidence)
            .where(IssueEvidence.issue_id == issue_id)
            .order_by(IssueEvidence.id.asc())
        )
        if evidence_type is not None:
            stmt = stmt.where(IssueEvidence.evidence_type == evidence_type)

        rows = db.execute(stmt).scalars().all()
        return EvidenceListResponse(
            issue_id=issue_id,
            evidence_coverage=cov.evidence_coverage,
            evidence_status=cov.evidence_status,  # type: ignore[arg-type]
            missing_dimensions=cov.missing_dimensions,
            items=[to_evidence_schema(db, ev) for ev in rows],
        )

    @classmethod
    def list_issue_actions(cls, db: Session, issue_id: str) -> ActionListResponse:
        cls._ensure_issue(db, issue_id)
        rows = (
            db.execute(
                select(ActionRecommendation)
                .where(ActionRecommendation.issue_id == issue_id)
                .order_by(ActionRecommendation.id.asc())
            )
            .scalars()
            .all()
        )
        return ActionListResponse(
            issue_id=issue_id,
            items=[to_action_schema(a) for a in rows],
        )

    @staticmethod
    def validate_conclusion_evidence(
        db: Session,
        issue_id: str,
        required_evidence_ids: list[str],
    ) -> list[IssueEvidence]:
        if not required_evidence_ids:
            raise BusinessInvariantError(
                code="MISSING_EVIDENCE",
                message="禁止无证据的可执行结论或行动确认：required_evidence_ids 不能为空。",
            )

        ev_rows = (
            db.execute(
                select(IssueEvidence).where(
                    IssueEvidence.issue_id == issue_id,
                    IssueEvidence.id.in_(required_evidence_ids),
                )
            )
            .scalars()
            .all()
        )
        found_map = {ev.id: ev for ev in ev_rows}
        missing_ids = [eid for eid in required_evidence_ids if eid not in found_map]
        if missing_ids:
            raise BusinessInvariantError(
                code="UNRESOLVABLE_EVIDENCE",
                message=f"关联证据不存在或不属于当前问题 {issue_id}: {', '.join(missing_ids)}",
                detail={"missing_evidence_ids": missing_ids},
            )

        for ev in ev_rows:
            if not is_resolvable_source_ref(ev.source_ref):
                raise BusinessInvariantError(
                    code="UNRESOLVABLE_SOURCE_REF",
                    message=f"证据 {ev.id} 的 source_ref '{ev.source_ref}' 无法解析为有效来源。",
                )
        return ev_rows

    @classmethod
    def decide_action(
        cls,
        db: Session,
        issue_id: str,
        action_id: str,
        req: ActionDecisionRequest,
        actor_role: str,
    ) -> ActionRecommendationSchema:
        issue = cls._ensure_issue(db, issue_id)
        action = db.execute(
            select(ActionRecommendation).where(
                ActionRecommendation.id == action_id,
                ActionRecommendation.issue_id == issue_id,
            )
        ).scalar_one_or_none()
        if action is None:
            raise ResourceNotFoundError(f"Action '{action_id}' not found under issue '{issue_id}'")

        reason_clean = sanitize_text(clean_input_text(req.reason, max_length=1000))
        actor_clean = sanitize_text(clean_input_text(req.actor, max_length=64))
        if len(reason_clean) < 5 or not actor_clean:
            raise BusinessInvariantError(
                code="INVALID_DECISION_INPUT",
                message="决策人不能为空且决策理由至少需 5 个字符。",
            )

        if req.decision == "accepted":
            # Invariant 1: No evidence -> no actionable acceptance
            cls.validate_conclusion_evidence(db, issue_id, list(action.required_evidence_ids or []))

            # Invariant 2: Insufficient overall evidence blocks high-impact conclusions
            cov = MetricService.evidence_coverage(db, issue_id=issue_id)
            if (
                action.action_type in _EVIDENCE_GATED_ACTION_TYPES
                and cov.evidence_status == "insufficient"
            ):
                raise BusinessInvariantError(
                    code="INSUFFICIENT_EVIDENCE",
                    message=(
                        f"当前问题 {issue_id} 证据覆盖率仅 {int(cov.evidence_coverage * 100)}%（insufficient），"
                        "禁止直接采纳升级或对外行动，请先标记为 needs_more_evidence 并补采证据。"
                    ),
                    detail={"missing_dimensions": cov.missing_dimensions},
                )

            # Invariant 3: High-risk action requires explicit second confirmation
            if action.risk_level == "high" and not req.second_confirmed:
                raise BusinessInvariantError(
                    code="SECOND_CONFIRMATION_REQUIRED",
                    message="高风险行动（risk_level=high）必须经过人工二次确认（second_confirmed=true）。",
                )

        now = datetime.now(timezone.utc)
        action.status = req.decision
        action.decided_by = actor_clean
        action.decided_at = now
        action.decision_reason = reason_clean
        action.second_confirmed = bool(req.second_confirmed) if req.decision == "accepted" else False

        if req.decision == "needs_more_evidence":
            issue.status = "needs_more_evidence"

        db.add(
            AuditLog(
                id=f"aud-{uuid4().hex[:12]}",
                actor=actor_clean,
                actor_role=actor_role,
                event_type="action_decision",
                resource_type="action",
                resource_id=action.id,
                payload_json=sanitize_payload(
                    {
                        "issue_id": issue_id,
                        "action_type": action.action_type,
                        "risk_level": action.risk_level,
                        "decision": req.decision,
                        "second_confirmed": action.second_confirmed,
                        "reason": reason_clean,
                    }
                ),
                created_at=now,
            )
        )
        db.commit()
        db.refresh(action)
        return to_action_schema(action)

    @classmethod
    def create_summary_draft(
        cls,
        db: Session,
        issue_id: str,
        actor: str = "support_engineer",
        actor_role: str = "support_engineer",
    ) -> SummaryDraftResponse:
        issue = cls._ensure_issue(db, issue_id)
        bundle = MetricService.issue_metrics_bundle(db, issue_id=issue_id)
        cov = MetricService.evidence_coverage(db, issue_id=issue_id)

        ev_rows = (
            db.execute(
                select(IssueEvidence)
                .where(IssueEvidence.issue_id == issue_id)
                .order_by(IssueEvidence.id.asc())
            )
            .scalars()
            .all()
        )
        act_rows = (
            db.execute(
                select(ActionRecommendation)
                .where(ActionRecommendation.issue_id == issue_id)
                .order_by(ActionRecommendation.id.asc())
            )
            .scalars()
            .all()
        )

        cited_refs = [ev.source_ref for ev in ev_rows if is_resolvable_source_ref(ev.source_ref)]
        rec_text = (
            f"{bundle.reconnect_rate * 100:.1f}%"
            if bundle.reconnect_rate is not None
            else "样本不足 (null)"
        )
        fw_text = (
            f"{bundle.firmware_issue_rate * 100:.1f}%"
            if bundle.firmware_issue_rate is not None
            else "暂无关联版本基线"
        )

        lines = [
            f"# 调查摘要草稿 — {issue.id}：{issue.title}",
            "",
            "## 1. 确定性影响事实（metric_version=v1.0.0）",
            f"- 当前状态：{issue.status}（严重度：{issue.severity}）",
            f"- 受影响客户（去重）：{bundle.affected_customers} / {bundle.total_active_customers}",
            f"- 受影响设备（去重）：{bundle.affected_devices} / {bundle.total_deployed_devices}",
            f"- 重连成功率：{rec_text}",
            f"- 疑似固件版本（{issue.suspected_firmware_version or '未定'}）问题率：{fw_text}",
            f"- 证据覆盖度：{int(cov.evidence_coverage * 100)}%（{cov.evidence_status}）",
        ]
        if cov.missing_dimensions:
            lines.append(f"- 缺失证据维度：{', '.join(cov.missing_dimensions)}")

        lines.extend(["", "## 2. 已关联可解析证据"])
        if cited_refs:
            for ev in ev_rows:
                lines.append(f"- [{ev.source_ref}] {ev.title}（强度：{ev.strength}）")
        else:
            lines.append("- 【警示】当前无可解析证据，禁止输出已确认结论，请先补采数据。")

        lines.extend(["", "## 3. 行动建议与人工审批状态"])
        if act_rows:
            for act in act_rows:
                decision_note = (
                    f"{act.status}（操作人：{act.decided_by}，理由：{act.decision_reason}）"
                    if act.decided_by
                    else act.status
                )
                lines.append(f"- [{act.id}][风险:{act.risk_level}] {act.title} → {decision_note}")
        else:
            lines.append("- 暂无行动建议。")

        lines.extend(
            [
                "",
                "---",
                "【重要声明】本内容仅作为人工调查草稿保存（auto_submitted=false），未自动创建外部工单、未发送客户邮件，也未向任何设备下发指令。",
            ]
        )

        draft_text = "\n".join(lines)
        now = datetime.now(timezone.utc)
        for act in act_rows:
            if act.status == "accepted" and not act.draft_summary:
                act.draft_summary = draft_text

        db.add(
            AuditLog(
                id=f"aud-{uuid4().hex[:12]}",
                actor=actor,
                actor_role=actor_role,
                event_type="summary_draft_generated",
                resource_type="issue",
                resource_id=issue_id,
                payload_json={
                    "cited_source_refs": cited_refs,
                    "auto_submitted": False,
                },
                created_at=now,
            )
        )
        db.commit()

        return SummaryDraftResponse(
            issue_id=issue_id,
            draft_text=draft_text,
            cited_source_refs=cited_refs,
            auto_submitted=False,
            generated_at=now,
        )
