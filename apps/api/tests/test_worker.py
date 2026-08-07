from docscope_api.config import Settings
from docscope_api.worker import create_celery_app


def test_worker_app_uses_configured_broker() -> None:
    app = create_celery_app(Settings(redis_url="redis://localhost:6379/5"))

    assert app.conf.broker_url == "redis://localhost:6379/5"
