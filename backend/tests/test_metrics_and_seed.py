from datetime import date
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.models import (
    Base,
    FirmwareRelease,
    SupportTicket,
    TelemetryAggregate,
)
from app.scripts.seed import (
    DEFAULT_SEED,
    build_incident_key,
    generate_seed_dataset,
    reset_and_seed_database,
)
from app.services.metrics import METRIC_VERSION, MetricService


@pytest.fixture()
def seeded_db() -> Session:
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = TestingSession()
    try:
        reset_and_seed_database(db, seed=DEFAULT_SEED)
        yield db
    finally:
        db.close()
        engine.dispose()


def test_seed_dataset_repeatability_and_minimum_counts() -> None:
    first = generate_seed_dataset(DEFAULT_SEED)
    second = generate_seed_dataset(DEFAULT_SEED)
    assert first == second

    counts = first.summary_counts()
    assert counts["hardware_models"] >= 3
    assert counts["customers"] >= 30
    assert counts["devices"] >= 300
    assert counts["firmware_releases"] >= 5
    assert counts["support_tickets"] >= 500
    assert counts["telemetry_aggregates"] == 12 * 300
    assert counts["issues"] >= 8
    assert counts["duplicate_tickets"] > 0


def test_db_seed_twice_produces_identical_metrics(seeded_db: Session) -> None:
    bundle_1 = MetricService.issue_metrics_bundle(seeded_db, "ISS-001")
    reset_and_seed_database(seeded_db, seed=DEFAULT_SEED)
    bundle_2 = MetricService.issue_metrics_bundle(seeded_db, "ISS-001")
    assert bundle_1 == bundle_2
    assert bundle_1.metric_version == METRIC_VERSION


def test_incident_key_dedup_prevents_double_counting(seeded_db: Session) -> None:
    before_cust = MetricService.affected_customers(seeded_db, "ISS-001")
    before_dev = MetricService.affected_devices(seeded_db, "ISS-001")

    existing = seeded_db.execute(
        select(SupportTicket).where(
            SupportTicket.issue_id == "ISS-001",
            SupportTicket.is_duplicate.is_(False),
        )
    ).scalars().first()
    assert existing is not None

    dup_ticket = SupportTicket(
        id="tkt-extra-dup",
        ticket_no="TKT-2026-9999",
        incident_key=build_incident_key(
            existing.customer_id,
            existing.device_id,
            existing.issue_id,
            existing.reported_at,
        ),
        is_duplicate=True,
        customer_id=existing.customer_id,
        device_id=existing.device_id,
        issue_id=existing.issue_id,
        firmware_release_id=existing.firmware_release_id,
        reported_at=existing.reported_at,
        severity=existing.severity,
        symptom_text="人工注入重复工单验证去重",
        status="triaged",
    )
    seeded_db.add(dup_ticket)
    seeded_db.commit()

    after_cust = MetricService.affected_customers(seeded_db, "ISS-001")
    after_dev = MetricService.affected_devices(seeded_db, "ISS-001")
    assert after_cust == before_cust
    assert after_dev == before_dev


# --- Metric 1: affected_customers (1 normal + 2 boundary cases) ---

def test_affected_customers_normal_and_boundaries(seeded_db: Session) -> None:
    # Normal: matches raw SQL distinct customer_id on non-duplicate tickets
    m = MetricService.affected_customers(seeded_db, "ISS-001")
    raw_count = seeded_db.execute(
        select(func.count(func.distinct(SupportTicket.customer_id))).where(
            SupportTicket.issue_id == "ISS-001",
            SupportTicket.is_duplicate.is_(False),
        )
    ).scalar_one()
    assert m.affected_customers == raw_count > 0
    assert m.total_active_customers == 30
    assert m.metric_version == METRIC_VERSION

    # Boundary 1: future empty window returns 0
    empty_m = MetricService.affected_customers(
        seeded_db, "ISS-001", start_date=date(2027, 1, 1), end_date=date(2027, 1, 31)
    )
    assert empty_m.affected_customers == 0
    assert empty_m.total_active_customers == 30

    # Boundary 2: inverted date range raises ValueError
    with pytest.raises(ValueError):
        MetricService.affected_customers(
            seeded_db, "ISS-001", start_date=date(2026, 12, 10), end_date=date(2026, 11, 1)
        )


# --- Metric 2: affected_devices (1 normal + 2 boundary cases) ---

def test_affected_devices_normal_and_boundaries(seeded_db: Session) -> None:
    # Normal: matches raw SQL distinct device_id on non-duplicate tickets
    m = MetricService.affected_devices(seeded_db, "ISS-001")
    raw_count = seeded_db.execute(
        select(func.count(func.distinct(SupportTicket.device_id))).where(
            SupportTicket.issue_id == "ISS-001",
            SupportTicket.is_duplicate.is_(False),
        )
    ).scalar_one()
    assert m.affected_devices == raw_count > 0
    assert m.total_deployed_devices == 300

    # Boundary 1: canary fw-2.4.1-rc1 has 0 affected devices and 6 deployed devices
    canary_m = MetricService.affected_devices(seeded_db, "ISS-001", firmware_version="fw-2.4.1-rc1")
    assert canary_m.affected_devices == 0
    assert canary_m.total_deployed_devices == 6

    # Boundary 2: unknown issue_id returns 0 without crashing
    unknown_m = MetricService.affected_devices(seeded_db, "ISS-999")
    assert unknown_m.affected_devices == 0


# --- Metric 3: reconnect_rate (1 normal + 2 boundary cases) ---

