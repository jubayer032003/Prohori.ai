import ast
from pathlib import Path

FORBIDDEN_PREFIXES = (
    "fastapi",
    "pydantic",
    "sqlalchemy",
    "asyncpg",
    "httpx",
    "requests",
    "openai",
    "groq",
    "google",
    "opentelemetry",
    "git",
    "kubernetes",
    "prohori.adapters",
    "prohori.api",
    "prohori.config",
    "prohori.worker",
)


def imported_modules(tree: ast.AST) -> set[str]:
    values: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            values.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            values.add(node.module)
    return values


def test_domain_has_no_forbidden_imports() -> None:
    domain = Path(__file__).parents[2] / "src" / "prohori" / "domain"
    violations: list[str] = []
    for source in domain.rglob("*.py"):
        tree = ast.parse(source.read_text(encoding="utf-8"), filename=str(source))
        for imported in imported_modules(tree):
            if imported.startswith(FORBIDDEN_PREFIXES):
                violations.append(f"{source.relative_to(domain)} imports {imported}")
    assert violations == []


def test_all_ten_mandatory_ports_are_protocols() -> None:
    from typing import Protocol

    from prohori.domain import ports

    names = {
        "IncidentCommand",
        "MetricsQuery",
        "LogQuery",
        "TraceQuery",
        "ChangeEvent",
        "Remediation",
        "Reasoning",
        "Notification",
        "AuditStore",
        "Clock",
    }
    assert names <= set(dir(ports))
    assert all(Protocol in getattr(ports, name).__mro__ for name in names)
