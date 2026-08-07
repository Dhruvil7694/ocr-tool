from fastapi import FastAPI, Response, status

from docscope_api.config import Settings, get_settings
from docscope_api.logging import configure_logging
from docscope_api.readiness import check_readiness


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()
    configure_logging(resolved_settings.log_level)

    app = FastAPI(
        title="DocScope API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url=None,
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

    return app


app = create_app()
