from fastapi.testclient import TestClient

from app.main import app
from app.core.middleware import RATE_RULES


def test_health_endpoint() -> None:
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
    assert "camera=()" in response.headers["permissions-policy"]


def test_unknown_route_uses_global_error_shape() -> None:
    with TestClient(app) as client:
        response = client.get("/does-not-exist")

    assert response.status_code == 404
    assert response.json() == {
        "error": {
            "code": "http_404",
            "message": "Not Found",
            "details": None,
        }
    }


def test_sensitive_endpoints_have_rate_limit_rules() -> None:
    covered = {
        (method, path)
        for method, path in [
            ("POST", "/api/v1/auth/login"),
            ("POST", "/api/v1/auth/refresh"),
            ("GET", "/api/v1/integrations/gmail/connect"),
            ("POST", "/api/v1/email/sync"),
            ("POST", "/api/v1/email/threads/abc/analyze"),
            ("POST", "/api/v1/email/threads/abc/generate-ai-reply"),
            ("POST", "/api/v1/quotes/abc/generate-pdf"),
            ("POST", "/api/v1/quotes/abc/create-email-draft"),
        ]
        if any(method in rule.methods and rule.pattern.match(path) for rule in RATE_RULES)
    }
    assert len(covered) == 8
