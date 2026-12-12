import os

IGNORE_DIRS = {
    ".git",
    "node_modules",
    "venv",
    ".venv",
    "__pycache__",
    "dist",
    "build",
    ".next",
    ".nuxt",
    "out",
    "target",
    "vendor",
    "coverage",
    ".turbo",
    ".pytest_cache",
    ".mypy_cache",
}

MAX_FILE_BYTES = 2 * 1024 * 1024  # 2 MB per file
SKIP_SUFFIXES = (".min.js", ".min.mjs", ".bundle.js", ".min.ts")

LANGUAGE_MAP = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".go": "go",
    ".rs": "rust",
    ".php": "php",
    ".rb": "ruby",
    ".java": "java",
    ".kt": "kotlin",
    ".cs": "csharp",
}


def normalize_file_tree(root_path: str) -> list[dict]:
    """Walks root_path and returns [{path, language}, ...] for files the engines can analyze."""
    file_tree = []
    for dirpath, dirnames, filenames in os.walk(root_path):
        dirnames[:] = [
            d
            for d in dirnames
            if d not in IGNORE_DIRS and not os.path.islink(os.path.join(dirpath, d))
        ]

        for filename in filenames:
            lower_name = filename.lower()
            if lower_name.endswith(SKIP_SUFFIXES):
                continue

            ext = os.path.splitext(lower_name)[1]
            language = LANGUAGE_MAP.get(ext)
            if language is None:
                continue

            full_path = os.path.join(dirpath, filename)
            if os.path.islink(full_path):
                continue
            try:
                if os.path.getsize(full_path) > MAX_FILE_BYTES:
                    continue
            except OSError:
                continue

            rel_path = os.path.relpath(full_path, root_path)
            rel_path = rel_path.replace(os.sep, "/")
            file_tree.append({"path": rel_path, "language": language})

    return file_tree