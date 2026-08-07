"""S3-compatible artifact storage adapter."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from tempfile import SpooledTemporaryFile
from typing import Any, BinaryIO

import boto3
from botocore.client import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError

from docscope_api.application.artifacts import (
    ArtifactIntegrityMismatch,
    ArtifactObjectNotFound,
    ArtifactPresignError,
    ArtifactStorageUnavailable,
    InvalidArtifactMetadata,
    ObjectMetadata,
    PresignedAccess,
    SignedAccessMode,
    StorageLocator,
    StoredObject,
)
from docscope_api.config import Settings
from docscope_api.infrastructure.storage.keys import parse_s3_locator
from docscope_domain import Checksum

_CHUNK_SIZE = 1024 * 1024


def _safe_metadata(metadata: Mapping[str, str] | None) -> dict[str, str]:
    safe: dict[str, str] = {}
    for key, value in (metadata or {}).items():
        if not key or any(char.isspace() for char in key):
            raise InvalidArtifactMetadata("metadata keys must be non-empty without whitespace")
        if any(char in key for char in "\r\n:"):
            raise InvalidArtifactMetadata("metadata keys contain unsupported characters")
        if "\r" in value or "\n" in value:
            raise InvalidArtifactMetadata("metadata values must be single-line strings")
        safe[key] = value
    return safe


def _client_error_code(error: ClientError) -> str:
    return str(error.response.get("Error", {}).get("Code", ""))


def _is_not_found(error: ClientError) -> bool:
    return _client_error_code(error) in {"404", "NoSuchKey", "NotFound", "NoSuchBucket"}


class S3ArtifactStorage:
    """Artifact storage implementation backed by S3-compatible object storage."""

    def __init__(self, *, client: Any, bucket: str) -> None:
        self._client = client
        self._bucket = bucket

    @classmethod
    def from_settings(cls, settings: Settings) -> S3ArtifactStorage:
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
        return cls(client=client, bucket=settings.s3_bucket)

    def ensure_bucket(self, *, allow_create: bool) -> None:
        try:
            self._client.head_bucket(Bucket=self._bucket)
            return
        except ClientError as error:
            if not allow_create or not _is_not_found(error):
                raise ArtifactStorageUnavailable("object-storage bucket is unavailable") from error
        except BotoCoreError as error:
            raise ArtifactStorageUnavailable("object storage is unavailable") from error

        try:
            self._client.create_bucket(Bucket=self._bucket)
        except (BotoCoreError, ClientError) as error:
            raise ArtifactStorageUnavailable(
                "object-storage bucket could not be created"
            ) from error

    def put(
        self,
        locator: StorageLocator,
        body: BinaryIO,
        *,
        content_type: str,
        expected_checksum: Checksum | None = None,
        expected_content_length: int | None = None,
        metadata: Mapping[str, str] | None = None,
    ) -> ObjectMetadata:
        bucket, key = parse_s3_locator(locator)
        if bucket != self._bucket:
            raise ArtifactStorageUnavailable("storage locator bucket does not match adapter bucket")
        safe_metadata = _safe_metadata(metadata)
        import hashlib

        hasher = hashlib.sha256()
        length = 0
        with SpooledTemporaryFile(max_size=_CHUNK_SIZE) as spool:
            while True:
                chunk = body.read(_CHUNK_SIZE)
                if not chunk:
                    break
                hasher.update(chunk)
                length += len(chunk)
                spool.write(chunk)
            checksum = Checksum("sha256", hasher.hexdigest())
            spool.seek(0)
            safe_metadata = {**safe_metadata, "sha256": checksum.value}
            try:
                self._client.put_object(
                    Bucket=bucket,
                    Key=key,
                    Body=spool,
                    ContentType=content_type,
                    Metadata=safe_metadata,
                )
            except (BotoCoreError, ClientError) as error:
                raise ArtifactStorageUnavailable("object upload failed") from error

        mismatch = False
        if expected_checksum is not None and expected_checksum != checksum:
            mismatch = True
        if expected_content_length is not None and expected_content_length != length:
            mismatch = True
        if mismatch:
            self.delete(locator)
            raise ArtifactIntegrityMismatch(
                "stored object did not match expected integrity metadata"
            )

        return ObjectMetadata(
            locator=locator,
            content_type=content_type,
            content_length=length,
            checksum=checksum,
            custom_metadata={**safe_metadata, "sha256": checksum.value},
        )

    def open(self, locator: StorageLocator) -> StoredObject:
        bucket, key = parse_s3_locator(locator)
        try:
            response = self._client.get_object(Bucket=bucket, Key=key)
        except ClientError as error:
            if _is_not_found(error):
                raise ArtifactObjectNotFound("artifact object was not found") from error
            raise ArtifactStorageUnavailable("object read failed") from error
        except BotoCoreError as error:
            raise ArtifactStorageUnavailable("object read failed") from error

        metadata = self._metadata_from_response(locator, response)
        return StoredObject(metadata=metadata, body=response["Body"])

    def head(self, locator: StorageLocator) -> ObjectMetadata:
        bucket, key = parse_s3_locator(locator)
        try:
            response = self._client.head_object(Bucket=bucket, Key=key)
        except ClientError as error:
            if _is_not_found(error):
                raise ArtifactObjectNotFound("artifact object was not found") from error
            raise ArtifactStorageUnavailable("object metadata lookup failed") from error
        except BotoCoreError as error:
            raise ArtifactStorageUnavailable("object metadata lookup failed") from error
        return self._metadata_from_response(locator, response)

    def exists(self, locator: StorageLocator) -> bool:
        try:
            self.head(locator)
            return True
        except ArtifactObjectNotFound:
            return False

    def delete(self, locator: StorageLocator) -> None:
        bucket, key = parse_s3_locator(locator)
        try:
            self._client.delete_object(Bucket=bucket, Key=key)
        except ClientError as error:
            if _is_not_found(error):
                return
            raise ArtifactStorageUnavailable("object delete failed") from error
        except BotoCoreError as error:
            raise ArtifactStorageUnavailable("object delete failed") from error

    def presign(
        self,
        locator: StorageLocator,
        *,
        mode: SignedAccessMode,
        expires_in: timedelta,
        content_type: str | None = None,
    ) -> PresignedAccess:
        bucket, key = parse_s3_locator(locator)
        if expires_in.total_seconds() <= 0:
            raise ArtifactPresignError("signed URL expiration must be positive")
        client_method = "get_object" if mode is SignedAccessMode.READ else "put_object"
        params: dict[str, Any] = {"Bucket": bucket, "Key": key}
        if mode is SignedAccessMode.WRITE and content_type is not None:
            params["ContentType"] = content_type
        try:
            url = self._client.generate_presigned_url(
                ClientMethod=client_method,
                Params=params,
                ExpiresIn=int(expires_in.total_seconds()),
            )
        except (BotoCoreError, ClientError) as error:
            raise ArtifactPresignError("signed URL generation failed") from error
        return PresignedAccess(
            url=url,
            mode=mode,
            expires_at=datetime.now(UTC) + expires_in,
        )

    def _metadata_from_response(
        self, locator: StorageLocator, response: Mapping[str, Any]
    ) -> ObjectMetadata:
        custom_metadata = dict(response.get("Metadata") or {})
        checksum_value = custom_metadata.get("sha256")
        if checksum_value is None:
            checksum_value = "0" * 64
        return ObjectMetadata(
            locator=locator,
            content_type=str(response.get("ContentType") or "application/octet-stream"),
            content_length=int(response.get("ContentLength") or 0),
            checksum=Checksum("sha256", checksum_value),
            custom_metadata=custom_metadata,
        )
