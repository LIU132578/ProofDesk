from __future__ import annotations

from datetime import date, datetime, time, timezone
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import ResourceNotFoundError
from app.models import (
    ActionRecommendation,
    Customer,
    FirmwareRelease,
    HardwareModel,
    Issue,
    IssueEvidence,
    SupportTicket,
)
from app.schemas.insights import (
    CustomerImpactItemSchema,
    CustomerListResponse,
    IssueDetailResponse,
    IssueListResponse,
    IssueMetricsSchema,
    IssueSummarySchema,
    ReleaseListResponse,
    ReleaseMetricItemSchema,
    TimeWindow,
)
from app.services.evidence_actions import to_action_schema, to_evidence_schema
from app.services.metrics import METRIC_VERSION, MetricService

DEFAULT_WINDOW_START = date(2026, 9, 8)
DEFAULT_WINDOW_END = date(2026, 12, 1)
_SEVERITY_ORDER = {"critical": 0, "high": 1, "medium": 2, "low": 3}


def _resolve_window(start_date: date | None, end_date: date | None) -> tuple[date, date]:
    resolved_start = start_date or DEFAULT_WINDOW_START
    resolved_end = end_date or DEFAULT_WINDOW_END
    if resolved_start > resolved_end:
        raise ValueError("start_date cannot be greater than end_date")
    return resolved_start, resolved_end


def _compute_data_freshness(db: Session) -> datetime:
    latest_ticket = db.execute(select(func.max(SupportTicket.reported_at))).scalar_one()
    if latest_ticket is not None:
        if latest_ticket.tzinfo is None:
            return latest_ticket.replace(tzinfo=timezone.utc)
        return latest_ticket
    return datetime(2026, 12, 1, 12, 0, 0, tzinfo=timezone.utc)


def _to_issue_summary(
    db: Session,
    issue: Issue,
    model_code: str,
    start_date: date,
    end_date: date,
) -> IssueSummarySchema:
    bundle = MetricService.issue_metrics_bundle(
        db,
        issue_id=issue.id,
        start_date=start_date,
        end_date=end_date,
    )
    return IssueSummarySchema(
        id=issue.id,
        title=issue.title,
        status=issue.status,  # type: ignore[arg-type]
        severity=issue.severity,  # type: ignore[arg-type]
        primary_symptom=issue.primary_symptom,
        suspected_firmware_version=issue.suspected_firmware_version,
        hardware_model_code=model_code,
        evidence_status=bundle.evidence_status,  # type: ignore[arg-type]
        metrics=IssueMetricsSchema(
            affected_customers=bundle.affected_customers,
            total_active_customers=bundle.total_active_customers,
            affected_devices=bundle.affected_devices,
            total_deployed_devices=bundle.total_deployed_devices,
            reconnect_rate=bundle.reconnect_rate,
            firmware_issue_rate=bundle.firmware_issue_rate,
            evidence_coverage=bundle.evidence_coverage,
            low_sample_warning=bundle.low_sample_warning,
            metric_version=bundle.metric_version,
        ),
        first_seen_at=issue.first_seen_at,
        last_seen_at=issue.last_seen_at,
    )


