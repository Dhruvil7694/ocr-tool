from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from typing import cast

import pytest

from docscope_api.application.evaluation import (
    EvaluationValidationError,
    EvidenceField,
    EvidenceTable,
    RunEvidenceBundle,
    ValidationStatus,
    ValidatorDefinition,
    execute_validator,
    validate_validator_definition,
)
from docscope_domain import DocumentId, OrganizationId, PipelineExecutionId, ProjectId, ProjectScope

NOW = datetime(2026, 8, 9, 10, tzinfo=UTC)
SCOPE = ProjectScope(OrganizationId("org_p08_unit"), ProjectId("project_p08_unit"))


def _bundle(
    *fields: EvidenceField, normalized_artifact_id: str | None = "artifact_normalized"
) -> RunEvidenceBundle:
    return RunEvidenceBundle(
        scope=SCOPE,
        document_id=DocumentId("document_p08_unit"),
        run_id=PipelineExecutionId("run_p08_unit"),
        run_status="succeeded",
        document_page_count=1,
        page_ids=("page_1",),
        raw_output_artifact_id="artifact_raw",
        normalized_output_artifact_id=normalized_artifact_id,
        fields=fields,
        tables=(EvidenceTable("table_1", "page_1", 2, 2, "Items", None),),
        artifact_ids=("artifact_raw", "artifact_normalized"),
    )


def _field(field_id: str, key: str, value: object, *, value_type: str = "string") -> EvidenceField:
    return EvidenceField(
        field_id=field_id,
        field_key=key,
        field_label=key.replace("_", " ").title(),
        value_text=str(value) if value is not None else None,
        normalized_value=value,
        value_type=value_type,
        confidence=0.99,
        page_id="page_1",
        bbox_id=f"box_{field_id}",
    )


def _validator(
    validator_type: str, config: dict[str, object], *, severity: str = "error"
) -> ValidatorDefinition:
    return ValidatorDefinition(
        validator_id=f"validator_{validator_type}",
        scope=SCOPE,
        name=validator_type,
        validator_type=validator_type,
        validator_scope="field",
        severity=severity,
        config=config,
        plugin_version_id=None,
        enabled=True,
        version=1,
        created_at=NOW,
        updated_at=NOW,
    )


def test_required_field_passes_and_is_deterministic() -> None:
    validator = _validator("required_field", {"field_key": "invoice_number"})
    bundle = _bundle(_field("field_invoice", "invoice_number", "INV-001"))

    first = execute_validator(validator, bundle, executed_at=NOW)
    second = execute_validator(validator, bundle, executed_at=NOW)

    assert first == second
    assert first.status is ValidationStatus.PASSED
    references = cast(Sequence[Mapping[str, object]], first.evidence["references"])
    assert references[0]["id"] == "field_invoice"


def test_required_field_fails_when_missing() -> None:
    result = execute_validator(
        _validator("required_field", {"field_key": "invoice_number"}),
        _bundle(),
        executed_at=NOW,
    )

    assert result.status is ValidationStatus.FAILED
    assert "missing" in result.message


def test_regex_rejects_invalid_config_before_persistence() -> None:
    with pytest.raises(EvaluationValidationError):
        validate_validator_definition(
            validator_type="regex",
            validator_scope="field",
            severity="error",
            config={"field_key": "invoice_number", "pattern": "["},
        )


def test_regex_failure_cites_field_evidence() -> None:
    result = execute_validator(
        _validator("regex", {"field_key": "invoice_number", "pattern": r"^INV-\d{3}$"}),
        _bundle(_field("field_invoice", "invoice_number", "BAD")),
        executed_at=NOW,
    )

    assert result.status is ValidationStatus.FAILED
    references = cast(Sequence[Mapping[str, object]], result.evidence["references"])
    assert references[0]["field_key"] == "invoice_number"


def test_date_validator_supports_bounds_and_related_fields() -> None:
    result = execute_validator(
        _validator(
            "date",
            {"field_key": "due_date", "after_field_key": "invoice_date", "max": "2026-12-31"},
        ),
        _bundle(
            _field("field_invoice_date", "invoice_date", "2026-08-01", value_type="date"),
            _field("field_due_date", "due_date", "2026-08-31", value_type="date"),
        ),
        executed_at=NOW,
    )

    assert result.status is ValidationStatus.PASSED
    assert result.evidence["date"] == "2026-08-31"


def test_currency_validator_rejects_too_many_decimal_places() -> None:
    result = execute_validator(
        _validator("currency", {"field_key": "total", "decimal_places": 2}),
        _bundle(_field("field_total", "total", "$10.999", value_type="currency")),
        executed_at=NOW,
    )

    assert result.status is ValidationStatus.FAILED
    assert "decimal places" in result.message


def test_subtotal_validator_reconciles_components_with_tolerance() -> None:
    result = execute_validator(
        _validator(
            "subtotal",
            {
                "total_field_key": "total",
                "component_field_keys": ["subtotal", "tax"],
                "tolerance": "0.01",
            },
        ),
        _bundle(
            _field("field_subtotal", "subtotal", "100.00", value_type="currency"),
            _field("field_tax", "tax", "8.25", value_type="currency"),
            _field("field_total", "total", "108.25", value_type="currency"),
        ),
        executed_at=NOW,
    )

    assert result.status is ValidationStatus.PASSED
    assert result.evidence["expected"] == "108.25"


def test_duplicate_validator_fails_duplicate_key_extractions() -> None:
    result = execute_validator(
        _validator("duplicate", {"field_key": "invoice_number"}),
        _bundle(
            _field("field_invoice_1", "invoice_number", "INV-001"),
            _field("field_invoice_2", "invoice_number", "INV-001"),
        ),
        executed_at=NOW,
    )

    assert result.status is ValidationStatus.FAILED
    assert result.evidence["duplicate_values"] == ("inv-001",)


def test_integrity_validator_fails_missing_normalized_trace_artifact() -> None:
    result = execute_validator(
        _validator("integrity", {}),
        _bundle(normalized_artifact_id=None),
        executed_at=NOW,
    )

    assert result.status is ValidationStatus.FAILED
    failed_checks = cast(Sequence[str], result.evidence["failed_checks"])
    assert "normalized_artifact_present" in failed_checks


def test_missing_optional_evidence_is_skipped_with_explicit_reason() -> None:
    result = execute_validator(
        _validator("regex", {"field_key": "po_number", "pattern": r"^PO-\d+$"}),
        _bundle(),
        executed_at=NOW,
    )

    assert result.status is ValidationStatus.SKIPPED
    assert result.evidence["reason"] == "insufficient_evidence"
