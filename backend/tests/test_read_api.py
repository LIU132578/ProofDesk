from collections.abc import Generator
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.db import get_db
from app.main import create_app
from app.models import Base
from app.scripts.seed import DEFAULT_SEED, reset_and_seed_database
from app.services.metrics import METRIC_VERSION


@pytest.fixture()
def api_client() -> Generator[TestClient, None, None]:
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
        yield client
    app.dependency_overrides.clear()
    engine.dispose()


def _assert_metric_metadata(payload: dict) -> None:
    assert "time_window" in payload
    assert "start_date" in payload["time_window"]
    assert "end_date" in payload["time_window"]
    assert "data_freshness" in payload
    assert payload["metric_version"] == METRIC_VERSION


def test_list_issues_contract_and_filters(api_client: TestClient) -> None:
    res = api_client.get("/api/v1/issues")
    assert res.status_code == 200
    body = res.json()
    _assert_metric_metadata(body)
    assert body["total"] == 8
    assert len(body["items"]) == 8

    iss1 = next(item for item in body["items"] if item["id"] == "ISS-001")
    assert iss1["severity"] == "critical"
    assert iss1["hardware_model_code"] == "GW-400"
    assert iss1["evidence_status"] == "sufficient"
    assert iss1["metrics"]["affected_customers"] == 14
    assert iss1["metrics"]["affected_devices"] == 73
    assert iss1["metrics"]["reconnect_rate"] == 0.7688
    assert iss1["metrics"]["firmware_issue_rate"] == 0.617
    assert iss1["metrics"]["evidence_coverage"] == 1.0
    assert iss1["metrics"]["metric_version"] == METRIC_VERSION

    # Search + severity filter
    filtered = api_client.get("/api/v1/issues", params={"search": "断连", "severity": "critical"})
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["id"] == "ISS-001"

    # Hardware model + firmware filter
    fw_filtered = api_client.get(
        "/api/v1/issues",
        params={"hardware_model": "GW-400", "firmware_version": "fw-2.4.0"},
    )
    assert fw_filtered.status_code == 200
    ids = {item["id"] for item in fw_filtered.json()["items"]}
    assert "ISS-001" in ids
    assert "ISS-008" in ids

    # Custom date window matches M2 snapshot
    win_res = api_client.get(
        "/api/v1/issues",
        params={"search": "ISS-001", "start_date": "2026-11-01", "end_date": "2026-11-15"},
    )
    assert win_res.status_code == 200
    win_body = win_res.json()
    assert win_body["time_window"] == {"start_date": "2026-11-01", "end_date": "2026-11-15"}
    assert win_body["items"][0]["metrics"]["affected_customers"] == 13
    assert win_body["items"][0]["metrics"]["affected_devices"] == 44

    # Empty search returns 200 with empty list
    empty_res = api_client.get("/api/v1/issues", params={"search": "DOES_NOT_EXIST_XYZ"})
    assert empty_res.status_code == 200
    assert empty_res.json()["total"] == 0
    assert empty_res.json()["items"] == []


def test_get_issue_detail_contract_and_404(api_client: TestClient) -> None:
    res = api_client.get("/api/v1/issues/ISS-001")
    assert res.status_code == 200
    body = res.json()
    _assert_metric_metadata(body)
    assert body["issue"]["id"] == "ISS-001"
    assert isinstance(body["summary"], str) and len(body["summary"]) > 0
    assert len(body["evidences"]) == 5
    assert body["evidences"][0]["source_ref"].startswith("ticket:")
    assert body["evidences"][0]["metadata_json"]["resolved_source"]["resolvable"] is True
    assert len(body["actions"]) == 3

    # Partial / insufficient evidence issue
    res_5 = api_client.get("/api/v1/issues/ISS-005")
    assert res_5.status_code == 200
    assert res_5.json()["issue"]["evidence_status"] == "insufficient"
    assert res_5.json()["issue"]["metrics"]["evidence_coverage"] == 0.25
    assert len(res_5.json()["evidences"]) == 1

    # Not found -> 404 ErrorResponse
    not_found = api_client.get("/api/v1/issues/ISS-999")
    assert not_found.status_code == 404
    err = not_found.json()
    assert err["code"] == "NOT_FOUND"
    assert "ISS-999" in err["message"]


