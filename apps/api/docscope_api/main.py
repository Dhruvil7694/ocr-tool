from collections.abc import Callable

from fastapi import FastAPI, HTTPException, Request, Response, status
from fastapi.responses import JSONResponse

from docscope_api.api.ai_analysis import build_ai_analysis_router
from docscope_api.api.datasets import build_dataset_router
from docscope_api.api.evaluation import build_evaluation_router
from docscope_api.api.experiments import build_experiment_router
from docscope_api.api.explorer import build_explorer_router
from docscope_api.api.replay import build_replay_router
from docscope_api.api.traces import build_trace_router
from docscope_api.application.ai_analysis import AiFailureAnalysisService
from docscope_api.application.datasets import DatasetService
from docscope_api.application.evaluation import ValidationExecutionService
from docscope_api.application.experiments import ExperimentService
from docscope_api.application.explorer import TraceExplorerService
from docscope_api.application.replay import ReplayService
from docscope_api.application.traces import TraceIngestionService
from docscope_api.config import Settings, get_settings
from docscope_api.logging import configure_logging, current_correlation_id
from docscope_api.middleware import install_runtime_hardening
from docscope_api.readiness import check_readiness


def create_app(
    settings: Settings | None = None,
    *,
    trace_service_factory: Callable[[], TraceIngestionService] | None = None,
    explorer_service_factory: Callable[[], TraceExplorerService] | None = None,
    evaluation_service_factory: Callable[[], ValidationExecutionService] | None = None,
    dataset_service_factory: Callable[[], DatasetService] | None = None,
    experiment_service_factory: Callable[[], ExperimentService] | None = None,
    replay_service_factory: Callable[[], ReplayService] | None = None,
    ai_analysis_service_factory: Callable[[], AiFailureAnalysisService] | None = None,
) -> FastAPI:
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    app = FastAPI(
        title="DocScope API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url=None,
    )
    install_runtime_hardening(app, resolved_settings)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(
        request: Request,
        exc: HTTPException,
    ) -> JSONResponse:
        if isinstance(exc.detail, dict) and "error" in exc.detail:
            payload = dict(exc.detail)
            error = dict(payload["error"])
            error.setdefault("correlation_id", _request_correlation_id(request))
            return JSONResponse(status_code=exc.status_code, content={"error": error})
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": "HTTP_ERROR",
                    "message": str(exc.detail),
                    "correlation_id": _request_correlation_id(request),
                }
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        # The traceback is retained in logs, while API clients get a stable non-sensitive envelope.
        import logging

        logging.getLogger(__name__).exception(
            "unhandled request failure",
            extra={
                "correlation_id": _request_correlation_id(request),
                "method": request.method,
                "path": request.url.path,
            },
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "INTERNAL_SERVER_ERROR",
                    "message": "unexpected server error",
                    "correlation_id": _request_correlation_id(request),
                }
            },
        )

    @app.get("/healthz", tags=["foundation"])
    def health() -> dict[str, str]:
        return {
            "status": "ok",
            "service": "docscope-api",
            "environment": resolved_settings.environment,
        }

    @app.get("/readyz", tags=["foundation"])
    def readiness(response: Response) -> dict[str, object]:
        checks = check_readiness(resolved_settings)
        ready = all(checks.values())
        if not ready:
            response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "ready" if ready else "not_ready", "checks": checks}

    app.include_router(build_trace_router(resolved_settings, service_factory=trace_service_factory))
    app.include_router(
        build_explorer_router(resolved_settings, service_factory=explorer_service_factory)
    )
    app.include_router(
        build_evaluation_router(resolved_settings, service_factory=evaluation_service_factory)
    )
    app.include_router(
        build_dataset_router(resolved_settings, service_factory=dataset_service_factory)
    )
    app.include_router(
        build_experiment_router(resolved_settings, service_factory=experiment_service_factory)
    )
    app.include_router(
        build_replay_router(resolved_settings, service_factory=replay_service_factory)
    )
    app.include_router(
        build_ai_analysis_router(resolved_settings, service_factory=ai_analysis_service_factory)
    )

    return app


def _request_correlation_id(request: Request) -> str:
    state_value = getattr(request.state, "correlation_id", None)
    return str(state_value or current_correlation_id() or "unknown")


app = create_app()
