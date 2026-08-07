from __future__ import annotations

from datetime import timedelta
from io import BytesIO
from typing import Any, BinaryIO

import pytest
from botocore.exceptions import ClientError

from docscope_api.application.artifacts import (
    ArtifactIntegrityMismatch,
    ArtifactObjectNotFound,
    ArtifactStorageUnavailable,
    InvalidArtifactMetadata,
    SignedAccessMode,
    StorageLocator,
)
from docscope_api.infrastructure.storage.s3 import S3ArtifactStorage
from docscope_domain import Checksum


class FakeS3Client:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], dict[str, Any]] = {}
        self.buckets: set[str] = set()

    def head_bucket(self, *, Bucket: str) -> None:
        if Bucket not in self.buckets:
            raise ClientError({"Error": {"Code": "404"}}, "HeadBucket")

    def create_bucket(self, *, Bucket: str) -> None:
        self.buckets.add(Bucket)

    def put_object(
        self,
        *,
        Bucket: str,
        Key: str,
        Body: BinaryIO,
        ContentType: str,
        Metadata: dict[str, str],
    ) -> None:
        self.objects[(Bucket, Key)] = {
            "Body": Body.read(),
            "ContentType": ContentType,
            "Metadata": Metadata,
        }

    def head_object(self, *, Bucket: str, Key: str) -> dict[str, object]:
        try:
            stored = self.objects[(Bucket, Key)]
        except KeyError as error:
            raise ClientError({"Error": {"Code": "NoSuchKey"}}, "HeadObject") from error
        return {
            "ContentLength": len(stored["Body"]),
            "ContentType": stored["ContentType"],
            "Metadata": stored["Metadata"],
        }

    def get_object(self, *, Bucket: str, Key: str) -> dict[str, object]:
        metadata = self.head_object(Bucket=Bucket, Key=Key)
        metadata["Body"] = BytesIO(self.objects[(Bucket, Key)]["Body"])
        return metadata

    def delete_object(self, *, Bucket: str, Key: str) -> None:
        self.objects.pop((Bucket, Key), None)

    def generate_presigned_url(
        self, *, ClientMethod: str, Params: dict[str, str], ExpiresIn: int
    ) -> str:
        return f"https://signed.example/{ClientMethod}/{Params['Bucket']}/{Params['Key']}?ttl={ExpiresIn}"


def test_s3_adapter_streams_upload_and_persists_checksum_metadata() -> None:
    client = FakeS3Client()
    client.buckets.add("docscope-local")
    storage = S3ArtifactStorage(client=client, bucket="docscope-local")
    locator = StorageLocator("s3://docscope-local/artifacts/object")

    metadata = storage.put(locator, BytesIO(b"payload"), content_type="text/plain")

    assert metadata.content_length == 7
    assert metadata.checksum == storage.head(locator).checksum
    assert storage.open(locator).body.read() == b"payload"


def test_s3_adapter_rejects_integrity_mismatch_and_deletes_object() -> None:
    client = FakeS3Client()
    client.buckets.add("docscope-local")
    storage = S3ArtifactStorage(client=client, bucket="docscope-local")
    locator = StorageLocator("s3://docscope-local/artifacts/object")

    with pytest.raises(ArtifactIntegrityMismatch):
        storage.put(
            locator,
            BytesIO(b"payload"),
            content_type="text/plain",
            expected_checksum=Checksum("sha256", "0" * 64),
        )

    assert not storage.exists(locator)


def test_s3_adapter_translates_missing_object_without_leaking_vendor_error() -> None:
    storage = S3ArtifactStorage(client=FakeS3Client(), bucket="docscope-local")

    with pytest.raises(ArtifactObjectNotFound) as error_info:
        storage.head(StorageLocator("s3://docscope-local/artifacts/missing"))

    assert isinstance(error_info.value.__cause__, ClientError)


def test_s3_adapter_validates_metadata() -> None:
    client = FakeS3Client()
    client.buckets.add("docscope-local")
    storage = S3ArtifactStorage(client=client, bucket="docscope-local")

    with pytest.raises(InvalidArtifactMetadata):
        storage.put(
            StorageLocator("s3://docscope-local/artifacts/object"),
            BytesIO(b"payload"),
            content_type="text/plain",
            metadata={"bad key": "value"},
        )


def test_s3_adapter_bootstraps_bucket_only_when_allowed() -> None:
    client = FakeS3Client()
    storage = S3ArtifactStorage(client=client, bucket="docscope-local")

    with pytest.raises(ArtifactStorageUnavailable):
        storage.ensure_bucket(allow_create=False)

    storage.ensure_bucket(allow_create=True)
    assert "docscope-local" in client.buckets


def test_s3_adapter_generates_scoped_presigned_read_url() -> None:
    client = FakeS3Client()
    client.buckets.add("docscope-local")
    storage = S3ArtifactStorage(client=client, bucket="docscope-local")

    access = storage.presign(
        StorageLocator("s3://docscope-local/artifacts/object"),
        mode=SignedAccessMode.READ,
        expires_in=timedelta(seconds=60),
    )

    assert access.mode is SignedAccessMode.READ
    assert "get_object" in access.url
