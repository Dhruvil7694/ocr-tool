from functools import lru_cache
from typing import Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings with explicit local/test/production safety boundaries."""

    model_config = SettingsConfigDict(env_prefix="DOCSCOPE_", env_file=".env", extra="ignore")

    app_name: str = "DocScope API"
    environment: str = "local"
    log_level: str = "INFO"
    database_url: str = "postgresql+psycopg://docscope:docscope@localhost:15432/docscope"
    redis_url: str = "redis://localhost:6379/0"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key_id: str = "docscope"
    s3_secret_access_key: str = "docscope-local-password"
    s3_bucket: str = "docscope-local"
    s3_region: str = "us-east-1"
    s3_key_prefix: str = "artifacts"
    s3_presigned_url_ttl_seconds: int = Field(default=300, ge=1, le=3600)
    s3_connect_timeout_seconds: int = Field(default=2, ge=1, le=30)
    s3_read_timeout_seconds: int = Field(default=10, ge=1, le=120)
    s3_auto_create_bucket: bool = True
    artifact_max_bytes: int = Field(default=104_857_600, ge=1)
    allowed_hosts: tuple[str, ...] = ("127.0.0.1", "localhost", "testserver")
    cors_allowed_origins: tuple[str, ...] = ("http://localhost:3000",)
    cors_allow_credentials: bool = False
    request_max_body_bytes: int = Field(default=10_485_760, ge=1024)
    rate_limit_enabled: bool = False
    rate_limit_requests_per_minute: int = Field(default=120, ge=1)
    security_enable_hsts: bool = False
    database_pool_size: int = Field(default=5, ge=1)
    database_max_overflow: int = Field(default=10, ge=0)
    database_pool_timeout_seconds: int = Field(default=30, ge=1, le=300)
    database_pool_recycle_seconds: int = Field(default=1800, ge=60)
    database_statement_timeout_ms: int = Field(default=30_000, ge=0)
    ai_external_provider_enabled: bool = False
    ai_provider_api_key: str | None = None
    ai_provider_timeout_seconds: int = Field(default=30, ge=1, le=300)
    ai_provider_required_for_readiness: bool = False
    worker_prefetch_multiplier: int = Field(default=1, ge=1, le=16)
    worker_max_tasks_per_child: int = Field(default=100, ge=1)
    worker_task_soft_time_limit_seconds: int = Field(default=300, ge=1)
    worker_task_time_limit_seconds: int = Field(default=330, ge=1)
    worker_ai_analysis_rate_limit: str = "10/m"
    api_host: str = "127.0.0.1"
    api_port: int = Field(default=8000, ge=1, le=65535)

    @field_validator(
        "app_name",
        "environment",
        "log_level",
        "database_url",
        "redis_url",
        "s3_endpoint_url",
        "s3_access_key_id",
        "s3_secret_access_key",
        "s3_bucket",
        "s3_region",
        "s3_key_prefix",
        "worker_ai_analysis_rate_limit",
        "api_host",
    )
    @classmethod
    def require_non_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("setting must not be empty")
        return value

    @field_validator("environment")
    @classmethod
    def normalize_environment(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in {"local", "test", "development", "staging", "production"}:
            raise ValueError(
                "environment must be one of local, test, development, staging, production"
            )
        return normalized

    @field_validator("allowed_hosts", "cors_allowed_origins", mode="before")
    @classmethod
    def parse_string_tuple(cls, value: object) -> object:
        if isinstance(value, str):
            items = tuple(item.strip() for item in value.split(",") if item.strip())
            if not items:
                raise ValueError("setting must contain at least one value")
            return items
        return value

    @field_validator("ai_provider_api_key")
    @classmethod
    def blank_optional_secret_is_none(cls, value: str | None) -> str | None:
        if value is None:
            return None
        stripped = value.strip()
        return stripped or None

    @model_validator(mode="after")
    def validate_runtime_safety(self) -> Self:
        if self.cors_allow_credentials and "*" in self.cors_allowed_origins:
            raise ValueError("CORS credentials cannot be used with wildcard origins")
        if self.worker_task_time_limit_seconds < self.worker_task_soft_time_limit_seconds:
            raise ValueError("hard task time limit must be greater than or equal to soft limit")
        if self.ai_external_provider_enabled and self.ai_provider_api_key is None:
            raise ValueError("AI provider API key is required when external provider is enabled")
        if self.ai_provider_required_for_readiness and not self.ai_external_provider_enabled:
            raise ValueError("AI provider readiness cannot be required when provider is disabled")
        if self.environment == "production":
            self._validate_production_runtime()
        return self

    def _validate_production_runtime(self) -> None:
        dev_markers = ("localhost", "127.0.0.1", "testserver")
        if "*" in self.allowed_hosts or any(host in dev_markers for host in self.allowed_hosts):
            raise ValueError("production allowed hosts must be explicit non-local hostnames")
        if "*" in self.cors_allowed_origins or any(
            marker in origin for marker in dev_markers for origin in self.cors_allowed_origins
        ):
            raise ValueError("production CORS origins must be explicit non-local origins")
        if self.log_level.strip().upper() == "DEBUG":
            raise ValueError("production log level must not be DEBUG")
        if "localhost" in self.database_url or "127.0.0.1" in self.database_url:
            raise ValueError("production database URL must not point at localhost")
        if "docscope:docscope@" in self.database_url:
            raise ValueError("production database URL must not use local default credentials")
        if "localhost" in self.redis_url or "127.0.0.1" in self.redis_url:
            raise ValueError("production Redis URL must not point at localhost")
        if self.s3_endpoint_url.startswith("http://localhost") or self.s3_endpoint_url.startswith(
            "http://127.0.0.1"
        ):
            raise ValueError("production object storage endpoint must not point at localhost")
        if self.s3_access_key_id == "docscope" or self.s3_secret_access_key == (
            "docscope-local-password"
        ):
            raise ValueError("production object storage credentials must not use local defaults")
        if self.s3_auto_create_bucket:
            raise ValueError("production must not auto-create object-storage buckets")


@lru_cache
def get_settings() -> Settings:
    return Settings()
