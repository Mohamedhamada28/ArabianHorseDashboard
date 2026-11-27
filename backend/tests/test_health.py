from types import SimpleNamespace

from fastapi.testclient import TestClient

from app import db
from app.main import app


def test_liveness_and_openapi_are_available_without_database_credentials():
    client = TestClient(app)

    health = client.get("/api/v1/health")
    openapi = client.get("/openapi.json")

    assert health.status_code == 200
    assert health.json() == {"status": "ok", "service": "arabian-horse-api"}
    assert openapi.status_code == 200
    assert openapi.json()["info"]["title"] == "Arabian Horse Registry API"


def test_readiness_requires_a_configured_database_url(monkeypatch):
    monkeypatch.setattr(db, "get_settings", lambda: SimpleNamespace(database_url=None))
    db.get_engine.cache_clear()
    client = TestClient(app)

    try:
        response = client.get("/api/v1/health/ready")
    finally:
        db.get_engine.cache_clear()

    assert response.status_code == 503
    assert response.json()["detail"] == "Database is not configured."
