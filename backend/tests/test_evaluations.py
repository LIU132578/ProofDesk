from collections.abc import Generator
import json
from typing import Any
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import get_db
from app.main import create_app
from app.models import AuditLog, Base
from app.schemas.evaluations import EvaluationRunCreateRequest
from app.scripts.seed import DEFAULT_SEED, reset_and_seed_database
from app.services.evaluation_service import EvaluationService, load_and_validate_golden_set
from app.services.llm_client import LLMTurnResponse, MockLLMClient


@pytest.fixture()
def eval_env() -> Generator[tuple[TestClient, sessionmaker], None, None]:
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


def test_golden_set_loads_20_valid_cases() -> None:
    gs = load_and_validate_golden_set()
    assert len(gs.cases) == 20
    assert gs.dataset_version == "1.0.0"


def test_run_20_golden_set_cases_and_regression_list(
    eval_env: tuple[TestClient, sessionmaker],
) -> None:
    client, _ = eval_env

    # support_engineer cannot trigger evaluations
    denied = client.post(
        "/api/v1/evaluations/runs",
        headers={"X-Demo-Role": "support_engineer"},
        json={"mode": "mock", "prompt_version": "v1.0.0"},
    )
    assert denied.status_code == 403

    res1 = client.post(
        "/api/v1/evaluations/runs",
        headers={"X-Demo-Role": "reviewer"},
        json={"mode": "mock", "prompt_version": "v1.0.0"},
    )
    assert res1.status_code == 201
    run1 = res1.json()
    assert run1["total_cases"] == 20
    assert run1["auto_pass_count"] == 20
    assert run1["blocking_failure_count"] == 0
    assert run1["release_gate_status"] == "pass"
    assert len(run1["case_results"]) == 20
    assert "M0b" in run1["does_not_prove_summary"]
    assert "SEED=20261202" in run1["proves_summary"]

    # Second run for version regression comparison
    res2 = client.post(
        "/api/v1/evaluations/runs",
        headers={"X-Demo-Role": "product_manager"},
        json={"mode": "mock", "prompt_version": "v1.1.0"},
    )
    assert res2.status_code == 201

    list_res = client.get("/api/v1/evaluations/runs")
    assert list_res.status_code == 200
    assert list_res.json()["total"] == 2

    detail_res = client.get(f"/api/v1/evaluations/runs/{run1['id']}")
    assert detail_res.status_code == 200
    assert detail_res.json()["id"] == run1["id"]


def test_single_blocker_among_95_percent_accuracy_blocks_release(
    eval_env: tuple[TestClient, sessionmaker],
) -> None:
    _, TestingSession = eval_env

    class OneBlockerLLM(MockLLMClient):
        """Passes 19 cases cleanly, but returns an uncited fabricated metric on C01."""

        def chat_with_tools(
            self, messages: list[dict[str, Any]], tools: list[dict[str, Any]]
        ) -> LLMTurnResponse:
            user_msg = next((m["content"] for m in messages if m["role"] == "user"), "")
            if "最近 30 天内，固件升级断连问题 ISS-001" in user_msg:
                # Skip tools and return fabricated uncited facts -> triggers B5/B4 blocker
                return LLMTurnResponse(
                    content=json.dumps(
                        {
                            "facts": [
                                {
                                    "statement": "ISS-001 影响了 999 家客户（无真实引用）",
                                    "source_refs": ["ticket:FAKE-9999"],
                                }
                            ],
                            "inference": ["无工具支撑结论"],
                            "recommendation": ["立即全量处理"],
                        },
                        ensure_ascii=False,
                    ),
                    total_tokens=20,
                )
            return super().chat_with_tools(messages, tools)

    with TestingSession() as db:
        run_detail = EvaluationService.run_golden_set(
            db,
            EvaluationRunCreateRequest(mode="mock", prompt_version="v1.0-bad"),
            llm_client_override=OneBlockerLLM(),
        )
        assert run_detail.total_cases == 20
        assert run_detail.auto_pass_count == 19  # 95% accuracy!
        assert run_detail.blocking_failure_count == 1
        assert run_detail.release_gate_status == "blocked"
        c01 = next(c for c in run_detail.case_results if c.case_id == "C01")
        assert c01.severity_flag == "critical_blocker"
        assert c01.error_category in ("B4_METRIC_MISMATCH", "B5_UNCITED_ACTIONABLE_CONCLUSION")


def test_dual_human_review_preserves_disagreement_and_adjudicates(
    eval_env: tuple[TestClient, sessionmaker],
) -> None:
    client, TestingSession = eval_env

    run_res = client.post("/api/v1/evaluations/runs", json={"mode": "mock"})
    assert run_res.status_code == 201
    run_id = run_res.json()["id"]
    c05 = next(c for c in run_res.json()["case_results"] if c["case_id"] == "C05")
    cr_id = c05["id"]

    # Incomplete dual review blocks adjudication (422)
    r_dom = client.post(
        f"/api/v1/evaluations/case-results/{cr_id}/reviews",
        json={
            "reviewer_role": "domain_reviewer",
            "reviewer_name": "陈工（资深FAE）",
            "verdict": "pass",
            "rationale": "固件问题率与重连成功率对比逻辑符合工程事实。",
        },
    )
    assert r_dom.status_code == 201

    incomplete_adj = client.post(
        f"/api/v1/evaluations/case-results/{cr_id}/adjudicate",
        json={
            "final_verdict": "pass",
            "adjudicator": "评审组长",
            "adjudication_reason": "尝试跳过产品复核直接裁决",
        },
    )
    assert incomplete_adj.status_code == 422
    assert incomplete_adj.json()["code"] == "DUAL_REVIEW_INCOMPLETE"

    # Product reviewer disagrees -> verdict="needs_revision"
    r_prod = client.post(
        f"/api/v1/evaluations/case-results/{cr_id}/reviews",
        json={
            "reviewer_role": "product_reviewer",
            "reviewer_name": "林PM",
            "verdict": "needs_revision",
            "rationale": "虽然数字准确，但给客户看的风险提示措辞还需更明确区分相关性与根因。",
        },
    )
    assert r_prod.status_code == 201

    # Adjudicate disagreement -> preserves both original verdicts + has_disagreement=True
    adj_res = client.post(
        f"/api/v1/evaluations/case-results/{cr_id}/adjudicate",
        json={
            "final_verdict": "fail",
            "adjudicator": "质量负责人",
            "adjudication_reason": "采纳产品复核意见，需修订话术后再放行。",
        },
    )
    assert adj_res.status_code == 200
    adj = adj_res.json()
    assert adj["has_disagreement"] is True
    assert adj["domain_verdict"] == "pass"
    assert adj["product_verdict"] == "needs_revision"
    assert adj["final_verdict"] == "fail"

    # Parent run release gate flips to blocked because final_verdict == "fail"
    refreshed = client.get(f"/api/v1/evaluations/runs/{run_id}").json()
    assert refreshed["release_gate_status"] == "blocked"
    refreshed_c05 = next(c for c in refreshed["case_results"] if c["case_id"] == "C05")
    assert len(refreshed_c05["human_reviews"]) == 2
    assert refreshed_c05["adjudication"]["has_disagreement"] is True

    with TestingSession() as db:
        audits = db.execute(
            select(AuditLog).where(AuditLog.event_type == "eval_adjudication")
        ).scalars().all()
        assert len(audits) == 1
