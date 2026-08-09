from celery import Celery

from docscope_api.config import Settings, get_settings
from docscope_api.logging import configure_logging

DEFAULT_QUEUE = "foundation"
JOBS_QUEUE = "jobs"
OUTBOX_QUEUE = "outbox"
RENDERING_QUEUE = "rendering"
INGESTION_QUEUE = "ingestion"
OCR_QUEUE = "ocr"
VALIDATION_QUEUE = "validation"
EVALUATION_QUEUE = "evaluation"
REPLAY_QUEUE = "replay"
AI_ANALYSIS_QUEUE = "ai_analysis"
REPORTING_QUEUE = "reporting"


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
            "docscope.rendering.*": {"queue": RENDERING_QUEUE},
            "docscope.ingestion.*": {"queue": INGESTION_QUEUE},
            "docscope.ocr.*": {"queue": OCR_QUEUE},
            "docscope.validation.*": {"queue": VALIDATION_QUEUE},
            "docscope.evaluation.*": {"queue": EVALUATION_QUEUE},
            "docscope.replay.*": {"queue": REPLAY_QUEUE},
            "docscope.ai_analysis.*": {"queue": AI_ANALYSIS_QUEUE},
            "docscope.reporting.*": {"queue": REPORTING_QUEUE},
        },
        task_annotations={
            "docscope.ai_analysis.*": {
                "rate_limit": resolved_settings.worker_ai_analysis_rate_limit
            }
        },
        task_ignore_result=True,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        task_soft_time_limit=resolved_settings.worker_task_soft_time_limit_seconds,
        task_time_limit=resolved_settings.worker_task_time_limit_seconds,
        worker_prefetch_multiplier=resolved_settings.worker_prefetch_multiplier,
        worker_max_tasks_per_child=resolved_settings.worker_max_tasks_per_child,
        worker_hijack_root_logger=False,
    )
    return app


celery_app = create_celery_app()
