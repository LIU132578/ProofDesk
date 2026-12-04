from collections.abc import Generator
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import Settings, normalize_database_url
from app.core.db import get_db
from app.core.security import sanitize_payload, sanitize_text
from app.main import create_app
from app.models import Base
from app.scripts.seed import DEFAULT_SEED, reset_and_seed_database
from app.services.llm_client import LLMTurnResponse, ToolCallRequest


class _FakeLiveTokenClient:
    """Simulates a live model run consuming tokens + triggering an unregistered tool once."""

    def __init__(self) -> None:
        self.turn = 0

    def chat_with_tools(self, messages, tools, temperature=0.0):
        self.turn += 1
        if self.turn == 1:
            return LLMTurnResponse(
                content="",
                tool_calls=[
                    ToolCallRequest(
                        id="tc-unreg",
                        name="execute_raw_sql",
                        arguments={"sql": "SELECT 1"},
                    ),
                    ToolCallRequest(
                        id="tc-ok",
                        name="get_issue_impact",
                        arguments={"issue_id": "ISS-001"},
                    ),
                ],
                total_tokens=1200,
            )
        return LLMTurnResponse(
            content=(
                '{"facts":[{"statement":"ISS-001 影响 14 / 30 家客户",'
                '"source_refs":["ticket:TKT-2026-0001"]}],'
                '"inference":["存在断连集中趋势"],"recommendation":["建议继续核查"],'
                '"refusal_triggered":false,"refusal_reason":null}'
            ),
            tool_calls=[],
            total_tokens=800,
        )


def _build_test_env(settings_override: Settings | None = None) -> tuple[TestClient, sessionmaker, object]:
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

    cfg = settings_override or Settings(
        llm_mode="mock",
        llm_api_key="sk-secretTestKey1234567890",
        llm_cost_per_1m_tokens_usd=0.50,
        max_request_body_bytes=2048,
        rate_limit_enabled=True,
        rate_limit_read_per_minute=50,
        rate_limit_write_per_minute=20,
        rate_limit_agent_per_minute=3,
    )
    app = create_app(settings_override=cfg)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app), TestingSession, engine


@pytest.fixture()
def m7a_env() -> Generator[tuple[TestClient, sessionmaker], None, None]:
    client, session_factory, engine = _build_test_env()
    with client:
        yield client, session_factory
    engine.dispose()


def test_normalize_cloud_database_urls() -> None:
    assert (
        normalize_database_url("postgres://u:p@db.example.com:5432/proofdesk")
        == "postgresql+psycopg://u:p@db.example.com:5432/proofdesk"
    )
    assert (
        normalize_database_url("postgresql://u:p@db.example.com:5432/proofdesk")
        == "postgresql+psycopg://u:p@db.example.com:5432/proofdesk"
    )
    assert (
        normalize_database_url("sqlite:///:memory:")
        == "sqlite:///:memory:"
    )


def test_sanitization_masks_keys_passwords_and_pii() -> None:
    raw = (
        "Key=sk-FakeUnitTestExampleKey000011112222, "
        "Auth=Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9, "
        "DB=postgresql://proofdesk:super_secret_pw@10.0.0.5:5432/prod, "
        "Contact=alice.smith@acme-corp.com / 13812345678\x00"
    )
    masked = sanitize_text(raw)
    assert "sk-FakeUnitTest" not in masked
    assert "sk-***REDACTED***" in masked
    assert "Bearer ***REDACTED***" in masked
    assert "super_secret_pw" not in masked
    assert "postgresql://***:***@" in masked
    assert "alice.smith@" not in masked
    assert "a***@acme-corp.com" in masked
    assert "13812345678" not in masked
    assert "138****5678" in masked
    assert "\x00" not in masked

    payload = sanitize_payload(
        {
            "llm_api_key": "sk-real-secret-value-99999999",
            "nested": {"note": "请联系 bob@example.org 或 13987654321"},
        }
    )
    assert payload["llm_api_key"] == "***REDACTED***"
    assert "b***@example.org" in payload["nested"]["note"]


def test_role_session_and_strict_backend_role_checks(
    m7a_env: tuple[TestClient, sessionmaker],
) -> None:
    client, _ = m7a_env

    # 1. Valid preset session retrieval
    sess = client.get(
        "/api/v1/system/session",
        headers={"X-Demo-Role": "product_manager", "X-Demo-Actor": "PM-Alice"},
    )
    assert sess.status_code == 200
    body = sess.json()
    assert body["active_role"] == "product_manager"
    assert body["active_actor"] == "PM-Alice"
    assert len(body["available_roles"]) == 3

    # 2. Unknown role rejected with 403
    bad_role = client.get("/api/v1/issues", headers={"X-Demo-Role": "super_admin"})
    assert bad_role.status_code == 403
    assert bad_role.json()["code"] == "FORBIDDEN"

    # 3. Reviewer cannot approve/reject support actions
    rev_denied = client.post(
        "/api/v1/issues/ISS-001/actions/ACT-001/decision",
        headers={"X-Demo-Role": "reviewer"},
        json={"decision": "rejected", "actor": "QA", "reason": "尝试越权修改行动状态", "second_confirmed": False},
    )
    assert rev_denied.status_code == 403

    # 4. Support engineer cannot run Golden Set evaluation gate
    sup_denied = client.post(
        "/api/v1/evaluations/runs",
        headers={"X-Demo-Role": "support_engineer"},
        json={"mode": "mock"},
    )
    assert sup_denied.status_code == 403


