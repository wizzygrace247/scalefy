import os
import re

from engines.models import Finding
from engines.scalability.route_context import is_in_route_handler

CONTEXT_WINDOW = 5  # lines to check before/after a query line

QUERY_SIGNATURES = {
    "python": [".objects.all()", "session.query(", ".all()", "SELECT *", ".select("],
    "javascript": [".find({})", ".findAll(", "SELECT *", ".select("],
    "typescript": [".find({})", ".findAll(", "SELECT *", ".find()", ".select("],
    "go": ["Find(&", "SELECT *"],
    "rust": [".load::<", "SELECT *"],
    "php": ["::all()", "SELECT *"],
    "ruby": [".all", "SELECT *"],
    "java": ["findAll()", "SELECT *"],
    "kotlin": ["findAll()", "SELECT *"],
    "csharp": [".ToListAsync()", ".ToList()", "SELECT *"],
}

PAGINATION_SIGNATURES = {
    "python": ["limit", "offset", "page", "paginate", "LIMIT", ".range("],
    "javascript": ["limit", "offset", "page", "skip(", "take(", "LIMIT", ".range("],
    "typescript": ["limit", "offset", "page", "skip(", "take(", "LIMIT", ".range("],
    "go": ["Limit(", "Offset(", "page", "LIMIT"],
    "rust": ["limit(", "offset(", "page", "LIMIT"],
    "php": ["paginate(", "limit(", "offset(", "LIMIT"],
    "ruby": ["page(", "per(", "limit(", "offset(", "LIMIT"],
    "java": ["Pageable", "PageRequest", "limit", "LIMIT"],
    "kotlin": ["Pageable", "PageRequest", "limit", "LIMIT"],
    "csharp": [".Take(", ".Skip(", "Pageable", "LIMIT"],
}

_PAGE_WORD_RE = re.compile(r"\bpage\b", re.IGNORECASE)
_RUBY_ALL_RE = re.compile(r"\.all\b(?!\?)")


def _matches_query(line: str, sig: str) -> bool:
    if sig == ".all":
        return _RUBY_ALL_RE.search(line) is not None
    return sig in line


def _matches_pagination(window: str, sig: str) -> bool:
    if sig == "page":
        return _PAGE_WORD_RE.search(window) is not None
    return sig in window


def check_missing_pagination(file_tree: list[dict], root_path: str) -> list[Finding]:
    findings = []

    for entry in file_tree:
        language = entry["language"]
        query_sigs = QUERY_SIGNATURES.get(language)
        page_sigs = PAGINATION_SIGNATURES.get(language)
        if not query_sigs:
            continue

        full_path = os.path.join(root_path, entry["path"])
        with open(full_path, "r", encoding="utf-8", errors="ignore") as f:
            lines = f.readlines()

        for i, line in enumerate(lines):
            if not any(_matches_query(line, sig) for sig in query_sigs):
                continue

            if not is_in_route_handler(lines, i, language):
                continue

            window_start = max(0, i - CONTEXT_WINDOW)
            window_end = min(len(lines), i + CONTEXT_WINDOW + 1)
            window = "".join(lines[window_start:window_end])

            if not any(_matches_pagination(window, sig) for sig in page_sigs):
                findings.append(Finding(
                    file=entry["path"], line=i + 1,
                    rule="missing-pagination", severity="medium",
                    message="Query returns a list with no pagination signature (limit/offset/page) "
                            "detected nearby. Unbounded list queries degrade sharply as table size grows.",
                ))

    return findings