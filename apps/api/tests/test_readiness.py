from fastapi.testclient import TestClient
from pytest import MonkeyPatch

from docscope_api.config import Settings
from docscope_api.main import create_app


def test_readiness_success(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("docscope_api.readiness.check_database", lambda _settings: True)
    monkeypatch.setattr("docscope_api.readiness.check_redis", lambda _url: True)
    monkeypatch.setattr("docscope_api.readiness.check_s3", lambda _settings: True)

    client = TestClient(create_app(Settings(environment="test")))
    response = client.get("/readyz")

    assert response.status_code == 200
    assert response.json()["status"] == "ready"


def test_readiness_failure(monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setattr("docscope_api.readiness.check_database", lambda _settings: False)
    monkeypatch.setattr("docscope_api.readiness.check_redis", lambda _url: True)
    monkeypatch.setattr("docscope_api.readiness.check_s3", lambda _settings: True)

    client = TestClient(create_app(Settings(environment="test")))
    response = client.get("/readyz")

    assert response.status_code == 503
    assert response.json()["status"] == "not_ready"
    assert response.json()["checks"]["database"] is False
