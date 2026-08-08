from docscope_api.config import Settings
from docscope_api.worker import JOBS_QUEUE, OUTBOX_QUEUE, create_celery_app


def test_worker_app_uses_configured_broker() -> None:
    app = create_celery_app(Settings(redis_url="redis://localhost:6379/5"))

    assert app.conf.broker_url == "redis://localhost:6379/5"


def test_worker_routes_jobs_and_outbox_without_business_task_logic() -> None:
    app = create_celery_app(Settings(redis_url="redis://localhost:6379/5"))

    assert app.conf.task_routes["docscope.jobs.*"]["queue"] == JOBS_QUEUE
    assert app.conf.task_routes["docscope.outbox.*"]["queue"] == OUTBOX_QUEUE
