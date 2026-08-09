"""P08 deterministic evaluation foundation."""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal, InvalidOperation
from enum import StrEnum
from typing import Protocol

from docscope_domain import DocumentId, PipelineExecutionId, ProjectId, ProjectScope


class ValidatorType(StrEnum):
    REQUIRED_FIELD = "required_field"
    REGEX = "regex"
    DATE = "date"
    CURRENCY = "currency"
    SUBTOTAL = "subtotal"
    DUPLICATE = "duplicate"
    INTEGRITY = "integrity"


class ValidatorScope(StrEnum):
    FIELD = "field"
    TABLE = "table"
    PAGE = "page"
    DOCUMENT = "document"
    RUN = "run"


class ValidationStatus(StrEnum):
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"


class ValidationSeverity(StrEnum):
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


class EvaluationError(Exception):
    code = "EVALUATION_ERROR"


class EvaluationValidationError(EvaluationError):
    code = "VALIDATION_FAILED"


class EvaluationNotFoundError(EvaluationError):
    code = "NOT_FOUND"


@dataclass(frozen=True, slots=True)
class EvidenceField:
    field_id: str
    field_key: str
    field_label: str
    value_text: str | None
    normalized_value: object | None
    value_type: str
    confidence: float | None
    page_id: str | None
    bbox_id: str | None


@dataclass(frozen=True, slots=True)
class EvidenceTable:
    table_id: str
    page_id: str
    row_count: int
    column_count: int
    label: str | None
    cells_artifact_id: str | None


@dataclass(frozen=True, slots=True)
class RunEvidenceBundle:
    scope: ProjectScope
    document_id: DocumentId
    run_id: PipelineExecutionId
    run_status: str
    document_page_count: int
    page_ids: tuple[str, ...]
    raw_output_artifact_id: str | None
    normalized_output_artifact_id: str | None
    fields: tuple[EvidenceField, ...]
    tables: tuple[EvidenceTable, ...]
    artifact_ids: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class ValidatorDefinition:
    validator_id: str
    scope: ProjectScope
    name: str
    validator_type: str
    validator_scope: str
    severity: str
    config: Mapping[str, object]
    plugin_version_id: str | None
    enabled: bool
    version: int
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class ValidatorCreateCommand:
    project_id: ProjectId
    name: str
    validator_type: str
    validator_scope: str
    severity: str
    config: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ValidationResultDraft:
    result_id: str
    scope: ProjectScope
    document_id: DocumentId
    run_id: PipelineExecutionId
    validator_id: str
    plugin_version_id: str | None
    status: ValidationStatus
    severity: ValidationSeverity
    message: str
    evidence: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class ValidationResultView:
    result_id: str
    project_id: str
    document_id: str
    run_id: str
    validator_id: str | None
    status: str
    severity: str
    message: str
    evidence: Mapping[str, object]
    created_at: datetime


@dataclass(frozen=True, slots=True)
class MetricDefinitionView:
    metric_definition_id: str
    project_id: str | None
    name: str
    version_key: str
    unit: str
    aggregation: str
    config_schema: Mapping[str, object]
    created_at: datetime


@dataclass(frozen=True, slots=True)
class MetricRecordDraft:
    metric_id: str
    scope: ProjectScope
    document_id: DocumentId
    run_id: PipelineExecutionId
    name: str
    metric_definition_id: str
    value: Decimal
    unit: str
    dimensions: Mapping[str, object]


@dataclass(frozen=True, slots=True)
class MetricRecordView:
    metric_id: str
    name: str
    metric_definition_id: str | None
    value: Decimal
    unit: str
    dimensions: Mapping[str, object] | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ValidationExecutionSummary:
    project_id: str
    document_id: str
    run_id: str
    executed_at: datetime
    results: tuple[ValidationResultView, ...]
    metrics: tuple[MetricRecordView, ...]


