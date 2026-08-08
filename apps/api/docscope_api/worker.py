from celery import Celery

from docscope_api.config import Settings, get_settings
from docscope_api.logging import configure_logging

DEFAULT_QUEUE = "foundation"
JOBS_QUEUE = "jobs"
OUTBOX_QUEUE = "outbox"


def create_celery_app(settings: Settings | None = None) -> Celery:
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)
    app = Celery(
        "docscope",
        broker=resolved_settings.redis_url,
        backend=resolved_settings.redis_url,
    )
    app.conf.update(
        task_default_queue=DEFAULT_QUEUE,
        task_routes={
            "docscope.jobs.*": {"queue": JOBS_QUEUE},
            "docscope.outbox.*": {"queue": OUTBOX_QUEUE},
        },
        task_ignore_result=True,
        worker_hijack_root_logger=False,
    )
    return app


celery_app = create_celery_app()