def test_reconnect_rate_normal_and_boundaries(seeded_db: Session) -> None:
    # Normal: fw-2.4.0 degrades below stable fw-2.3.1 in Nov 2026
    r_240 = MetricService.reconnect_rate(
        seeded_db,
        start_date=date(2026, 11, 1),
        end_date=date(2026, 12, 1),
        firmware_version="fw-2.4.0",
    )
    r_231 = MetricService.reconnect_rate(
        seeded_db,
        start_date=date(2026, 11, 1),
        end_date=date(2026, 12, 1),
        firmware_version="fw-2.3.1",
    )
    assert r_240.reconnect_rate is not None
    assert r_231.reconnect_rate is not None
    assert r_240.denominator_zero is False
    assert r_240.reconnect_rate < r_231.reconnect_rate

    # Boundary 1: future window with 0 reconnect_attempts must return None (NOT 0.0)
    r_empty = MetricService.reconnect_rate(
        seeded_db, start_date=date(2027, 1, 1), end_date=date(2027, 1, 31), issue_id="ISS-001"
    )
    assert r_empty.reconnect_rate is None
    assert r_empty.reconnect_attempts == 0
    assert r_empty.denominator_zero is True

    # Boundary 2: zero-attempt rows explicitly injected for a synthetic release still return None
    seeded_db.add(
        FirmwareRelease(
            id="rel-fw-zero",
            version="fw-0.0.0-zero",
            hardware_model_id="hm-gw400",
            release_date=date(2026, 11, 1),
            status="canary",
            changelog_summary="zero telemetry attempts test",
            deployed_device_count=1,
        )
    )
    seeded_db.add(
        TelemetryAggregate(
            id="tel-zero-001",
            week_start=date(2026, 11, 30),
            device_id="dev-0001",
            customer_id="cust-001",
            firmware_release_id="rel-fw-zero",
            hardware_model_id="hm-gw400",
            disconnect_count=0,
            reconnect_attempts=0,
            reconnect_successes=0,
            uptime_pct=100,
            avg_rssi_dbm=-60,
        )
    )
    seeded_db.commit()
    r_zero = MetricService.reconnect_rate(seeded_db, firmware_version="fw-0.0.0-zero")
    assert r_zero.reconnect_rate is None
    assert r_zero.denominator_zero is True


# --- Metric 4: firmware_issue_rate (1 normal + 2 boundary cases) ---

def test_firmware_issue_rate_normal_and_boundaries(seeded_db: Session) -> None:
    # Normal: fw-2.4.0 vs fw-2.3.1 on ISS-001
    rate_240 = MetricService.firmware_issue_rate(seeded_db, "fw-2.4.0", issue_id="ISS-001")
    rate_231 = MetricService.firmware_issue_rate(seeded_db, "fw-2.3.1", issue_id="ISS-001")
    assert rate_240.firmware_issue_rate is not None
    assert rate_231.firmware_issue_rate is not None
    assert rate_240.low_sample_warning is False
    assert rate_240.firmware_issue_rate > rate_231.firmware_issue_rate

    # Boundary 1: canary fw-2.4.1-rc1 (<10 deployed devices) triggers low_sample_warning=True
    rate_canary = MetricService.firmware_issue_rate(seeded_db, "fw-2.4.1-rc1", issue_id="ISS-001")
    assert rate_canary.deployed_device_count == 6
    assert rate_canary.low_sample_warning is True
    assert rate_canary.firmware_issue_rate == 0.0

    # Boundary 2: deployed_device_count == 0 returns None + denominator_zero=True; unknown version raises
    seeded_db.add(
        FirmwareRelease(
            id="rel-fw-empty",
            version="fw-0.0.0-empty",
            hardware_model_id="hm-gw400",
            release_date=date(2026, 11, 1),
            status="canary",
            changelog_summary="empty release",
            deployed_device_count=0,
        )
    )
    seeded_db.commit()
    rate_empty = MetricService.firmware_issue_rate(seeded_db, "fw-0.0.0-empty")
    assert rate_empty.firmware_issue_rate is None
    assert rate_empty.denominator_zero is True
    assert rate_empty.low_sample_warning is True

    with pytest.raises(ValueError):
        MetricService.firmware_issue_rate(seeded_db, "fw-nonexistent")


# --- Metric 5: evidence_coverage (1 normal + 2 boundary cases) ---

def test_evidence_coverage_normal_and_boundaries(seeded_db: Session) -> None:
    # Normal: ISS-001 has all 4 standard dimensions -> 1.00 sufficient
    cov_1 = MetricService.evidence_coverage(seeded_db, "ISS-001")
    assert cov_1.evidence_coverage == 1.0
    assert cov_1.evidence_status == "sufficient"
    assert cov_1.missing_dimensions == []

    # Boundary 1: ISS-005 has only ticket -> 0.25 insufficient
    cov_5 = MetricService.evidence_coverage(seeded_db, "ISS-005")
    assert cov_5.evidence_coverage == 0.25
    assert cov_5.evidence_status == "insufficient"
    assert cov_5.covered_dimensions == ["ticket"]
    assert set(cov_5.missing_dimensions) == {"telemetry", "firmware_diff", "kb_article_or_lab_repro"}

    # Boundary 2: issue with 0 evidence rows -> 0.00 insufficient (never errors)
    cov_none = MetricService.evidence_coverage(seeded_db, "ISS-NO-EVIDENCE")
    assert cov_none.evidence_coverage == 0.0
    assert cov_none.evidence_status == "insufficient"
    assert len(cov_none.missing_dimensions) == 4