class ReadInsightsService:
    """Deterministic read-only query service for M3 endpoints."""

    @staticmethod
    def list_issues(
        db: Session,
        search: str | None = None,
        status: str | None = None,
        severity: str | None = None,
        firmware_version: str | None = None,
        hardware_model: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> IssueListResponse:
        win_start, win_end = _resolve_window(start_date, end_date)
        freshness = _compute_data_freshness(db)

        stmt = (
            select(Issue, HardwareModel.model_code)
            .join(HardwareModel, Issue.hardware_model_id == HardwareModel.id)
        )

        if search and search.strip():
            pattern = f"%{search.strip()}%"
            stmt = stmt.where(
                or_(
                    Issue.id.ilike(pattern),
                    Issue.title.ilike(pattern),
                    Issue.summary.ilike(pattern),
                    Issue.primary_symptom.ilike(pattern),
                )
            )
        if status:
            stmt = stmt.where(Issue.status == status)
        if severity:
            stmt = stmt.where(Issue.severity == severity)
        if hardware_model:
            stmt = stmt.where(HardwareModel.model_code == hardware_model)
        if firmware_version:
            ticket_issue_ids = (
                select(func.distinct(SupportTicket.issue_id))
                .join(FirmwareRelease, SupportTicket.firmware_release_id == FirmwareRelease.id)
                .where(
                    FirmwareRelease.version == firmware_version,
                    SupportTicket.is_duplicate.is_(False),
                )
            )
            stmt = stmt.where(
                or_(
                    Issue.suspected_firmware_version == firmware_version,
                    Issue.id.in_(ticket_issue_ids),
                )
            )

        rows = db.execute(stmt).all()
        rows.sort(key=lambda r: (_SEVERITY_ORDER.get(r[0].severity, 99), r[0].id))

        items = [
            _to_issue_summary(db, issue, model_code, win_start, win_end)
            for issue, model_code in rows
        ]

        return IssueListResponse(
            time_window=TimeWindow(start_date=win_start, end_date=win_end),
            data_freshness=freshness,
            metric_version=METRIC_VERSION,
            items=items,
            total=len(items),
        )

    @staticmethod
    def get_issue_detail(
        db: Session,
        issue_id: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> IssueDetailResponse:
        win_start, win_end = _resolve_window(start_date, end_date)
        freshness = _compute_data_freshness(db)

        row = db.execute(
            select(Issue, HardwareModel.model_code)
            .join(HardwareModel, Issue.hardware_model_id == HardwareModel.id)
            .where(Issue.id == issue_id)
        ).one_or_none()
        if row is None:
            raise ResourceNotFoundError(f"Issue '{issue_id}' not found")

        issue, model_code = row
        summary_dto = _to_issue_summary(db, issue, model_code, win_start, win_end)

        ev_rows = (
            db.execute(
                select(IssueEvidence)
                .where(IssueEvidence.issue_id == issue_id)
                .order_by(IssueEvidence.id.asc())
            )
            .scalars()
            .all()
        )
        evidences = [to_evidence_schema(db, ev) for ev in ev_rows]

        act_rows = (
            db.execute(
                select(ActionRecommendation)
                .where(ActionRecommendation.issue_id == issue_id)
                .order_by(ActionRecommendation.id.asc())
            )
            .scalars()
            .all()
        )
        actions = [to_action_schema(act) for act in act_rows]

        return IssueDetailResponse(
            time_window=TimeWindow(start_date=win_start, end_date=win_end),
            data_freshness=freshness,
            metric_version=METRIC_VERSION,
            issue=summary_dto,
            summary=issue.summary,
            evidences=evidences,
            actions=actions,
        )

    @staticmethod
    def list_customers(
        db: Session,
        issue_id: str | None = None,
        tier: str | None = None,
        region: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> CustomerListResponse:
        win_start, win_end = _resolve_window(start_date, end_date)
        freshness = _compute_data_freshness(db)
        start_dt = datetime.combine(win_start, time.min, tzinfo=timezone.utc)
        end_dt = datetime.combine(win_end, time.max, tzinfo=timezone.utc)

        if issue_id:
            issue_exists = db.execute(select(Issue.id).where(Issue.id == issue_id)).scalar_one_or_none()
            if issue_exists is None:
                raise ResourceNotFoundError(f"Issue '{issue_id}' not found")

        cust_stmt = select(Customer).order_by(Customer.customer_code.asc())
        if tier:
            cust_stmt = cust_stmt.where(Customer.tier == tier)
        if region:
            cust_stmt = cust_stmt.where(Customer.region == region)
        customers = db.execute(cust_stmt).scalars().all()

        ticket_stmt = (
            select(
                SupportTicket.customer_id,
                func.count(func.distinct(SupportTicket.device_id)).label("affected_devices"),
                func.count(SupportTicket.id).label("deduplicated_ticket_count"),
            )
            .where(
                SupportTicket.is_duplicate.is_(False),
                SupportTicket.reported_at >= start_dt,
                SupportTicket.reported_at <= end_dt,
            )
            .group_by(SupportTicket.customer_id)
        )
        if issue_id:
            ticket_stmt = ticket_stmt.where(SupportTicket.issue_id == issue_id)

        ticket_agg = {
            row.customer_id: (int(row.affected_devices), int(row.deduplicated_ticket_count))
            for row in db.execute(ticket_stmt).all()
        }

        items: list[CustomerImpactItemSchema] = []
        for cust in customers:
            affected_devs, dedup_tickets = ticket_agg.get(cust.id, (0, 0))
            if issue_id and dedup_tickets == 0:
                continue
            rec = MetricService.reconnect_rate(
                db,
                start_date=win_start,
                end_date=win_end,
                customer_id=cust.id,
            )
            items.append(
                CustomerImpactItemSchema(
                    id=cust.id,
                    customer_code=cust.customer_code,
                    name=cust.name,
                    tier=cust.tier,  # type: ignore[arg-type]
                    region=cust.region,
                    active_device_count=cust.active_device_count,
                    affected_devices=affected_devs,
                    deduplicated_ticket_count=dedup_tickets,
                    reconnect_rate=rec.reconnect_rate,
                )
            )

        items.sort(key=lambda c: (-c.affected_devices, c.customer_code))

        return CustomerListResponse(
            time_window=TimeWindow(start_date=win_start, end_date=win_end),
            data_freshness=freshness,
            metric_version=METRIC_VERSION,
            items=items,
            total=len(items),
        )

    @staticmethod
    def list_releases(
        db: Session,
        issue_id: str | None = None,
        hardware_model: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> ReleaseListResponse:
        win_start, win_end = _resolve_window(start_date, end_date)
        freshness = _compute_data_freshness(db)

        if issue_id:
            issue_exists = db.execute(select(Issue.id).where(Issue.id == issue_id)).scalar_one_or_none()
            if issue_exists is None:
                raise ResourceNotFoundError(f"Issue '{issue_id}' not found")

        stmt = (
            select(FirmwareRelease, HardwareModel.model_code)
            .join(HardwareModel, FirmwareRelease.hardware_model_id == HardwareModel.id)
            .order_by(FirmwareRelease.release_date.desc(), FirmwareRelease.version.desc())
        )
        if hardware_model:
            stmt = stmt.where(HardwareModel.model_code == hardware_model)

        rows = db.execute(stmt).all()
        items: list[ReleaseMetricItemSchema] = []
        for rel, model_code in rows:
            fw_metric = MetricService.firmware_issue_rate(
                db,
                firmware_version=rel.version,
                issue_id=issue_id,
                start_date=win_start,
                end_date=win_end,
            )
            rec_metric = MetricService.reconnect_rate(
                db,
                start_date=win_start,
                end_date=win_end,
                firmware_version=rel.version,
            )
            items.append(
                ReleaseMetricItemSchema(
                    id=rel.id,
                    version=rel.version,
                    hardware_model_code=model_code,
                    release_date=rel.release_date,
                    status=rel.status,  # type: ignore[arg-type]
                    changelog_summary=rel.changelog_summary,
                    deployed_device_count=fw_metric.deployed_device_count,
                    affected_devices=fw_metric.affected_devices,
                    firmware_issue_rate=fw_metric.firmware_issue_rate,
                    reconnect_rate=rec_metric.reconnect_rate,
                    low_sample_warning=fw_metric.low_sample_warning,
                )
            )

        return ReleaseListResponse(
            time_window=TimeWindow(start_date=win_start, end_date=win_end),
            data_freshness=freshness,
            metric_version=METRIC_VERSION,
            items=items,
            total=len(items),
        )
