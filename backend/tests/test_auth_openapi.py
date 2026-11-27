from fastapi.testclient import TestClient

from app.main import app


def test_openapi_documents_all_auth_routes_and_bearer_security():
    schema = TestClient(app).get("/openapi.json").json()
    paths = schema["paths"]

    assert {"post"} <= set(paths["/api/v1/auth/register"])
    assert {"post"} <= set(paths["/api/v1/auth/login"])
    assert "429" in paths["/api/v1/auth/login"]["post"]["responses"]
    assert {"post"} <= set(paths["/api/v1/auth/refresh"])
    assert {"post"} <= set(paths["/api/v1/auth/logout"])
    assert {"get"} <= set(paths["/api/v1/auth/me"])
    assert "BearerAuth" in schema["components"]["securitySchemes"]
    assert schema["paths"]["/api/v1/auth/me"]["get"]["security"]
