from fastapi.testclient import TestClient

from docscope_api.config import Settings
from docscope_api.main import create_app
from docscope_api.middleware import InMemoryRateLimiter


def test_health_response() -> None:
    app = create_app(Settings(environment="test"))
    client = TestClient(app)

    response = client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "docscope-api",
        "environment": "test",
    }


def test_health_response_includes_correlation_and_security_headers() -> None:
    client = TestClient(create_app(Settings(environment="test")))

    response = client.get("/healthz", headers={"X-Request-ID": "req_p13_test"})

    assert response.status_code == 200
    assert response.headers["X-Request-ID"] == "req_p13_test"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    assert response.headers["Referrer-Policy"] == "no-referrer"


def test_request_body_limit_returns_safe_error_envelope() -> None:
    client = TestClient(
        create_app(Settings(environment="test", request_max_body_bytes=1024)),
    )

    response = client.post(
        "/healthz",
        headers={"Content-Length": "2048", "X-Request-ID": "req_p13_large"},
    )

    assert response.status_code == 413
    body = response.json()
    assert body["error"]["code"] == "REQUEST_BODY_TOO_LARGE"
    assert body["error"]["correlation_id"] == "req_p13_large"


def test_unhandled_errors_are_sanitized_and_correlated() -> None:
    app = create_app(Settings(environment="test"))

    @app.get("/p13-boom")
    def boom() -> None:
        raise RuntimeError("secret-internal-path C:\\tmp\\private")

    client = TestClient(app, raise_server_exceptions=False)
    response = client.get("/p13-boom", headers={"X-Request-ID": "req_p13_error"})

    assert response.status_code == 500
    body = response.json()
    assert body["error"] == {
        "code": "INTERNAL_SERVER_ERROR",
        "message": "unexpected server error",
        "correlation_id": "req_p13_error",
    }


def test_in_process_rate_limiter_enforces_configured_window() -> None:
    limiter = InMemoryRateLimiter(limit=2, window_seconds=60, clock=lambda: 1.0)

    assert limiter.allow("client") is True
    assert limiter.allow("client") is True
    assert limiter.allow("client") is False
