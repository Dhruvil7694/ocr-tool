from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from docscope_api.application.explorer import (
    ArtifactAccessView,
    ArtifactDetailView,
    ArtifactSummaryView,
    LineageGraphView,
    PipelineVersionView,
    ReplayStatusView,
    StageView,
    TraceDetailView,
    TraceExplorerAccessDeniedError,
    TraceExplorerNotFoundError,
    TraceExplorerService,
    TraceListPage,
    TraceListRequest,
    TraceSummary,
)
from docscope_api.config import Settings
from docscope_api.main import create_app
from docscope_domain import ArtifactId, PipelineExecutionId, ProjectId

NOW = datetime(2026, 8, 8, 14, tzinfo=UTC)


class FakeExplorerService(TraceExplorerService):
    def __init__(
        self,
        *,
        not_found: bool = False,
        access_denied: bool = False,
    ) -> None:
        self.not_found = not_found
        self.access_denied = access_denied
        self.requests: list[TraceListRequest] = []

    def list_traces(self, request: TraceListRequest) -> TraceListPage:
        self.requests.append(request)
        return TraceListPage(items=(_summary(),), next_cursor="cursor_2", has_more=True)

    def trace_detail(self, project_id: ProjectId, run_id: PipelineExecutionId) -> TraceDetailView:
        if self.not_found:
            raise TraceExplorerNotFoundError("run was not found")
        return TraceDetailView(
            summary=_summary(),
            pipeline=_summary_pipeline(),
            replay_status=ReplayStatusView(status="complete", missing_artifact_ids=()),
            stages=(
                StageView(
                    stage_id="stage_ocr",
                    stage_type="ocr",
                    order=1,
                    status="succeeded",
                    started_at=NOW,
                    finished_at=NOW,
                    duration_ms=0,
                    input_artifact_ids=("artifact_input",),
                    output_artifact_ids=("artifact_normalized",),
                    parent_stage_ids=(),
                    provider="external",
                    provider_version="1.0",
                    metadata={},
                    errors=(),
                    warnings=(),
                ),
            ),
            artifacts=(_artifact(),),
            fields=(),
            boxes=(),
            tables=(),
            lineage=LineageGraphView(nodes=(), edges=()),
            errors=(),
            warnings=(),
            metadata={},
        )

    def stage_detail(
        self,
        project_id: ProjectId,
        run_id: PipelineExecutionId,
        stage_id: str,
    ) -> StageView:
        return self.trace_detail(project_id, run_id).stages[0]

    def artifact_detail(self, project_id: ProjectId, artifact_id: ArtifactId) -> ArtifactDetailView:
        if self.not_found:
            raise TraceExplorerNotFoundError("artifact was not found")
        return ArtifactDetailView(
            artifact=_artifact(),
            lineage=LineageGraphView(nodes=(), edges=()),
            access_available=True,
        )

    def artifact_access(self, project_id: ProjectId, artifact_id: ArtifactId) -> ArtifactAccessView:
        if self.access_denied:
            raise TraceExplorerAccessDeniedError("read access denied")
        return ArtifactAccessView(
            artifact_id=artifact_id.value,
            mode="read",
            url="https://example.test/signed",
            expires_at=NOW,
        )


def _summary() -> TraceSummary:
    return TraceSummary(
        run_id="run_1",
        organization_id="org_1",
        project_id="project_1",
        document_id="document_1",
        document_filename="invoice.pdf",
        status="succeeded",
        engine_name="external",
        engine_version="2026.08",
        pipeline_version_id=None,
        external_run_id="idem_1",
        started_at=NOW,
        completed_at=NOW,
        duration_ms=0,
        error_code=None,
        error_message=None,
        artifact_count=2,
        field_count=1,
        box_count=1,
        table_count=1,
        created_at=NOW,
    )


def _summary_pipeline() -> PipelineVersionView:
    return PipelineVersionView(
        pipeline_version_id=None,
        name=None,
        version_key=None,
        engine_name="external",
        engine_version="2026.08",
        prompt_version_id=None,
        schema_version_id=None,
        plugin_version_id=None,
    )


def _artifact() -> ArtifactSummaryView:
    return ArtifactSummaryView(
        artifact_id="artifact_normalized",
        kind="normalized_trace",
        content_type="application/json",
        byte_size=100,
        checksum="sha256:" + "a" * 64,
        logical_role="normalized_trace",
        artifact_version=1,
        document_id="document_1",
        page_id=None,
        run_id="run_1",
        producer_type="trace_ingestion",
        producer_version="docscope-p06",
        created_at=NOW,
    )


def test_trace_list_endpoint_returns_cursor_page() -> None:
    fake = FakeExplorerService()
    client = TestClient(
        create_app(
            Settings(environment="test"),
            explorer_service_factory=lambda: fake,
        )
    )

    response = client.get("/api/v1/projects/project_1/traces?limit=10&provider=external")

    assert response.status_code == 200
    body = response.json()
    assert body["items"][0]["run_id"] == "run_1"
    assert body["nextCursor"] == "cursor_2"
    assert body["hasMore"] is True
    assert fake.requests[0].filters.provider == "external"


def test_trace_detail_endpoint_does_not_expose_storage_locator() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            explorer_service_factory=lambda: FakeExplorerService(),
        )
    )

    response = client.get("/api/v1/projects/project_1/runs/run_1")

    assert response.status_code == 200
    body_text = response.text
    assert "storage_uri" not in body_text
    assert "storage_locator" not in body_text
    assert response.json()["summary"]["run_id"] == "run_1"
    assert response.json()["stages"][0]["stage_id"] == "stage_ocr"


def test_missing_run_uses_documented_error_envelope() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            explorer_service_factory=lambda: FakeExplorerService(not_found=True),
        )
    )

    response = client.get("/api/v1/projects/project_1/runs/missing")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_invalid_cursor_is_rejected() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            explorer_service_factory=lambda: FakeExplorerService(),
        )
    )

    response = client.get("/api/v1/projects/project_1/traces?cursor=not-valid")

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "VALIDATION_FAILED"


def test_artifact_download_uses_access_denied_error() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            explorer_service_factory=lambda: FakeExplorerService(access_denied=True),
        )
    )

    response = client.get("/api/v1/projects/project_1/artifacts/artifact_normalized/download-url")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "ACCESS_DENIED"
