import ast
from pathlib import Path

FORBIDDEN_IMPORT_ROOTS = {
    "alembic",
    "boto3",
    "botocore",
    "celery",
    "docscope_api",
    "fastapi",
    "httpx",
    "redis",
    "requests",
    "sqlalchemy",
    "starlette",
    "uvicorn",
}


def imported_roots(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"))
    roots: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            roots.update(alias.name.split(".", 1)[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            roots.add(node.module.split(".", 1)[0])
    return roots


def test_domain_package_has_no_framework_or_infrastructure_imports() -> None:
    domain_root = Path(__file__).parents[2] / "docscope_domain"
    violations: dict[str, set[str]] = {}

    for path in domain_root.rglob("*.py"):
        forbidden = imported_roots(path) & FORBIDDEN_IMPORT_ROOTS
        if forbidden:
            violations[str(path.relative_to(domain_root))] = forbidden

    assert violations == {}
