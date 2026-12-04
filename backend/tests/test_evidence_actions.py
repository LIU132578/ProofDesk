from collections.abc import Generator
from datetime import datetime, timezone
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import get_db
from app.main import create_app
from app.models import ActionRecommendation, AuditLog, Base, IssueEvidence
from app.scripts.seed import DEFAULT_SEED, reset_and_seed_database


@pytest.fixture()
def m4_env() -> Generator[tuple[TestClient, sessionmaker], None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    Base.metadata.create_all(engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    with TestingSession() as seed_db:
        reset_and_seed_database(seed_db, seed=DEFAULT_SEED)

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, TestingSession
    app.dependency_overrides.clear()
    engine.dispose()


def test_evidence_list_and_source_ref_resolution(m4_env: tuple[TestClient, sessionmaker]) -> None:
    client, _ = m4_env
    res = client.get("/api/v1/issues/ISS-001/evidence")
    assert res.status_code == 200
    body = res.json()
    assert body["issue_id"] == "ISS-001"
    assert body["evidence_coverage"] == 1.0
    assert body["evidence_status"] == "sufficient"
    assert body["missing_dimensions"] == []
    assert len(body["items"]) == 5

    ticket_ev = next(e for e in body["items"] if e["evidence_type"] == "ticket")
    resolved = ticket_ev["metadata_json"]["resolved_source"]
    assert resolved["resolvable"] is True
    assert resolved["ticket_no"].startswith("TKT-2026-")
    assert resolved["customer_code"].startswith("CUST-")
    assert resolved["device_sn"].startswith("SN-")

    # Filter by evidence_type
    filtered = client.get("/api/v1/issues/ISS-001/evidence", params={"evidence_type": "firmware_diff"})
    assert filtered.status_code == 200
    assert len(filtered.json()["items"]) == 1
    assert filtered.json()["items"][0]["source_ref"] == "firmware:fw-2.4.0#diff-mqtt"


def test_blocks_action_without_resolvable_evidence(m4_env: tuple[TestClient, sessionmaker]) -> None:
    client, TestingSession = m4_env

    # ACT-008 has empty required_evidence_ids -> must be blocked with 422
    res_empty = client.post(
        "/api/v1/issues/ISS-005/actions/ACT-008/decision",
        json={
            "decision": "accepted",
            "actor": "张工",
            "reason": "尝试在没有证据的情况下强行确认高风险通知",
            "second_confirmed": True,
        },
    )
    assert res_empty.status_code == 422
    assert res_empty.json()["code"] == "MISSING_EVIDENCE"

    # Inject an evidence with unresolvable source_ref and an action referencing it -> blocked 422
    with TestingSession() as db:
        db.add(
            IssueEvidence(
                id="EVD-BAD",
                issue_id="ISS-001",
                evidence_type="kb_article",
                source_ref="invalid_ref_without_colon",
                title="损坏引用",
                excerpt="无效格式",
                strength="weak",
                verified_at=datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc),
                metadata_json={},
            )
        )
        db.add(
            ActionRecommendation(
                id="ACT-BAD",
                issue_id="ISS-001",
                action_type="escalate_rd",
                title="关联无效引用的行动",
                description="测试不可解析引用拦截",
                risk_level="low",
                status="proposed",
                required_evidence_ids=["EVD-BAD"],
                second_confirmed=False,
            )
        )
        db.commit()

    res_bad_ref = client.post(
        "/api/v1/issues/ISS-001/actions/ACT-BAD/decision",
        json={
            "decision": "accepted",
            "actor": "张工",
            "reason": "尝试使用无效 source_ref 确认行动",
            "second_confirmed": False,
        },
    )
    assert res_bad_ref.status_code == 422
    assert res_bad_ref.json()["code"] == "UNRESOLVABLE_SOURCE_REF"


def test_high_risk_action_requires_second_confirmation_and_audits(
    m4_env: tuple[TestClient, sessionmaker],
) -> None:
    client, TestingSession = m4_env

    # Without second_confirmed=True, high-risk ACT-002 cannot become accepted
    blocked = client.post(
        "/api/v1/issues/ISS-001/actions/ACT-002/decision",
        json={
            "decision": "accepted",
            "actor": "张工",
            "reason": "核对证据后准备发送客户风险提醒",
            "second_confirmed": False,
        },
    )
    assert blocked.status_code == 422
    assert blocked.json()["code"] == "SECOND_CONFIRMATION_REQUIRED"

    # With second_confirmed=True, ACT-002 persists actor/timestamp/reason and audit log
    approved = client.post(
        "/api/v1/issues/ISS-001/actions/ACT-002/decision",
        json={
            "decision": "accepted",
            "actor": "张工",
            "reason": "已核对 14 家客户工单及 fw-2.4.0 遥测对比，批准生成待发通知草稿",
            "second_confirmed": True,
        },
    )
    assert approved.status_code == 200
    body = approved.json()
    assert body["status"] == "accepted"
    assert body["second_confirmed"] is True
    assert body["decided_by"] == "张工"
    assert body["decided_at"] is not None
    assert "14 家客户" in body["decision_reason"]

    # Rejecting ACT-003 persists reason
    rejected = client.post(
        "/api/v1/issues/ISS-001/actions/ACT-003/decision",
        json={
            "decision": "rejected",
            "actor": "张工",
            "reason": "先等待实验室复现与灰度 fw-2.4.1-rc1 扩大验证后再决定回滚",
            "second_confirmed": False,
        },
    )
    assert rejected.status_code == 200
    assert rejected.json()["status"] == "rejected"
    assert rejected.json()["second_confirmed"] is False

    # Verify AuditLog entries persisted
    with TestingSession() as db:
        logs = db.execute(select(AuditLog)).scalars().all()
        assert len(logs) == 2
        assert {log_row.resource_id for log_row in logs} == {"ACT-002", "ACT-003"}


def test_needs_more_evidence_and_role_403_and_summary_draft(
    m4_env: tuple[TestClient, sessionmaker],
) -> None:
    client, _ = m4_env

    # Unauthorized role (reviewer) cannot decide actions
    denied = client.post(
        "/api/v1/issues/ISS-002/actions/ACT-004/decision",
        headers={"X-Demo-Role": "reviewer"},
        json={
            "decision": "needs_more_evidence",
            "actor": "质量复核员",
            "reason": "当前缺少固件差异证据需要补充",
            "second_confirmed": False,
        },
    )
    assert denied.status_code == 403

    # Mark ISS-002 action as needs_more_evidence -> issue transitions to needs_more_evidence
    need_more = client.post(
        "/api/v1/issues/ISS-002/actions/ACT-004/decision",
        json={
            "decision": "needs_more_evidence",
            "actor": "李工",
            "reason": "缺少固件变更差异与实验室抓包日志，需先补采",
            "second_confirmed": False,
        },
    )
    assert need_more.status_code == 200
    assert need_more.json()["status"] == "needs_more_evidence"

    issue_detail = client.get("/api/v1/issues/ISS-002")
    assert issue_detail.status_code == 200
    assert issue_detail.json()["issue"]["status"] == "needs_more_evidence"

    # End-to-end summary draft on ISS-001: never auto-submits
    draft_res = client.post("/api/v1/issues/ISS-001/summary-draft")
    assert draft_res.status_code == 200
    draft = draft_res.json()
    assert draft["issue_id"] == "ISS-001"
    assert draft["auto_submitted"] is False
    assert len(draft["cited_source_refs"]) == 5
    assert "受影响客户（去重）：14 / 30" in draft["draft_text"]
    assert "auto_submitted=false" in draft["draft_text"]