class EvaluationStore(Protocol):
    def project_scope(self, project_id: ProjectId) -> ProjectScope | None:
        """Return active project scope."""

    def create_validator(
        self,
        command: ValidatorCreateCommand,
        scope: ProjectScope,
        *,
        created_at: datetime,
    ) -> ValidatorDefinition:
        """Persist a validator definition."""

    def list_validators(self, project_id: ProjectId) -> tuple[ValidatorDefinition, ...]:
        """List validators for a project."""

    def run_evidence(
        self, project_id: ProjectId, run_id: PipelineExecutionId
    ) -> RunEvidenceBundle | None:
        """Load the read-only evidence bundle for an ingested run."""

    def ensure_metric_definitions(
        self, scope: ProjectScope, *, created_at: datetime
    ) -> tuple[MetricDefinitionView, ...]:
        """Create or return P08 built-in metric definitions."""

    def list_metric_definitions(self, project_id: ProjectId) -> tuple[MetricDefinitionView, ...]:
        """List metric definitions available to the project."""

    def persist_validation_execution(
        self,
        summary: ValidationExecutionSummary,
        result_drafts: Sequence[ValidationResultDraft],
        metric_drafts: Sequence[MetricRecordDraft],
    ) -> ValidationExecutionSummary:
        """Persist results and metrics, returning stored rows."""

    def list_validation_results(
        self, project_id: ProjectId, run_id: PipelineExecutionId
    ) -> tuple[ValidationResultView, ...]:
        """List persisted validation results for a run."""


class ValidationExecutionService:
    def __init__(self, store: EvaluationStore) -> None:
        self._store = store

    def create_validator(
        self, command: ValidatorCreateCommand, *, created_at: datetime | None = None
    ) -> ValidatorDefinition:
        scope = self._require_scope(command.project_id)
        validate_validator_definition(
            validator_type=command.validator_type,
            validator_scope=command.validator_scope,
            severity=command.severity,
            config=command.config,
        )
        return self._store.create_validator(
            command,
            scope,
            created_at=created_at or datetime.now(tz=UTC),
        )

    def list_validators(self, project_id: ProjectId) -> tuple[ValidatorDefinition, ...]:
        self._require_scope(project_id)
        return self._store.list_validators(project_id)

    def list_metric_definitions(self, project_id: ProjectId) -> tuple[MetricDefinitionView, ...]:
        scope = self._require_scope(project_id)
        return self._store.ensure_metric_definitions(scope, created_at=datetime.now(tz=UTC))

    def run_validators(
        self,
        project_id: ProjectId,
        run_id: PipelineExecutionId,
        *,
        executed_at: datetime | None = None,
    ) -> ValidationExecutionSummary:
        scope = self._require_scope(project_id)
        bundle = self._store.run_evidence(project_id, run_id)
        if bundle is None:
            raise EvaluationNotFoundError(f"run {run_id.value} was not found")
        if bundle.scope != scope:
            raise EvaluationNotFoundError(f"run {run_id.value} was not found")

        now = executed_at or datetime.now(tz=UTC)
        validators = tuple(item for item in self._store.list_validators(project_id) if item.enabled)
        metric_definitions = self._store.ensure_metric_definitions(scope, created_at=now)
        result_drafts = tuple(
            execute_validator(validator, bundle, executed_at=now) for validator in validators
        )
        metric_drafts = _metric_drafts(
            scope=scope,
            bundle=bundle,
            definitions=metric_definitions,
            results=result_drafts,
        )
        empty_summary = ValidationExecutionSummary(
            project_id=scope.project_id.value,
            document_id=bundle.document_id.value,
            run_id=bundle.run_id.value,
            executed_at=now,
            results=(),
            metrics=(),
        )
        return self._store.persist_validation_execution(
            empty_summary,
            result_drafts,
            metric_drafts,
        )

    def list_validation_results(
        self, project_id: ProjectId, run_id: PipelineExecutionId
    ) -> tuple[ValidationResultView, ...]:
        self._require_scope(project_id)
        return self._store.list_validation_results(project_id, run_id)

    def _require_scope(self, project_id: ProjectId) -> ProjectScope:
        scope = self._store.project_scope(project_id)
        if scope is None:
            raise EvaluationNotFoundError(f"project {project_id.value} was not found")
        return scope


def validate_validator_definition(
    *,
    validator_type: str,
    validator_scope: str,
    severity: str,
    config: Mapping[str, object],
) -> None:
    _enum_value(ValidatorType, validator_type, "validator type")
    _enum_value(ValidatorScope, validator_scope, "validator scope")
    _enum_value(ValidationSeverity, severity, "severity")
    _validate_config(ValidatorType(validator_type), config)


