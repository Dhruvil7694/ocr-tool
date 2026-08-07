from fastapi.testclient import TestClient

from docscope_api.config import Settings
from docscope_api.main import create_app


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
