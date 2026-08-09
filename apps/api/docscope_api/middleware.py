"""HTTP runtime hardening middleware for request safety and correlation."""

from __future__ import annotations

import logging
import time
import uuid
from collections import defaultdict, deque
from collections.abc import Awaitable, Callable
from http import HTTPStatus

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

from docscope_api.config import Settings
from docscope_api.logging import bind_correlation_id, reset_correlation_id

REQUEST_ID_HEADER = "X-Request-ID"
RATE_LIMIT_HEADER = "Retry-After"
_REQUEST_ID_MAX_LENGTH = 128
_RATE_LIMITED_PREFIXES = (
    "/api/v1/projects/",
    "/api/v1/runs/",
    "/api/v1/evaluations/",
    "/api/v1/ai-analyses/",
)

logger = logging.getLogger(__name__)


class InMemoryRateLimiter:
    """Single-process fixed-window limiter for local and single-instance deployments."""

    def __init__(
        self,
        *,
        limit: int,
        window_seconds: int = 60,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limit = limit
        self._window_seconds = window_seconds
        self._clock = clock
        self._buckets: defaultdict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = self._clock()
        bucket = self._buckets[key]
        cutoff = now - self._window_seconds
        while bucket and bucket[0] <= cutoff:
            bucket.popleft()
        if len(bucket) >= self._limit:
            return False
        bucket.append(now)
        return True


def install_runtime_hardening(app: FastAPI, settings: Settings) -> None:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=list(settings.allowed_hosts),
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_allowed_origins),
        allow_credentials=settings.cors_allow_credentials,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", REQUEST_ID_HEADER],
    )

    limiter = (
        InMemoryRateLimiter(limit=settings.rate_limit_requests_per_minute)
        if settings.rate_limit_enabled
        else None
    )

    @app.middleware("http")
    async def request_hardening(
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        correlation_id = _correlation_id_from_request(request)
        request.state.correlation_id = correlation_id
        token = bind_correlation_id(correlation_id)
        start = time.perf_counter()
        try:
            response: Response
            blocked = _limit_body(request, settings)
            if blocked is not None:
                response = blocked
            elif limiter is not None and _should_rate_limit(request):
                key = _rate_limit_key(request)
                if not limiter.allow(key):
                    response = _error_response(
                        HTTPStatus.TOO_MANY_REQUESTS,
                        "RATE_LIMITED",
                        "request rate limit exceeded",
                        correlation_id,
                    )
                    response.headers[RATE_LIMIT_HEADER] = "60"
                else:
                    response = await call_next(request)
            else:
                response = await call_next(request)
            _add_runtime_headers(response, correlation_id, settings)
            duration_ms = int((time.perf_counter() - start) * 1000)
            logger.info(
                "request completed",
                extra={
                    "correlation_id": correlation_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "duration_ms": duration_ms,
                },
            )
            return response
        finally:
            reset_correlation_id(token)


def _limit_body(request: Request, settings: Settings) -> JSONResponse | None:
    content_length = request.headers.get("content-length")
    if content_length is None:
        return None
    try:
        size = int(content_length)
    except ValueError:
        return _error_response(
            HTTPStatus.BAD_REQUEST,
            "INVALID_CONTENT_LENGTH",
            "Content-Length must be an integer",
            request.state.correlation_id,
        )
    if size > settings.request_max_body_bytes:
        return _error_response(
            HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
            "REQUEST_BODY_TOO_LARGE",
            "request body exceeds configured limit",
            request.state.correlation_id,
        )
    return None


def _correlation_id_from_request(request: Request) -> str:
    candidate = request.headers.get(REQUEST_ID_HEADER, "").strip()
    if not candidate or len(candidate) > _REQUEST_ID_MAX_LENGTH:
        return str(uuid.uuid4())
    if any(char in candidate for char in "\r\n\t"):
        return str(uuid.uuid4())
    return candidate


def _add_runtime_headers(response: Response, correlation_id: str, settings: Settings) -> None:
    response.headers[REQUEST_ID_HEADER] = correlation_id
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    response.headers.setdefault("Cache-Control", "no-store")
    if settings.security_enable_hsts:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000")


def _should_rate_limit(request: Request) -> bool:
    if request.url.path in {"/healthz", "/readyz"}:
        return False
    return request.url.path.startswith(_RATE_LIMITED_PREFIXES)


def _rate_limit_key(request: Request) -> str:
    host = request.client.host if request.client is not None else "unknown"
    return f"{host}:{request.url.path}"


def _error_response(
    status_code: HTTPStatus,
    code: str,
    message: str,
    correlation_id: str,
) -> JSONResponse:
    return JSONResponse(
        status_code=int(status_code),
        content={"error": {"code": code, "message": message, "correlation_id": correlation_id}},
    )