def execute_validator(
    validator: ValidatorDefinition,
    bundle: RunEvidenceBundle,
    *,
    executed_at: datetime,
) -> ValidationResultDraft:
    try:
        validate_validator_definition(
            validator_type=validator.validator_type,
            validator_scope=validator.validator_scope,
            severity=validator.severity,
            config=validator.config,
        )
        result = _execute_valid_config(ValidatorType(validator.validator_type), validator, bundle)
    except EvaluationValidationError as error:
        result = _result(
            validator,
            bundle,
            status=ValidationStatus.ERROR,
            message=str(error),
            evidence={"reason": "invalid_validator_config", "references": ()},
        )
    return _with_execution_metadata(result, validator, executed_at)


def _execute_valid_config(
    validator_type: ValidatorType,
    validator: ValidatorDefinition,
    bundle: RunEvidenceBundle,
) -> ValidationResultDraft:
    handlers = {
        ValidatorType.REQUIRED_FIELD: _required_field,
        ValidatorType.REGEX: _regex,
        ValidatorType.DATE: _date,
        ValidatorType.CURRENCY: _currency,
        ValidatorType.SUBTOTAL: _subtotal,
        ValidatorType.DUPLICATE: _duplicate,
        ValidatorType.INTEGRITY: _integrity,
    }
    return handlers[validator_type](validator, bundle)


def _required_field(
    validator: ValidatorDefinition, bundle: RunEvidenceBundle
) -> ValidationResultDraft:
    field_key = _string_config(validator.config, "field_key")
    fields = _fields(bundle, field_key)
    refs = _field_refs(fields)
    if not fields:
        return _result(
            validator,
            bundle,
            status=ValidationStatus.FAILED,
            message=f"Required field {field_key} is missing",
            evidence={"field_key": field_key, "references": refs},
        )
    if any(_field_value(field) for field in fields):
        return _result(
            validator,
            bundle,
            status=ValidationStatus.PASSED,
            message=f"Required field {field_key} is present",
            evidence={"field_key": field_key, "references": refs},
        )
    return _result(
        validator,
        bundle,
        status=ValidationStatus.FAILED,
        message=f"Required field {field_key} has no value",
        evidence={"field_key": field_key, "references": refs},
    )


def _regex(validator: ValidatorDefinition, bundle: RunEvidenceBundle) -> ValidationResultDraft:
    field_key = _string_config(validator.config, "field_key")
    pattern = _string_config(validator.config, "pattern")
    full_match = bool(validator.config.get("full_match", False))
    flags = re.IGNORECASE if bool(validator.config.get("ignore_case", False)) else 0
    fields = _fields(bundle, field_key)
    if not fields:
        return _insufficient(validator, bundle, field_key=field_key)
    compiled = re.compile(pattern, flags=flags)
    for field in fields:
        value = _field_value(field)
        matched = compiled.fullmatch(value) if full_match else compiled.search(value)
        if value and matched:
            return _result(
                validator,
                bundle,
                status=ValidationStatus.PASSED,
                message=f"Field {field_key} matches pattern",
                evidence={
                    "field_key": field_key,
                    "pattern": pattern,
                    "references": _field_refs(fields),
                },
            )
    return _result(
        validator,
        bundle,
        status=ValidationStatus.FAILED,
        message=f"Field {field_key} does not match pattern",
        evidence={"field_key": field_key, "pattern": pattern, "references": _field_refs(fields)},
    )


