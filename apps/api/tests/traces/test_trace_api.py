from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from docscope_api.application.traces import (
    PersistedTrace,
    TraceConflictError,
    TraceIngestionCommand,
    TraceIngestionService,
)
from docscope_api.config import Settings
from docscope_api.main import create_app
from docscope_domain import ArtifactId, PipelineExecutionId, TraceId


class FakeTraceService(TraceIngestionService):
    def __init__(self, *, conflict: bool = False) -> None:
        self.conflict = conflict

    def ingest(self, command: TraceIngestionCommand) -> PersistedTrace:
        if self.conflict:
            raise TraceConflictError("same trace identity or idempotency key has different body")
        return PersistedTrace(
            execution_id=PipelineExecutionId("run_1"),
            trace_id=TraceId("trace_1"),
            raw_artifact_id=ArtifactId("artifact_raw"),
            normalized_artifact_id=ArtifactId("artifact_normalized"),
            created=True,
        )


def _payload() -> dict[str, object]:
    return {
        "schema_version": 1,
        "trace_id": "trace_1",
        "execution_id": "run_1",
        "organization_id": "org_1",
        "project_id": "project_1",
        "document_id": "document_1",
        "pipeline": {
            "name": "Invoice Extractor",
            "version_key": "v1",
            "engine_name": "external",
            "engine_version": "2026.08",
        },
        "status": "succeeded",
        "started_at": datetime(2026, 8, 8, 12, tzinfo=UTC).isoformat(),
        "finished_at": datetime(2026, 8, 8, 12, 0, 2, tzinfo=UTC).isoformat(),
        "stages": [
            {
                "stage_id": "stage_ocr",
                "type": "ocr",
                "order": 1,
                "status": "succeeded",
                "started_at": datetime(2026, 8, 8, 12, tzinfo=UTC).isoformat(),
                "finished_at": datetime(2026, 8, 8, 12, 0, 1, tzinfo=UTC).isoformat(),
                "metadata": {},
            }
        ],
    }


def test_trace_schema_endpoint_exposes_versioned_contract() -> None:
    client = TestClient(create_app(Settings(environment="test")))

    response = client.get("/api/v1/projects/project_1/trace-schema")

    assert response.status_code == 200
    assert response.json()["schema_version"] == 1
    assert "ocr" in response.json()["stage_types"]


def test_trace_ingestion_endpoint_accepts_valid_payload() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            trace_service_factory=lambda: FakeTraceService(),
        )
    )

    response = client.post(
        "/api/v1/projects/project_1/traces",
        json=_payload(),
        headers={"Idempotency-Key": "idem_1"},
    )

    assert response.status_code == 201
    assert response.json()["run_id"] == "run_1"
    assert response.json()["idempotent_replay"] is False


def test_trace_ingestion_requires_idempotency_key() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            trace_service_factory=lambda: FakeTraceService(),
        )
    )

    response = client.post("/api/v1/projects/project_1/traces", json=_payload())

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_FAILED"


def test_trace_ingestion_conflict_uses_documented_error_envelope() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            trace_service_factory=lambda: FakeTraceService(conflict=True),
        )
    )

    response = client.post(
        "/api/v1/projects/project_1/traces",
        json=_payload(),
        headers={"Idempotency-Key": "idem_1"},
    )

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "IDEMPOTENCY_CONFLICT"
