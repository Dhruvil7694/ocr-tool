from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for the P01 service skeleton."""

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
        "api_host",
    )
    @classmethod
    def require_non_empty(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("setting must not be empty")
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
