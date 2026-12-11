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
