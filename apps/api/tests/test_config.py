import pytest
from pydantic import ValidationError

from docscope_api.config import Settings


def test_settings_have_safe_local_defaults() -> None:
    settings = Settings()

    assert settings.environment == "local"
    assert settings.database_url.startswith("postgresql+psycopg://")
    assert settings.redis_url.startswith("redis://")
    assert settings.s3_bucket == "docscope-local"


def test_required_string_settings_reject_empty_values() -> None:
    with pytest.raises(ValidationError):
        Settings(database_url=" ")


def test_production_rejects_local_defaults_and_auto_bucket_creation() -> None:
    with pytest.raises(ValidationError):
        Settings(environment="production")


def test_production_accepts_explicit_non_local_runtime_configuration() -> None:
    settings = Settings(
        environment="production",
        allowed_hosts=("api.docscope.example",),
        cors_allowed_origins=("https://app.docscope.example",),
        database_url="postgresql+psycopg://prod_user:secret@postgres.internal/docscope",
        redis_url="rediss://:secret@redis.internal:6379/0",
        s3_endpoint_url="https://object-storage.example",
        s3_access_key_id="prod-access-key",
        s3_secret_access_key="prod-secret-key",
        s3_auto_create_bucket=False,
        security_enable_hsts=True,
    )

    assert settings.environment == "production"
    assert settings.s3_auto_create_bucket is False


def test_external_ai_provider_requires_secret_when_enabled() -> None:
    with pytest.raises(ValidationError):
        Settings(ai_external_provider_enabled=True)


def test_cors_credentials_reject_wildcard_origin() -> None:
    with pytest.raises(ValidationError):
        Settings(cors_allowed_origins=("*",), cors_allow_credentials=True)