def _date(validator: ValidatorDefinition, bundle: RunEvidenceBundle) -> ValidationResultDraft:
    field_key = _string_config(validator.config, "field_key")
    fields = _fields(bundle, field_key)
    if not fields:
        return _insufficient(validator, bundle, field_key=field_key)
    parsed = _parse_date(_field_value(fields[0]), validator.config)
    if parsed is None:
        return _result(
            validator,
            bundle,
            status=ValidationStatus.FAILED,
            message=f"Field {field_key} is not a valid date",
            evidence={"field_key": field_key, "references": _field_refs(fields)},
        )
    min_date = _config_date(validator.config, "min")
    max_date = _config_date(validator.config, "max")
    if min_date is not None and parsed < min_date:
        return _date_failed(
            validator,
            bundle,
            field_key,
            fields,
            f"before minimum {min_date.isoformat()}",
        )
    if max_date is not None and parsed > max_date:
        return _date_failed(
            validator,
            bundle,
            field_key,
            fields,
            f"after maximum {max_date.isoformat()}",
        )
    after_key = validator.config.get("after_field_key")
    if isinstance(after_key, str):
        other = _first_date(bundle, after_key, validator.config)
        if other is None:
            return _insufficient(validator, bundle, field_key=after_key)
        if parsed < other:
            return _date_failed(validator, bundle, field_key, fields, f"before {after_key}")
    before_key = validator.config.get("before_field_key")
    if isinstance(before_key, str):
        other = _first_date(bundle, before_key, validator.config)
        if other is None:
            return _insufficient(validator, bundle, field_key=before_key)
        if parsed > other:
            return _date_failed(validator, bundle, field_key, fields, f"after {before_key}")
    return _result(
        validator,
        bundle,
        status=ValidationStatus.PASSED,
        message=f"Field {field_key} is a valid date",
        evidence={
            "field_key": field_key,
            "date": parsed.isoformat(),
            "references": _field_refs(fields),
        },
    )


def _currency(validator: ValidatorDefinition, bundle: RunEvidenceBundle) -> ValidationResultDraft:
    field_key = _string_config(validator.config, "field_key")
    fields = _fields(bundle, field_key)
    if not fields:
        return _insufficient(validator, bundle, field_key=field_key)
    value = _parse_decimal(_field_value(fields[0]))
    if value is None:
        return _result(
            validator,
            bundle,
            status=ValidationStatus.FAILED,
            message=f"Field {field_key} is not a currency value",
            evidence={"field_key": field_key, "references": _field_refs(fields)},
        )
    if value < 0 and not bool(validator.config.get("allow_negative", False)):
        return _currency_failed(validator, bundle, field_key, fields, "is negative")
    decimal_places = validator.config.get("decimal_places")
    exponent = value.as_tuple().exponent
    actual_decimal_places = abs(exponent) if isinstance(exponent, int) else 0
    if isinstance(decimal_places, int) and actual_decimal_places > decimal_places:
        return _currency_failed(
            validator,
            bundle,
            field_key,
            fields,
            f"has more than {decimal_places} decimal places",
        )
    return _result(
        validator,
        bundle,
        status=ValidationStatus.PASSED,
        message=f"Field {field_key} is a valid currency value",
        evidence={
            "field_key": field_key,
            "numeric_value": str(value),
            "references": _field_refs(fields),
        },
    )


def _subtotal(validator: ValidatorDefinition, bundle: RunEvidenceBundle) -> ValidationResultDraft:
    total_key = _string_config(validator.config, "total_field_key")
    component_keys = _string_list_config(validator.config, "component_field_keys")
    tolerance = _decimal_config(validator.config, "tolerance", default=Decimal("0.01"))
    total_fields = _fields(bundle, total_key)
    if not total_fields:
        return _insufficient(validator, bundle, field_key=total_key)
    total_value = _parse_decimal(_field_value(total_fields[0]))
    component_values: list[Decimal] = []
    refs: list[Mapping[str, object]] = list(_field_refs(total_fields))
    for key in component_keys:
        fields = _fields(bundle, key)
        if not fields:
            return _insufficient(validator, bundle, field_key=key)
        value = _parse_decimal(_field_value(fields[0]))
        if value is None:
            return _result(
                validator,
                bundle,
                status=ValidationStatus.FAILED,
                message=f"Component field {key} is not numeric",
                evidence={"field_key": key, "references": _field_refs(fields)},
            )
        component_values.append(value)
        refs.extend(_field_refs(fields))
    if total_value is None:
        return _result(
            validator,
            bundle,
            status=ValidationStatus.FAILED,
            message=f"Total field {total_key} is not numeric",
            evidence={"field_key": total_key, "references": _field_refs(total_fields)},
        )
    expected = sum(component_values, Decimal("0"))
    delta = abs(total_value - expected)
    status_value = ValidationStatus.PASSED if delta <= tolerance else ValidationStatus.FAILED
    return _result(
        validator,
        bundle,
        status=status_value,
        message=(
            f"Subtotal {total_key} reconciles"
            if status_value is ValidationStatus.PASSED
            else f"Subtotal {total_key} differs by {delta}"
        ),
        evidence={
            "total_field_key": total_key,
            "component_field_keys": component_keys,
            "actual": str(total_value),
            "expected": str(expected),
            "delta": str(delta),
            "tolerance": str(tolerance),
            "references": tuple(refs),
        },
    )


