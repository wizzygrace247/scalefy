# backend/engines/scalability/__init__.py
from engines.scalability.pagination import check_missing_pagination
from engines.scalability.sessions import check_in_memory_sessions
from engines.models import Finding
from engines.scalability.rate_limiting import check_missing_rate_limiting
from engines.scalability.background_task import check_sync_blocking_work
from engines.scalability.connection_pooling import check_connection_per_request

RULES = [
    check_missing_rate_limiting,
    check_missing_pagination,
    check_in_memory_sessions,
    check_sync_blocking_work,
    check_connection_per_request,
]

def run_scalability_engine(file_tree: list[dict], root_path: str) -> list[Finding]:
    findings = []
    for rule in RULES:
        findings.extend(rule(file_tree, root_path))
    return findings