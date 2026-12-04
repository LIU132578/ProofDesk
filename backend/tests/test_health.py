from datetime import datetime
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_root_health_returns_200_and_valid_schema() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "proofdesk-api"
    assert payload["version"] == "0.1.0"
    # Ensure ISO-8601 timestamp parses cleanly
    datetime.fromisoformat(payload["timestamp"].replace("Z", "+00:00"))


def test_api_v1_health_returns_200_and_valid_schema() -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "proofdesk-api"
    assert payload["version"] == "0.1.0"
    datetime.fromisoformat(payload["timestamp"].replace("Z", "+00:00"))


def test_cors_allows_configured_frontend_origin() -> None:
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.status_code == 200
    assert response.headers.get("access-control-allow-origin") == "http://localhost:5173"


def test_cors_blocks_unconfigured_origin() -> None:
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert response.headers.get("access-control-allow-origin") is None