def _duplicate(validator: ValidatorDefinition, bundle: RunEvidenceBundle) -> ValidationResultDraft:
    field_key = _string_config(validator.config, "field_key")
    fields = _fields(bundle, field_key)
    refs = _field_refs(fields)
    if len(fields) <= 1:
        return _result(
            validator,
            bundle,
            status=ValidationStatus.PASSED,
            message=f"Field {field_key} is not duplicated",
            evidence={"field_key": field_key, "references": refs},
        )
    counts = Counter(_normalize_duplicate_value(_field_value(field)) for field in fields)
    duplicated_values = tuple(value for value, count in sorted(counts.items()) if count > 1)
    if duplicated_values or bool(validator.config.get("fail_on_any_duplicate_key", True)):
        return _result(
            validator,
            bundle,
            status=ValidationStatus.FAILED,
            message=f"Field {field_key} has duplicate extractions",
            evidence={
                "field_key": field_key,
                "duplicate_values": duplicated_values,
                "references": refs,
            },
        )
    return _result(
        validator,
        bundle,
        status=ValidationStatus.PASSED,
        message=f"Field {field_key} duplicate values are acceptable",
        evidence={"field_key": field_key, "references": refs},
    )


def _integrity(validator: ValidatorDefinition, bundle: RunEvidenceBundle) -> ValidationResultDraft:
    checks = {
        "run_terminal": bundle.run_status in {"succeeded", "failed", "canceled"},
        "pages_present": bundle.document_page_count > 0 and len(bundle.page_ids) > 0,
        "normalized_artifact_present": bundle.normalized_output_artifact_id is not None,
    }
    failed = tuple(name for name, passed in checks.items() if not passed)
    status_value = ValidationStatus.PASSED if not failed else ValidationStatus.FAILED
    references: list[Mapping[str, object]] = []
    if bundle.normalized_output_artifact_id is not None:
        references.append(
            {
                "type": "artifact",
                "id": bundle.normalized_output_artifact_id,
                "role": "normalized_trace",
            }
        )
    references.extend({"type": "page", "id": page_id} for page_id in bundle.page_ids)
    return _result(
        validator,
        bundle,
        status=status_value,
        message="Run integrity checks passed" if not failed else "Run integrity checks failed",
        evidence={"checks": checks, "failed_checks": failed, "references": tuple(references)},
    )


def _validate_config(validator_type: ValidatorType, config: Mapping[str, object]) -> None:
    if validator_type in {
        ValidatorType.REQUIRED_FIELD,
        ValidatorType.REGEX,
        ValidatorType.DATE,
        ValidatorType.CURRENCY,
        ValidatorType.DUPLICATE,
    }:
        _string_config(config, "field_key")
    if validator_type is ValidatorType.REGEX:
        pattern = _string_config(config, "pattern")
        try:
            re.compile(pattern)
        except re.error as error:
            raise EvaluationValidationError(f"regex pattern is invalid: {error}") from error
    if validator_type is ValidatorType.SUBTOTAL:
        _string_config(config, "total_field_key")
        _string_list_config(config, "component_field_keys")
        _decimal_config(config, "tolerance", default=Decimal("0.01"))
    if validator_type is ValidatorType.DATE:
        _config_date(config, "min")
        _config_date(config, "max")
    if validator_type is ValidatorType.CURRENCY:
        decimal_places = config.get("decimal_places")
        if decimal_places is not None and (
            not isinstance(decimal_places, int) or decimal_places < 0
        ):
            raise EvaluationValidationError("decimal_places must be a non-negative integer")