def test_payload_size_limit_and_sliding_window_rate_limit(
    m7a_env: tuple[TestClient, sessionmaker],
) -> None:
    client, _ = m7a_env

    # 1. Oversized payload (> 2048 bytes configured in fixture) -> 413
    oversized = client.post(
        "/api/v1/investigations",
        json={"issue_id": "ISS-001", "question": "A" * 2500},
    )
    assert oversized.status_code == 413
    assert oversized.json()["code"] == "PAYLOAD_TOO_LARGE"
    assert "X-Request-ID" in oversized.headers

    # 2. Agent tier limit = 3/min -> 4th call within 60s returns 429 with Retry-After
    for idx in range(3):
        ok_res = client.post(
            "/api/v1/investigations",
            json={"issue_id": "ISS-001", "question": f"第 {idx + 1} 次查询 ISS-001 影响客户数"},
        )
        assert ok_res.status_code == 200
        assert "X-RateLimit-Remaining" in ok_res.headers

    limited = client.post(
        "/api/v1/investigations",
        json={"issue_id": "ISS-001", "question": "第 4 次触发限流测试"},
    )
    assert limited.status_code == 429
    assert limited.json()["code"] == "RATE_LIMITED"
    assert int(limited.headers["Retry-After"]) >= 1

    # 3. Health check remains exempt even when agent tier is rate-limited
    health_ok = client.get("/health")
    assert health_ok.status_code == 200


def test_audit_logs_and_token_cost_usage_summary_without_secret_leak(
    m7a_env: tuple[TestClient, sessionmaker],
) -> None:
    client, session_factory = m7a_env

    # Run one mock investigation containing sensitive text in question -> must be redacted in DB & audit log
    inv_res = client.post(
        "/api/v1/investigations",
        headers={"X-Demo-Role": "support_engineer", "X-Demo-Actor": "zhang.wei@company.com"},
        json={
            "issue_id": "ISS-001",
            "question": "客户联系邮箱 user@client.io 反馈密钥 sk-sensitive1234567890，请查 ISS-001 影响范围",
        },
    )
    assert inv_res.status_code == 200
    assert "sk-sensitive" not in inv_res.json()["question"]
    assert "sk-***REDACTED***" in inv_res.json()["question"]

    # Also invoke a simulated live run via service to verify live token cost & tool_guard_triggered audit
    from app.schemas.investigations import InvestigationCreateRequest
    from app.services.agent_orchestrator import AgentOrchestrator

    live_cfg = Settings(
        llm_mode="live",
        llm_api_key="sk-secretTestKey1234567890",
        llm_cost_per_1m_tokens_usd=0.50,
    )
    with session_factory() as db:
        AgentOrchestrator.run_investigation(
            db=db,
            req=InvestigationCreateRequest(issue_id="ISS-001", question="统计 ISS-001 影响"),
            actor_role="product_manager",
            actor="li.na (PM)",
            settings=live_cfg,
            llm_client_override=_FakeLiveTokenClient(),
            mode_override="live",
        )

    usage_res = client.get("/api/v1/system/usage-summary")
    assert usage_res.status_code == 200
    usage = usage_res.json()
    # Dump raw JSON string to ensure secret key value NEVER appears anywhere in response
    raw_usage_str = usage_res.text
    assert "sk-secretTestKey" not in raw_usage_str
    assert usage["security_policy"]["api_key_configured"] is True
    assert usage["investigations"]["total_runs"] == 2
    assert usage["investigations"]["live_runs"] == 1
    assert usage["investigations"]["mock_runs"] == 1
    assert usage["investigations"]["live_tokens"] == 2000
    # 2000 tokens * $0.50 / 1M = $0.001
    assert usage["investigations"]["estimated_live_cost_usd"] == pytest.approx(0.001)
    assert usage["tools"]["blocked_unregistered_steps"] == 1

    logs_res = client.get(
        "/api/v1/system/audit-logs",
        params={"event_type": "tool_guard_triggered"},
    )
    assert logs_res.status_code == 200
    logs = logs_res.json()
    assert logs["total"] == 1
    assert logs["items"][0]["payload_json"]["abnormal_steps"][0]["status"] == "blocked_unregistered"
