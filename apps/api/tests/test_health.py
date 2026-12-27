from fastapi.testclient import TestClient

from app.main import app


def test_health_reports_status():
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json()["status"] in {"ok", "degraded"}


def test_cron_requires_secret():
    response = TestClient(app).post("/cron/morning-check")
    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_errors_have_one_shape():
    response = TestClient(app).get("/v1/orders")
    assert response.status_code == 401
    body = response.json()["error"]
    assert body["code"] == "unauthenticated" and body["request_id"]


def test_visitor_address_header_is_used_only_on_vercel(monkeypatch):
    from types import SimpleNamespace

    from app.api.routes.auth import _address

    request = SimpleNamespace(
        headers={"x-real-ip": "203.0.113.9"}, client=SimpleNamespace(host="10.0.0.1")
    )
    monkeypatch.delenv("VERCEL", raising=False)
    assert _address(request) == "10.0.0.1"  # a visitor could have made the header up
    monkeypatch.setenv("VERCEL", "1")
    assert _address(request) == "203.0.113.9"
