from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal

from fastapi.testclient import TestClient

from docscope_api.application.evaluation import (
    EvaluationNotFoundError,
    EvaluationValidationError,
    MetricDefinitionView,
    MetricRecordView,
    ValidationExecutionService,
    ValidationExecutionSummary,
    ValidationResultView,
    ValidatorCreateCommand,
    ValidatorDefinition,
)
from docscope_api.config import Settings
from docscope_api.main import create_app
from docscope_domain import OrganizationId, PipelineExecutionId, ProjectId, ProjectScope

NOW = datetime(2026, 8, 9, 11, tzinfo=UTC)
SCOPE = ProjectScope(OrganizationId("org_p08_api"), ProjectId("project_p08_api"))


class FakeEvaluationService(ValidationExecutionService):
    def __init__(
        self,
        *,
        not_found: bool = False,
        invalid: bool = False,
    ) -> None:
        self.not_found = not_found
        self.invalid = invalid
        self.create_commands: list[ValidatorCreateCommand] = []

    def create_validator(
        self, command: ValidatorCreateCommand, *, created_at: datetime | None = None
    ) -> ValidatorDefinition:
        if self.invalid:
            raise EvaluationValidationError("bad config")
        self.create_commands.append(command)
        return _validator(command)

    def list_validators(self, project_id: ProjectId) -> tuple[ValidatorDefinition, ...]:
        if self.not_found:
            raise EvaluationNotFoundError("project was not found")
        return (_validator(),)

    def list_metric_definitions(self, project_id: ProjectId) -> tuple[MetricDefinitionView, ...]:
        return (
            MetricDefinitionView(
                metric_definition_id="metric_definition_1",
                project_id=project_id.value,
                name="validator_pass_rate",
                version_key="v1",
                unit="percent",
                aggregation="document_weighted",
                config_schema={"numerator": "passed"},
                created_at=NOW,
            ),
        )

    def run_validators(
        self,
        project_id: ProjectId,
        run_id: PipelineExecutionId,
        *,
        executed_at: datetime | None = None,
    ) -> ValidationExecutionSummary:
        if self.not_found:
            raise EvaluationNotFoundError("run was not found")
        return ValidationExecutionSummary(
            project_id=project_id.value,
            document_id="document_1",
            run_id=run_id.value,
            executed_at=NOW,
            results=(_result(),),
            metrics=(_metric(),),
        )

    def list_validation_results(
        self, project_id: ProjectId, run_id: PipelineExecutionId
    ) -> tuple[ValidationResultView, ...]:
        return (_result(),)


def _validator(command: ValidatorCreateCommand | None = None) -> ValidatorDefinition:
    return ValidatorDefinition(
        validator_id="validator_1",
        scope=SCOPE,
        name=command.name if command else "Invoice number required",
        validator_type=command.validator_type if command else "required_field",
        validator_scope=command.validator_scope if command else "field",
        severity=command.severity if command else "error",
        config=command.config if command else {"field_key": "invoice_number"},
        plugin_version_id=None,
        enabled=True,
        version=1,
        created_at=NOW,
        updated_at=NOW,
    )


def _result() -> ValidationResultView:
    return ValidationResultView(
        result_id="validation_1",
        project_id="project_p08_api",
        document_id="document_1",
        run_id="run_1",
        validator_id="validator_1",
        status="passed",
        severity="error",
        message="Required field invoice_number is present",
        evidence={"references": [{"type": "field", "id": "field_1"}]},
        created_at=NOW,
    )


def _metric() -> MetricRecordView:
    return MetricRecordView(
        metric_id="metric_1",
        name="validator_pass_rate",
        metric_definition_id="metric_definition_1",
        value=Decimal("100.000000"),
        unit="percent",
        dimensions={"validator_count": 1},
        created_at=NOW,
    )


def test_list_validators_returns_project_scoped_items() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            evaluation_service_factory=lambda: FakeEvaluationService(),
        )
    )

    response = client.get("/api/v1/projects/project_p08_api/validators")

    assert response.status_code == 200
    assert response.json()["items"][0]["validator_id"] == "validator_1"


def test_create_validator_uses_documented_error_envelope_for_invalid_config() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            evaluation_service_factory=lambda: FakeEvaluationService(invalid=True),
        )
    )

    response = client.post(
        "/api/v1/projects/project_p08_api/validators",
        json={
            "name": "Bad",
            "type": "regex",
            "scope": "field",
            "severity": "error",
            "config": {"field_key": "invoice_number", "pattern": "["},
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "VALIDATION_FAILED"


def test_run_validation_returns_results_and_metrics() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            evaluation_service_factory=lambda: FakeEvaluationService(),
        )
    )

    response = client.post("/api/v1/projects/project_p08_api/runs/run_1/validation-runs")

    assert response.status_code == 200
    body = response.json()
    assert body["results"][0]["status"] == "passed"
    assert body["metrics"][0]["name"] == "validator_pass_rate"


def test_missing_run_returns_not_found_envelope() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            evaluation_service_factory=lambda: FakeEvaluationService(not_found=True),
        )
    )

    response = client.post("/api/v1/projects/project_p08_api/runs/missing/validation-runs")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "NOT_FOUND"


def test_validation_results_endpoint_lists_persisted_results() -> None:
    client = TestClient(
        create_app(
            Settings(environment="test"),
            evaluation_service_factory=lambda: FakeEvaluationService(),
        )
    )

    response = client.get("/api/v1/projects/project_p08_api/runs/run_1/validation-results")

    assert response.status_code == 200
    assert response.json()["items"][0]["evidence"]["references"][0]["id"] == "field_1"
