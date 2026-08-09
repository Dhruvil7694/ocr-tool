from __future__ import annotations

from datetime import UTC, datetime

from fastapi.testclient import TestClient

from docscope_api.application.ai_analysis import (
    AiAnalysisCreateCommand,
    AiAnalysisNotFoundError,
    AiAnalysisView,
    AiFailureAnalysisService,
)
from docscope_api.config import Settings
from docscope_api.main import create_app
from docscope_domain import ProjectId

NOW = datetime(2026, 8, 9, 23, 30, tzinfo=UTC)


class FakeAiAnalysisService(AiFailureAnalysisService):
    def __init__(self, *, not_found: bool = False) -> None:
        self.not_found = not_found
        self.commands: list[AiAnalysisCreateCommand] = []

    def create_analysis(
        self,
        command: AiAnalysisCreateCommand,
        *,
        created_at: datetime | None = None,
    ) -> AiAnalysisView:
        self.commands.append(command)
        if self.not_found:
            raise AiAnalysisNotFoundError("run was not found")
        return _analysis(command.project_id.value, command.run_id)

    def list_analyses(self, project_id: ProjectId, run_id: str) -> tuple[AiAnalysisView, ...]:
        return (_analysis(project_id.value, run_id),)

    def analysis_detail(self, project_id: ProjectId, analysis_id: str) -> AiAnalysisView:
        if self.not_found:
            raise AiAnalysisNotFoundError("AI analysis was not found")
        return _analysis(project_id.value, "run_api", analysis_id=analysis_id)


def test_ai_analysis_api_create_list_and_detail() -> None:
    fake = FakeAiAnalysisService()
    client = TestClient(
        create_app(
            Settings(environment="test"),
            ai_analysis_service_factory=lambda: fake,
        )
    )

    created = client.post(
        "/api/v1/runs/run_api/ai-analyses?project_id=project_api",
        headers={"Idempotency-Key": "idem-api"},
        json={
            "analysis_type": "validation_failure",
            "validation_result_id": "validation_api",
            "created_by_user_id": "user_api",
            "user_request": "Explain the failure.",
        },
    )
    listed = client.get("/api/v1/runs/run_api/ai-analyses?project_id=project_api")
    detail = client.get("/api/v1/ai-analyses/analysis_api?project_id=project_api")

    assert created.status_code == 201
    assert created.json()["status"] == "completed"
    assert fake.commands[0].idempotency_key == "idem-api"
    assert fake.commands[0].analysis_type.value == "validation_failure"
    assert listed.status_code == 200
    assert listed.json()["items"][0]["analysis_id"] == "analysis_api"
    assert detail.status_code == 200
    assert detail.json()["citations"][0]["evidence_ref_id"] == "validation_result:validation_api"


def test_ai_analysis_create_requires_idempotency_key() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            ai_analysis_service_factory=lambda: FakeAiAnalysisService(),
        )
    )

    response = client.post(
        "/api/v1/runs/run_api/ai-analyses?project_id=project_api",
        json={"created_by_user_id": "user_api"},
    )

    assert response.status_code == 400
    assert response.json()["error"]["code"] == "IDEMPOTENCY_KEY_REQUIRED"


def test_ai_analysis_api_returns_standard_not_found_envelope() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            ai_analysis_service_factory=lambda: FakeAiAnalysisService(not_found=True),
        )
    )

    response = client.get("/api/v1/ai-analyses/missing?project_id=project_api")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def _analysis(project_id: str, run_id: str, *, analysis_id: str = "analysis_api") -> AiAnalysisView:
    return AiAnalysisView(
        analysis_id=analysis_id,
        analysis_type="validation_failure",
        status="completed",
        project_id=project_id,
        document_id="document_api",
        run_id=run_id,
        validation_result_id="validation_api",
        summary="Validation failure is grounded in retained evidence.",
        observed_facts=(
            {
                "text": "The validator failed.",
                "evidence_refs": ["validation_result:validation_api"],
            },
        ),
        likely_causes=(
            {
                "description": "The extracted field was empty.",
                "confidence": "medium",
                "evidence_refs": ["field:field_api"],
            },
        ),
        confidence="medium",
        evidence_refs=(
            {
                "evidence_ref_id": "validation_result:validation_api",
                "source_type": "validation_result",
                "source_id": "validation_api",
                "summary": "Validation failed",
                "excerpt": {},
            },
        ),
        recommended_investigations=(
            {
                "text": "Inspect the field extraction evidence.",
                "evidence_refs": ["field:field_api"],
            },
        ),
        recommended_fixes=(),
        limitations=(),
        citations=({"evidence_ref_id": "validation_result:validation_api", "note": None},),
        provider="test-provider",
        model="test-model",
        model_version="2026-08-09",
        prompt_version_id="prompt_version_api",
        prompt_version_key="docscope-ai-failure-analysis-v1",
        analysis_schema_version="p12.ai_failure_analysis.v1",
        evidence_pack_hash="sha256:" + "a" * 64,
        input_artifact_id="artifact_input_api",
        output_artifact_id="artifact_output_api",
        token_usage={"input_tokens": 10, "output_tokens": 5},
        cost_cents=1,
        created_at=NOW,
        request_hash="sha256:" + "b" * 64,
    )
