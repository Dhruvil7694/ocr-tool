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