def _metric_drafts(
    *,
    scope: ProjectScope,
    bundle: RunEvidenceBundle,
    definitions: Sequence[MetricDefinitionView],
    results: Sequence[ValidationResultDraft],
) -> tuple[MetricRecordDraft, ...]:
    definitions_by_name = {definition.name: definition for definition in definitions}
    non_error_total = len(
        [result for result in results if result.status is not ValidationStatus.ERROR]
    )
    passed = len([result for result in results if result.status is ValidationStatus.PASSED])
    critical_total = len(
        [result for result in results if result.severity is ValidationSeverity.CRITICAL]
    )
    critical_failed = len(
        [
            result
            for result in results
            if result.severity is ValidationSeverity.CRITICAL
            and result.status in {ValidationStatus.FAILED, ValidationStatus.ERROR}
        ]
    )
    pass_rate = _percent(passed, non_error_total)
    critical_failure_rate = _percent(critical_failed, critical_total)
    return tuple(
        _metric_draft(
            scope=scope,
            bundle=bundle,
            definition=definitions_by_name[name],
            value=value,
            dimensions={
                "validator_count": len(results),
                "passed_count": passed,
                "critical_validator_count": critical_total,
                "critical_failed_count": critical_failed,
            },
        )
        for name, value in (
            ("validator_pass_rate", pass_rate),
            ("critical_failure_rate", critical_failure_rate),
        )
        if name in definitions_by_name
    )


def _metric_draft(
    *,
    scope: ProjectScope,
    bundle: RunEvidenceBundle,
    definition: MetricDefinitionView,
    value: Decimal,
    dimensions: Mapping[str, object],
) -> MetricRecordDraft:
    return MetricRecordDraft(
        metric_id=_stable_id("metric", bundle.run_id.value, definition.metric_definition_id),
        scope=scope,
        document_id=bundle.document_id,
        run_id=bundle.run_id,
        name=definition.name,
        metric_definition_id=definition.metric_definition_id,
        value=value,
        unit=definition.unit,
        dimensions=dimensions,
    )


def _result(
    validator: ValidatorDefinition,
    bundle: RunEvidenceBundle,
    *,
    status: ValidationStatus,
    message: str,
    evidence: Mapping[str, object],
) -> ValidationResultDraft:
    return ValidationResultDraft(
        result_id=_stable_id(
            "validation",
            bundle.run_id.value,
            validator.validator_id,
            str(validator.version),
        ),
        scope=bundle.scope,
        document_id=bundle.document_id,
        run_id=bundle.run_id,
        validator_id=validator.validator_id,
        plugin_version_id=validator.plugin_version_id,
        status=status,
        severity=ValidationSeverity(validator.severity),
        message=message,
        evidence=evidence,
    )


def _with_execution_metadata(
    result: ValidationResultDraft,
    validator: ValidatorDefinition,
    executed_at: datetime,
) -> ValidationResultDraft:
    evidence = {
        **dict(result.evidence),
        "validator": {
            "id": validator.validator_id,
            "type": validator.validator_type,
            "scope": validator.validator_scope,
            "version": validator.version,
            "config": dict(validator.config),
        },
        "executed_at": executed_at.isoformat(),
    }
    return ValidationResultDraft(
        result_id=result.result_id,
        scope=result.scope,
        document_id=result.document_id,
        run_id=result.run_id,
        validator_id=result.validator_id,
        plugin_version_id=result.plugin_version_id,
        status=result.status,
        severity=result.severity,
        message=result.message,
        evidence=evidence,
    )


def _insufficient(
    validator: ValidatorDefinition, bundle: RunEvidenceBundle, *, field_key: str
) -> ValidationResultDraft:
    return _result(
        validator,
        bundle,
        status=ValidationStatus.SKIPPED,
        message=f"Insufficient evidence for field {field_key}",
        evidence={"reason": "insufficient_evidence", "field_key": field_key, "references": ()},
    )


def _date_failed(
    validator: ValidatorDefinition,
    bundle: RunEvidenceBundle,
    field_key: str,
    fields: Sequence[EvidenceField],
    reason: str,
) -> ValidationResultDraft:
    return _result(
        validator,
        bundle,
        status=ValidationStatus.FAILED,
        message=f"Field {field_key} is {reason}",
        evidence={"field_key": field_key, "reason": reason, "references": _field_refs(fields)},
    )


