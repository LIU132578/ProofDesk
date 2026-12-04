from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, time, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Customer,
    Device,
    FirmwareRelease,
    HardwareModel,
    Issue,
    IssueEvidence,
    SupportTicket,
    TelemetryAggregate,
)

METRIC_VERSION = "v1.0.0"
STANDARD_EVIDENCE_DIMENSIONS: tuple[str, ...] = (
    "ticket",
    "telemetry",
    "firmware_diff",
    "kb_article_or_lab_repro",
)


def _date_bounds(
    start_date: date | None,
    end_date: date | None,
) -> tuple[datetime | None, datetime | None]:
    if start_date is not None and end_date is not None and start_date > end_date:
        raise ValueError("start_date cannot be greater than end_date")
    start_dt = (
        datetime.combine(start_date, time.min, tzinfo=timezone.utc)
        if start_date is not None
        else None
    )
    end_dt = (
        datetime.combine(end_date, time.max, tzinfo=timezone.utc)
        if end_date is not None
        else None
    )
    return start_dt, end_dt


@dataclass(frozen=True)
class AffectedCustomersMetric:
    issue_id: str
    affected_customers: int
    total_active_customers: int
    metric_version: str = METRIC_VERSION


@dataclass(frozen=True)
class AffectedDevicesMetric:
    issue_id: str
    affected_devices: int
    total_deployed_devices: int
    metric_version: str = METRIC_VERSION


@dataclass(frozen=True)
class ReconnectRateMetric:
    reconnect_rate: float | None
    reconnect_successes: int
    reconnect_attempts: int
    denominator_zero: bool
    metric_version: str = METRIC_VERSION


@dataclass(frozen=True)
class FirmwareIssueRateMetric:
    firmware_version: str
    affected_devices: int
    deployed_device_count: int
    firmware_issue_rate: float | None
    denominator_zero: bool
    low_sample_warning: bool
    metric_version: str = METRIC_VERSION


@dataclass(frozen=True)
class EvidenceCoverageMetric:
    issue_id: str
    evidence_coverage: float
    evidence_status: str
    covered_dimensions: list[str]
    missing_dimensions: list[str]
    metric_version: str = METRIC_VERSION


@dataclass(frozen=True)
class IssueMetricsBundle:
    issue_id: str
    affected_customers: int
    total_active_customers: int
    affected_devices: int
    total_deployed_devices: int
    reconnect_rate: float | None
    firmware_issue_rate: float | None
    evidence_coverage: float
    evidence_status: str
    low_sample_warning: bool
    metric_version: str = METRIC_VERSION


