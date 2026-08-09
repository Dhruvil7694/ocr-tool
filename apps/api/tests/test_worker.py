from docscope_api.config import Settings
from docscope_api.worker import (
    AI_ANALYSIS_QUEUE,
    JOBS_QUEUE,
    OUTBOX_QUEUE,
    REPLAY_QUEUE,
    create_celery_app,
)


def test_worker_app_uses_configured_broker() -> None:
    app = create_celery_app(Settings(redis_url="redis://localhost:6379/5"))

    assert app.conf.broker_url == "redis://localhost:6379/5"


def test_worker_routes_jobs_and_outbox_without_business_task_logic() -> None:
    app = create_celery_app(Settings(redis_url="redis://localhost:6379/5"))

    assert app.conf.task_routes["docscope.jobs.*"]["queue"] == JOBS_QUEUE
    assert app.conf.task_routes["docscope.outbox.*"]["queue"] == OUTBOX_QUEUE


def test_worker_uses_production_backpressure_and_queue_isolation_settings() -> None:
    app = create_celery_app(
        Settings(
            redis_url="redis://localhost:6379/5",
            worker_prefetch_multiplier=2,
            worker_task_soft_time_limit_seconds=30,
            worker_task_time_limit_seconds=45,
            worker_ai_analysis_rate_limit="3/m",
        )
    )

    assert app.conf.task_routes["docscope.replay.*"]["queue"] == REPLAY_QUEUE
    assert app.conf.task_routes["docscope.ai_analysis.*"]["queue"] == AI_ANALYSIS_QUEUE
    assert app.conf.worker_prefetch_multiplier == 2
    assert app.conf.task_soft_time_limit == 30
    assert app.conf.task_time_limit == 45
    assert app.conf.task_annotations["docscope.ai_analysis.*"]["rate_limit"] == "3/m"