def test_list_customers_contract_and_filters(api_client: TestClient) -> None:
    res = api_client.get("/api/v1/customers")
    assert res.status_code == 200
    body = res.json()
    _assert_metric_metadata(body)
    assert body["total"] == 30

    iss1_custs = api_client.get("/api/v1/customers", params={"issue_id": "ISS-001"})
    assert iss1_custs.status_code == 200
    assert iss1_custs.json()["total"] == 14

    ent_custs = api_client.get(
        "/api/v1/customers",
        params={"issue_id": "ISS-001", "tier": "enterprise"},
    )
    assert ent_custs.status_code == 200
    assert ent_custs.json()["total"] == 8
    assert all(c["tier"] == "enterprise" for c in ent_custs.json()["items"])

    # Empty telemetry future window returns reconnect_rate=null (not 0)
    future_custs = api_client.get(
        "/api/v1/customers",
        params={"start_date": "2027-01-01", "end_date": "2027-01-31"},
    )
    assert future_custs.status_code == 200
    assert all(c["reconnect_rate"] is None for c in future_custs.json()["items"])

    # Unknown issue_id -> 404
    bad_issue = api_client.get("/api/v1/customers", params={"issue_id": "ISS-999"})
    assert bad_issue.status_code == 404


def test_list_releases_contract_and_canary_warning(api_client: TestClient) -> None:
    res = api_client.get("/api/v1/releases", params={"issue_id": "ISS-001"})
    assert res.status_code == 200
    body = res.json()
    _assert_metric_metadata(body)
    assert body["total"] == 5

    by_ver = {item["version"]: item for item in body["items"]}
    assert by_ver["fw-2.4.0"]["firmware_issue_rate"] == 0.617
    assert by_ver["fw-2.4.0"]["low_sample_warning"] is False
    assert by_ver["fw-2.3.1"]["firmware_issue_rate"] == 0.0727
    assert by_ver["fw-2.4.1-rc1"]["deployed_device_count"] == 6
    assert by_ver["fw-2.4.1-rc1"]["affected_devices"] == 0
    assert by_ver["fw-2.4.1-rc1"]["low_sample_warning"] is True

    bad_issue = api_client.get("/api/v1/releases", params={"issue_id": "ISS-999"})
    assert bad_issue.status_code == 404


def test_error_contracts_400_403_and_500(api_client: TestClient) -> None:
    # 400 Bad Request on inverted date range
    bad_dates = api_client.get(
        "/api/v1/issues",
        params={"start_date": "2026-12-10", "end_date": "2026-11-01"},
    )
    assert bad_dates.status_code == 400
    assert bad_dates.json()["code"] == "BAD_REQUEST"

    # 400 Validation Error on invalid severity enum
    bad_enum = api_client.get("/api/v1/issues", params={"severity": "blocker_invalid"})
    assert bad_enum.status_code == 400
    assert bad_enum.json()["code"] == "VALIDATION_ERROR"

    # 403 Forbidden when unauthorized demo role header is passed
    forbidden = api_client.get("/api/v1/issues", headers={"X-Demo-Role": "external_guest"})
    assert forbidden.status_code == 403
    assert forbidden.json()["code"] == "FORBIDDEN"

    # 500 Internal Error returns structured ErrorResponse
    app = create_app()

    def broken_db():
        raise RuntimeError("Simulated database outage")

    app.dependency_overrides[get_db] = broken_db
    with TestClient(app, raise_server_exceptions=False) as broken_client:
        err_res = broken_client.get("/api/v1/issues")
        assert err_res.status_code == 500
        err_body = err_res.json()
        assert err_body["code"] == "INTERNAL_ERROR"
        assert "message" in err_body