class MetricService:
    """Deterministic PostgreSQL-backed metric calculator (metric_version=v1.0.0)."""

    @staticmethod
    def affected_customers(
        db: Session,
        issue_id: str,
        start_date: date | None = None,
        end_date: date | None = None,
        tier: str | None = None,
    ) -> AffectedCustomersMetric:
        start_dt, end_dt = _date_bounds(start_date, end_date)

        stmt = (
            select(func.count(func.distinct(SupportTicket.customer_id)))
            .join(Customer, SupportTicket.customer_id == Customer.id)
            .where(
                SupportTicket.issue_id == issue_id,
                SupportTicket.is_duplicate.is_(False),
            )
        )
        if start_dt is not None:
            stmt = stmt.where(SupportTicket.reported_at >= start_dt)
        if end_dt is not None:
            stmt = stmt.where(SupportTicket.reported_at <= end_dt)
        if tier is not None:
            stmt = stmt.where(Customer.tier == tier)

        affected = int(db.execute(stmt).scalar_one() or 0)

        denom_stmt = select(func.count(Customer.id))
        if tier is not None:
            denom_stmt = denom_stmt.where(Customer.tier == tier)
        total_customers = int(db.execute(denom_stmt).scalar_one() or 0)

        return AffectedCustomersMetric(
            issue_id=issue_id,
            affected_customers=affected,
            total_active_customers=total_customers,
        )

    @staticmethod
    def affected_devices(
        db: Session,
        issue_id: str,
        start_date: date | None = None,
        end_date: date | None = None,
        firmware_version: str | None = None,
        tier: str | None = None,
    ) -> AffectedDevicesMetric:
        start_dt, end_dt = _date_bounds(start_date, end_date)

        stmt = (
            select(func.count(func.distinct(SupportTicket.device_id)))
            .join(Customer, SupportTicket.customer_id == Customer.id)
            .join(FirmwareRelease, SupportTicket.firmware_release_id == FirmwareRelease.id)
            .where(
                SupportTicket.issue_id == issue_id,
                SupportTicket.is_duplicate.is_(False),
            )
        )
        if start_dt is not None:
            stmt = stmt.where(SupportTicket.reported_at >= start_dt)
        if end_dt is not None:
            stmt = stmt.where(SupportTicket.reported_at <= end_dt)
        if firmware_version is not None:
            stmt = stmt.where(FirmwareRelease.version == firmware_version)
        if tier is not None:
            stmt = stmt.where(Customer.tier == tier)

        affected = int(db.execute(stmt).scalar_one() or 0)

        denom_stmt = (
            select(func.count(Device.id))
            .join(Customer, Device.customer_id == Customer.id)
            .join(FirmwareRelease, Device.firmware_release_id == FirmwareRelease.id)
        )
        if firmware_version is not None:
            denom_stmt = denom_stmt.where(FirmwareRelease.version == firmware_version)
        if tier is not None:
            denom_stmt = denom_stmt.where(Customer.tier == tier)
        total_devices = int(db.execute(denom_stmt).scalar_one() or 0)

        return AffectedDevicesMetric(
            issue_id=issue_id,
            affected_devices=affected,
            total_deployed_devices=total_devices,
        )

    @staticmethod
    def reconnect_rate(
        db: Session,
        start_date: date | None = None,
        end_date: date | None = None,
        firmware_version: str | None = None,
        hardware_model_code: str | None = None,
        customer_id: str | None = None,
        issue_id: str | None = None,
    ) -> ReconnectRateMetric:
        start_dt, end_dt = _date_bounds(start_date, end_date)

        stmt = select(
            func.coalesce(func.sum(TelemetryAggregate.reconnect_successes), 0),
            func.coalesce(func.sum(TelemetryAggregate.reconnect_attempts), 0),
        )
        if firmware_version is not None:
            stmt = stmt.join(
                FirmwareRelease,
                TelemetryAggregate.firmware_release_id == FirmwareRelease.id,
            ).where(FirmwareRelease.version == firmware_version)
        if hardware_model_code is not None:
            stmt = stmt.join(
                HardwareModel,
                TelemetryAggregate.hardware_model_id == HardwareModel.id,
            ).where(HardwareModel.model_code == hardware_model_code)
        if customer_id is not None:
            stmt = stmt.where(TelemetryAggregate.customer_id == customer_id)
        if start_date is not None:
            stmt = stmt.where(TelemetryAggregate.week_start >= start_date)
        if end_date is not None:
            stmt = stmt.where(TelemetryAggregate.week_start <= end_date)

        if issue_id is not None:
            ticket_device_subq = select(func.distinct(SupportTicket.device_id)).where(
                SupportTicket.issue_id == issue_id,
                SupportTicket.is_duplicate.is_(False),
            )
            if start_dt is not None:
                ticket_device_subq = ticket_device_subq.where(SupportTicket.reported_at >= start_dt)
            if end_dt is not None:
                ticket_device_subq = ticket_device_subq.where(SupportTicket.reported_at <= end_dt)
            stmt = stmt.where(TelemetryAggregate.device_id.in_(ticket_device_subq))

        successes, attempts = db.execute(stmt).one()
        successes_int = int(successes or 0)
        attempts_int = int(attempts or 0)

        if attempts_int == 0:
            return ReconnectRateMetric(
                reconnect_rate=None,
                reconnect_successes=0,
                reconnect_attempts=0,
                denominator_zero=True,
            )

        return ReconnectRateMetric(
            reconnect_rate=round(successes_int / attempts_int, 4),
            reconnect_successes=successes_int,
            reconnect_attempts=attempts_int,
            denominator_zero=False,
        )

    @staticmethod
    def firmware_issue_rate(
        db: Session,
        firmware_version: str,
        issue_id: str | None = None,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> FirmwareIssueRateMetric:
        start_dt, end_dt = _date_bounds(start_date, end_date)
        release = db.execute(
            select(FirmwareRelease).where(FirmwareRelease.version == firmware_version)
        ).scalar_one_or_none()
        if release is None:
            raise ValueError(f"Unknown firmware_version: {firmware_version}")

        stmt = select(func.count(func.distinct(SupportTicket.device_id))).where(
            SupportTicket.firmware_release_id == release.id,
            SupportTicket.is_duplicate.is_(False),
        )
        if issue_id is not None:
            stmt = stmt.where(SupportTicket.issue_id == issue_id)
        if start_dt is not None:
            stmt = stmt.where(SupportTicket.reported_at >= start_dt)
        if end_dt is not None:
            stmt = stmt.where(SupportTicket.reported_at <= end_dt)

        affected = int(db.execute(stmt).scalar_one() or 0)
        deployed = int(release.deployed_device_count)

        if deployed == 0:
            return FirmwareIssueRateMetric(
                firmware_version=firmware_version,
                affected_devices=affected,
                deployed_device_count=0,
                firmware_issue_rate=None,
                denominator_zero=True,
                low_sample_warning=True,
            )

        return FirmwareIssueRateMetric(
            firmware_version=firmware_version,
            affected_devices=affected,
            deployed_device_count=deployed,
            firmware_issue_rate=round(affected / deployed, 4),
            denominator_zero=False,
            low_sample_warning=deployed < 10,
        )

    @staticmethod
    def evidence_coverage(db: Session, issue_id: str) -> EvidenceCoverageMetric:
        raw_types = db.execute(
            select(func.distinct(IssueEvidence.evidence_type)).where(
                IssueEvidence.issue_id == issue_id
            )
        ).scalars().all()

        mapped: set[str] = set()
        for ev_type in raw_types:
            if ev_type in ("kb_article", "lab_repro"):
                mapped.add("kb_article_or_lab_repro")
            elif ev_type in ("ticket", "telemetry", "firmware_diff"):
                mapped.add(ev_type)

        covered = [dim for dim in STANDARD_EVIDENCE_DIMENSIONS if dim in mapped]
        missing = [dim for dim in STANDARD_EVIDENCE_DIMENSIONS if dim not in mapped]
        coverage = round(len(covered) / len(STANDARD_EVIDENCE_DIMENSIONS), 2)

        if coverage < 0.50:
            status = "insufficient"
        elif coverage < 0.75:
            status = "partial"
        else:
            status = "sufficient"

        return EvidenceCoverageMetric(
            issue_id=issue_id,
            evidence_coverage=coverage,
            evidence_status=status,
            covered_dimensions=covered,
            missing_dimensions=missing,
        )

    @classmethod
    def issue_metrics_bundle(
        cls,
        db: Session,
        issue_id: str,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> IssueMetricsBundle:
        issue = db.execute(select(Issue).where(Issue.id == issue_id)).scalar_one_or_none()
        if issue is None:
            raise ValueError(f"Unknown issue_id: {issue_id}")

        cust_m = cls.affected_customers(db, issue_id=issue_id, start_date=start_date, end_date=end_date)
        dev_m = cls.affected_devices(db, issue_id=issue_id, start_date=start_date, end_date=end_date)
        rec_m = cls.reconnect_rate(
            db,
            issue_id=issue_id,
            start_date=start_date,
            end_date=end_date,
        )
        ev_m = cls.evidence_coverage(db, issue_id=issue_id)

        fw_rate: float | None = None
        low_sample = False
        if issue.suspected_firmware_version:
            fw_m = cls.firmware_issue_rate(
                db,
                firmware_version=issue.suspected_firmware_version,
                issue_id=issue_id,
                start_date=start_date,
                end_date=end_date,
            )
            fw_rate = fw_m.firmware_issue_rate
            low_sample = fw_m.low_sample_warning

        return IssueMetricsBundle(
            issue_id=issue_id,
            affected_customers=cust_m.affected_customers,
            total_active_customers=cust_m.total_active_customers,
            affected_devices=dev_m.affected_devices,
            total_deployed_devices=dev_m.total_deployed_devices,
            reconnect_rate=rec_m.reconnect_rate,
            firmware_issue_rate=fw_rate,
            evidence_coverage=ev_m.evidence_coverage,
            evidence_status=ev_m.evidence_status,
            low_sample_warning=low_sample,
        )