def _currency_failed(
    validator: ValidatorDefinition,
    bundle: RunEvidenceBundle,
    field_key: str,
    fields: Sequence[EvidenceField],
    reason: str,
) -> ValidationResultDraft:
    return _result(
        validator,
        bundle,
        status=ValidationStatus.FAILED,
        message=f"Field {field_key} {reason}",
        evidence={"field_key": field_key, "reason": reason, "references": _field_refs(fields)},
    )


def _enum_value(enum_type: type[StrEnum], value: str, label: str) -> None:
    try:
        enum_type(value)
    except ValueError as error:
        raise EvaluationValidationError(f"unsupported {label}: {value}") from error


def _string_config(config: Mapping[str, object], key: str) -> str:
    value = config.get(key)
    if not isinstance(value, str) or not value.strip():
        raise EvaluationValidationError(f"{key} must be a non-empty string")
    return value


def _string_list_config(config: Mapping[str, object], key: str) -> tuple[str, ...]:
    value = config.get(key)
    if not isinstance(value, list) or not value:
        raise EvaluationValidationError(f"{key} must be a non-empty list of strings")
    if any(not isinstance(item, str) or not item.strip() for item in value):
        raise EvaluationValidationError(f"{key} must contain only non-empty strings")
    return tuple(value)


def _decimal_config(
    config: Mapping[str, object], key: str, *, default: Decimal
) -> Decimal:
    value = config.get(key)
    if value is None:
        return default
    parsed = _parse_decimal(value)
    if parsed is None or parsed < 0:
        raise EvaluationValidationError(f"{key} must be a non-negative decimal")
    return parsed


def _config_date(config: Mapping[str, object], key: str) -> date | None:
    value = config.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise EvaluationValidationError(f"{key} must be an ISO date string")
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise EvaluationValidationError(f"{key} must be an ISO date string") from error


def _fields(bundle: RunEvidenceBundle, field_key: str) -> tuple[EvidenceField, ...]:
    return tuple(field for field in bundle.fields if field.field_key == field_key)


def _field_value(field: EvidenceField) -> str:
    if field.normalized_value is not None:
        return str(field.normalized_value).strip()
    if field.value_text is not None:
        return field.value_text.strip()
    return ""


def _field_refs(fields: Sequence[EvidenceField]) -> tuple[Mapping[str, object], ...]:
    return tuple(
        {
            "type": "field",
            "id": field.field_id,
            "field_key": field.field_key,
            "page_id": field.page_id,
            "bbox_id": field.bbox_id,
        }
        for field in fields
    )


def _parse_decimal(value: object) -> Decimal | None:
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int | float):
        return Decimal(str(value))
    if not isinstance(value, str):
        return None
    cleaned = value.strip().replace(",", "").replace("$", "").replace("€", "").replace("£", "")
    if not cleaned:
        return None
    try:
        return Decimal(cleaned)
    except InvalidOperation:
        return None


def _parse_date(value: str, config: Mapping[str, object]) -> date | None:
    if not value:
        return None
    formats = config.get("formats", ["%Y-%m-%d", "%m/%d/%Y", "%d/%m/%Y"])
    if not isinstance(formats, list):
        raise EvaluationValidationError("formats must be a list of date format strings")
    try:
        return date.fromisoformat(value)
    except ValueError:
        pass
    for date_format in formats:
        if not isinstance(date_format, str):
            raise EvaluationValidationError("formats must contain only strings")
        try:
            return datetime.strptime(value, date_format).date()
        except ValueError:
            continue
    return None


def _first_date(
    bundle: RunEvidenceBundle, field_key: str, config: Mapping[str, object]
) -> date | None:
    fields = _fields(bundle, field_key)
    if not fields:
        return None
    return _parse_date(_field_value(fields[0]), config)


def _normalize_duplicate_value(value: str) -> str:
    return " ".join(value.strip().lower().split())


def _percent(numerator: int, denominator: int) -> Decimal:
    if denominator == 0:
        return Decimal("0")
    return (Decimal(numerator) / Decimal(denominator) * Decimal("100")).quantize(
        Decimal("0.000001")
    )


def _stable_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()[:32]
    return f"{prefix}_{digest}"
