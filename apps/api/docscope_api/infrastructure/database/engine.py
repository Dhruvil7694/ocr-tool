"""Database engine factory with bounded production defaults."""

from __future__ import annotations

from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

from docscope_api.config import Settings


def create_configured_engine(settings: Settings) -> Engine:
    connect_args: dict[str, Any] = {}
    if settings.database_statement_timeout_ms > 0:
        connect_args["options"] = f"-c statement_timeout={settings.database_statement_timeout_ms}"
    return create_engine(
        settings.database_url,
        pool_pre_ping=True,
        pool_size=settings.database_pool_size,
        max_overflow=settings.database_max_overflow,
        pool_timeout=settings.database_pool_timeout_seconds,
        pool_recycle=settings.database_pool_recycle_seconds,
        connect_args=connect_args,
    )
