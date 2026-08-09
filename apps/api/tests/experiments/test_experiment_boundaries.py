from __future__ import annotations

from pathlib import Path


def test_experiment_application_layer_does_not_import_framework_or_infrastructure() -> None:
    source = Path("apps/api/docscope_api/application/experiments.py").read_text(
        encoding="utf-8"
    )

    forbidden_imports = (
        "fastapi",
        "sqlalchemy",
        "boto3",
        "celery",
        "docscope_api.infrastructure",
    )

    assert all(forbidden not in source for forbidden in forbidden_imports)
