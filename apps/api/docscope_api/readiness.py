from collections.abc import Mapping

import boto3
from botocore.client import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError
from redis import Redis
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from docscope_api.config import Settings
from docscope_api.infrastructure.database.engine import create_configured_engine


def check_database(settings: Settings) -> bool:
    try:
        engine = create_configured_engine(settings)
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        engine.dispose()
        return True
    except SQLAlchemyError:
        return False


def check_redis(redis_url: str) -> bool:
    try:
        client = Redis.from_url(redis_url, socket_connect_timeout=2, socket_timeout=2)
        return bool(client.ping())
    except Exception:
        return False


def check_s3(settings: Settings) -> bool:
    try:
        client = boto3.client(
            "s3",
            endpoint_url=settings.s3_endpoint_url,
            aws_access_key_id=settings.s3_access_key_id,
            aws_secret_access_key=settings.s3_secret_access_key,
            region_name=settings.s3_region,
            config=BotoConfig(
                signature_version="s3v4",
                connect_timeout=settings.s3_connect_timeout_seconds,
                read_timeout=settings.s3_read_timeout_seconds,
            ),
        )
        client.head_bucket(Bucket=settings.s3_bucket)
        return True
    except (BotoCoreError, ClientError):
        return False


def check_readiness(settings: Settings) -> Mapping[str, bool]:
    ai_provider = (
        bool(settings.ai_external_provider_enabled and settings.ai_provider_api_key)
        if settings.ai_provider_required_for_readiness
        else True
    )
    return {
        "configuration": True,
        "database": check_database(settings),
        "redis": check_redis(settings.redis_url),
        "object_storage": check_s3(settings),
        "ai_provider": ai_provider,
    }
